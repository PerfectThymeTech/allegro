"""The voice sample script against a stand-in for the voice connection; no model is called."""

import asyncio
import base64
import importlib.util
import json
import wave
from array import array
from pathlib import Path
from types import SimpleNamespace

import pytest

from caller_runtime.domain.voices import CATALOG, Voice, voice_ids
from tests.doubles import live_closed, live_started

SCRIPT = Path(__file__).resolve().parents[3] / "tools/scripts/create_voice_samples.py"
HOST = "voices-fixture.openai.azure.com"
ENDPOINT = f"https://{HOST}"
RATE = 24000
PROVIDER_TEXT = "synthetic provider text"


def pcm(seconds: float, level: int) -> bytes:
    return array("h", [level, -level] * int(seconds * RATE / 2)).tobytes()


SPEECH = pcm(1, 8000) + pcm(0.5, 0) + pcm(1.5, 8000)


class Model:
    """Speaks fixed audio for each voice and records everything it is sent."""

    def __init__(self) -> None:
        self.audio = dict.fromkeys(voice_ids(), pcm(0.7, 0) + SPEECH + pcm(0.6, 0))
        self.refused: set[str] = set()
        self.hangs_up: set[str] = set()
        self.keeps_streaming = False
        self.connections: list[tuple[str, str]] = []
        self.sent: dict[str, list[dict]] = {}
        self.sign_ins = self.open = 0

    async def connect(self, url, *, token, **options):
        assert options["proxy"] is None
        self.connections.append((url, token))
        self.open += 1
        return Session(self)

    def credential(self, **options):
        self.sign_ins += 1

        async def get_token(*scopes):
            assert scopes == ("https://ai.azure.com/.default",)
            return SimpleNamespace(token="synthetic-token")

        async def close():
            pass

        return SimpleNamespace(get_token=get_token, close=close)

    def spoken(self, voice: str) -> list[str]:
        return [
            event["content"]
            for event in self.sent[voice]
            if event["type"] == "session.commentary.append"
        ]


class Session:
    def __init__(self, model: Model) -> None:
        self.model, self.events, self.voice = model, asyncio.Queue(), ""

    def answer(self, kind: str, **fields) -> None:
        self.events.put_nowait(json.dumps({"type": kind, **fields}))

    def say(self, audio: bytes) -> None:
        for start in range(0, len(audio), 24000):
            chunk = base64.b64encode(audio[start : start + 24000]).decode()
            self.answer("session.output_audio.delta", delta=chunk)

    async def send(self, raw: str) -> None:
        event = json.loads(raw)
        if event["type"] == "session.start":
            self.start, self.voice = event, event["session"]["audio"]["output"]["voice"]
            self.model.sent[self.voice] = []
            if self.voice in self.model.refused:
                self.answer("error", error={"code": "voice_refused", "message": PROVIDER_TEXT})
            else:
                self.events.put_nowait(live_started(event, "sess-fixture"))
        elif event["type"] == "session.commentary.append":
            self.say(self.model.audio[self.voice])
            if self.voice in self.model.hangs_up:
                self.events.put_nowait(live_closed(self.start, "sess-fixture", 1))
        elif event["type"] == "session.input_audio.append" and self.model.keeps_streaming:
            self.say(pcm(0.04, 0))
        elif event["type"] == "session.close":
            self.events.put_nowait(live_closed(self.start, "sess-fixture", 1))
        self.model.sent[self.voice].append(event)

    async def recv(self) -> str:
        return await self.events.get()

    async def close(self) -> None:
        self.model.open -= 1


@pytest.fixture
def model() -> Model:
    return Model()


@pytest.fixture
def script(monkeypatch, model):
    specification = importlib.util.spec_from_file_location("create_voice_samples", SCRIPT)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    monkeypatch.setattr(module, "sdk_socket", model.connect)
    monkeypatch.setattr(module, "DefaultAzureCredential", model.credential)
    monkeypatch.setattr(module, "SPEECH_START_SECONDS", 0.2)
    monkeypatch.setattr(module, "QUIET_SECONDS", 0.1)
    monkeypatch.setenv("CALLER_LIVE_ENDPOINT", ENDPOINT)
    monkeypatch.delenv("CALLER_LIVE_DEPLOYMENT", raising=False)
    monkeypatch.delenv("CALLER_LIVE_MODEL", raising=False)
    monkeypatch.setenv("CALLER_APPROVED_HOSTS", f" text-fixture.services.ai.azure.com , {HOST} ")
    return module


@pytest.fixture
def run(script, tmp_path):
    return lambda *arguments: script.main(["--output", str(tmp_path), *arguments])


def test_creates_one_clip_per_voice_and_sends_only_the_sentence(script, model, run, tmp_path):
    assert run() == 0

    assert {path.name for path in tmp_path.iterdir()} == {f"{voice}.wav" for voice in voice_ids()}
    assert model.connections == [(ENDPOINT + "/openai/v1", "synthetic-token")] * len(CATALOG)
    assert model.open == 0
    assert script.SENTENCES["English"] == (
        "Hello, and thank you for calling; how can I help you today?"
    )
    for voice in CATALOG:
        with wave.open(str(tmp_path / f"{voice.id}.wav")) as clip:
            assert (clip.getframerate(), clip.getnchannels(), clip.getsampwidth()) == (RATE, 1, 2)
            # The silence around the sentence is cut, the pause inside it stays.
            assert 3 <= clip.getnframes() / RATE <= 3.3
            assert SPEECH in clip.readframes(clip.getnframes())
        assert model.spoken(voice.id) == [script.SENTENCES[voice.language]]
        assert model.sent[voice.id][0] == {
            "type": "session.start",
            "session": {
                "model": "gpt-live-1",
                "instructions": script.INSTRUCTION,
                "audio": {"output": {"voice": voice.id}},
                "delegation": {"type": "client"},
            },
        }
        others = [
            event
            for event in model.sent[voice.id][1:]
            if event["type"] not in {"session.commentary.append", "session.close"}
        ]
        assert {event["type"] for event in others} <= {"session.input_audio.append"}
        assert not any(any(base64.b64decode(event["audio"])) for event in others)


def test_a_voice_that_keeps_streaming_silence_still_ends(model, run, tmp_path):
    model.keeps_streaming = True

    assert run("--voice", "marin") == 0
    with wave.open(str(tmp_path / "marin.wav")) as clip:
        assert clip.getnframes() / RATE <= 3.3


@pytest.mark.parametrize("problem", ["refused", "silent", "too_long", "cut_off"])
def test_a_failed_clip_is_named_and_keeps_the_earlier_file(model, run, tmp_path, capsys, problem):
    (tmp_path / "quartz.wav").write_bytes(b"earlier clip")
    if problem == "refused":
        model.refused.add("quartz")
    elif problem == "cut_off":
        model.hangs_up.add("quartz")
    else:
        model.audio["quartz"] = pcm(2, 0) if problem == "silent" else pcm(8.1, 8000)

    assert run("--voice", "quartz", "--voice", "marin") == 1

    assert (tmp_path / "quartz.wav").read_bytes() == b"earlier clip"
    assert {path.name for path in tmp_path.iterdir()} == {"quartz.wav", "marin.wav"}
    output = "".join(capsys.readouterr())
    assert "quartz: failed" in output and "marin: failed" not in output
    assert PROVIDER_TEXT not in output
    assert model.open == 0


def test_an_interrupted_write_keeps_the_earlier_file(script, run, tmp_path, monkeypatch):
    def refuse(*_paths):
        raise OSError(PROVIDER_TEXT)

    (tmp_path / "marin.wav").write_bytes(b"earlier clip")
    monkeypatch.setattr(script.os, "replace", refuse)

    assert run("--voice", "marin") == 1
    assert [path.name for path in tmp_path.iterdir()] == ["marin.wav"]
    assert (tmp_path / "marin.wav").read_bytes() == b"earlier clip"


def test_a_later_run_replaces_only_the_chosen_voice(model, run, tmp_path):
    assert run("--voice", "marin", "--voice", "quartz") == 0
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    model.audio["marin"] = pcm(2, 6000)

    assert run("--voice", "marin") == 0

    assert set(before) == {"marin.wav", "quartz.wav"}
    assert (tmp_path / "marin.wav").read_bytes() != before["marin.wav"]
    assert (tmp_path / "quartz.wav").read_bytes() == before["quartz.wav"]


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "http://voices-fixture.openai.azure.com",
        "https://voices-fixture.openai.azure.com.example.com",
        "https://example.com",
        "https://user@voices-fixture.openai.azure.com",
        "https://voices-fixture.openai.azure.com:8443",
        "https://voices-fixture.openai.azure.com:port",
        "https://voices-fixture.openai.azure.com/other",
        "https://example.com\\.openai.azure.com",
    ],
)
def test_the_token_goes_only_to_an_azure_address(model, run, monkeypatch, endpoint):
    monkeypatch.setenv("CALLER_LIVE_ENDPOINT", endpoint)

    with pytest.raises(SystemExit) as stopped:
        run()
    assert stopped.value.code not in (0, None)
    assert model.sign_ins == 0 and model.connections == []


def test_the_clip_uses_the_voice_deployment_of_the_settings(script, model, run, monkeypatch):
    monkeypatch.setenv("CALLER_LIVE_DEPLOYMENT", "voice-next")
    monkeypatch.setenv("CALLER_LIVE_MODEL", "gpt-live-1.1")

    assert run("--voice", "marin") == 0

    assert model.sent["marin"][0]["session"] == {
        "model": "voice-next",
        "instructions": script.INSTRUCTION,
        "audio": {"output": {"voice": "marin"}},
        "delegation": {"type": "client"},
    }
    assert "SpawnThinking" not in script.INSTRUCTION


@pytest.mark.parametrize(
    ("deployment", "name"),
    [
        ("voice-next", None),
        (None, "gpt-live-1.1"),
        ("", "gpt-live-1.1"),
        ("bad name", "gpt-live-1.1"),
        ("voice-next", "gpt-live-2"),
    ],
)
def test_an_incomplete_voice_deployment_stops_before_sign_in(
    model, run, monkeypatch, deployment, name
):
    for setting, value in (("CALLER_LIVE_DEPLOYMENT", deployment), ("CALLER_LIVE_MODEL", name)):
        if value is not None:
            monkeypatch.setenv(setting, value)

    with pytest.raises(SystemExit, match="CALLER_LIVE_MODEL"):
        run("--voice", "marin")

    assert model.sign_ins == 0 and model.connections == []


def test_an_unlisted_azure_host_stops_before_sign_in(model, run, monkeypatch):
    monkeypatch.setenv("CALLER_LIVE_ENDPOINT", f"https://other.{HOST}")

    with pytest.raises(SystemExit, match="CALLER_APPROVED_HOSTS"):
        run("--voice", "marin")

    assert model.sign_ins == 0 and model.connections == []


def test_a_missing_approved_hosts_setting_stops_before_sign_in(model, run, monkeypatch):
    monkeypatch.delenv("CALLER_APPROVED_HOSTS")

    with pytest.raises(SystemExit, match="CALLER_APPROVED_HOSTS"):
        run("--voice", "marin")

    assert model.sign_ins == 0 and model.connections == []


def test_an_unknown_voice_or_missing_sentence_stops_before_connecting(
    script, model, run, monkeypatch
):
    with pytest.raises(SystemExit) as stopped:
        run("--voice", "../marin")
    assert stopped.value.code == 2

    monkeypatch.setattr(script, "CATALOG", (*CATALOG, Voice("aria", "Aria", "Italian", None, None)))
    with pytest.raises(SystemExit, match="Italian"):
        run("--voice", "marin")
    assert model.sign_ins == 0 and model.connections == []
