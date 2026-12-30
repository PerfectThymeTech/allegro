"""Contracts for the int probes of features 007 and 008: preview, closed lines, synthetic texts."""

import ast
import asyncio
import json
import socket
from pathlib import Path

import pytest

PROBES = Path(__file__).resolve().parents[1] / "scripts" / "probes"
RUNTIME = Path(__file__).resolve().parents[2] / "backend" / "src"
NAMES = (
    "live_instructions_append",
    "reasoning_minimal",
    "replay_foreign_items",
    "text_model_compat",
    "wait_feedback_timing",
)
TEXT_FIELDS = {"content", "instructions", "input", "description", "arguments", "output"}
SETTINGS = {
    "CALLER_LIVE_ENDPOINT": "https://live.services.ai.azure.com/",
    "CALLER_LIVE_VOICE": "marin",
    "CALLER_TEXT_ENDPOINT": "https://text.openai.azure.com",
    "CALLER_TEXT_DEPLOYMENT": "gpt-6.2-sol",
}


@pytest.fixture
def probes(monkeypatch):
    monkeypatch.syspath_prepend(str(PROBES))
    import common
    import live_instructions_append
    import reasoning_minimal
    import replay_foreign_items
    import text_model_compat
    import wait_feedback_timing

    return {
        "common": common,
        "live_instructions_append": live_instructions_append,
        "reasoning_minimal": reasoning_minimal,
        "replay_foreign_items": replay_foreign_items,
        "text_model_compat": text_model_compat,
        "wait_feedback_timing": wait_feedback_timing,
    }


def texts(document, found=None):
    found = [] if found is None else found
    if isinstance(document, dict):
        for key, value in document.items():
            if key in TEXT_FIELDS and isinstance(value, str):
                found.append(value)
            else:
                texts(value, found)
    elif isinstance(document, list):
        for item in document:
            texts(item, found)
    return found


@pytest.mark.quick
@pytest.mark.parametrize("name", NAMES)
def test_preview_makes_no_network_call_and_prints_closed_lines(probes, name, monkeypatch, capsys):
    def refuse(*_arguments, **_options):
        raise AssertionError("network_call_in_preview")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(probes["common"], "credential", refuse)
    monkeypatch.setattr(probes["common"], "settings", refuse)
    assert probes[name].main(["--preview"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines
    for line in lines:
        document = json.loads(line)
        assert set(document) == {"probe", "run", "outcome", "value"}
        assert document["outcome"] == "planned"
        assert set(document["value"]) == {"call"}


@pytest.mark.quick
def test_results_refuse_free_text_and_unknown_outcomes(probes):
    common = probes["common"]
    lines = []
    common.result("P1", 0, "passed", {"cut": False, "acknowledged": True}, lines.append)
    common.result("P2", "total", "summary", {"reasoning_effort_default": "minimal"}, lines.append)
    assert [set(json.loads(line)) for line in lines] == [{"probe", "run", "outcome", "value"}] * 2
    for value in (
        {"text": "The provider said something."},
        {"code": common.LONG_COMMENTARY},
        {"Nested Key": 1},
        {"items": [1, 2]},
    ):
        with pytest.raises(ValueError):
            common.result("P1", 0, "passed", value, lines.append)
    with pytest.raises(ValueError):
        common.result("P1", 0, "provider text", {}, lines.append)
    with pytest.raises(ValueError):
        common.result("P9", 0, "passed", {}, lines.append)


@pytest.mark.quick
def test_failure_codes_never_carry_provider_messages(probes):
    common = probes["common"]

    class StatusError(Exception):
        status_code = 400

    assert common.failure_code(StatusError("secret provider text")) == "http_400"
    assert common.failure_code(TimeoutError("details")) == "timeouterror"
    assert common.failure_code(RuntimeError("live_not_started")) == "live_not_started"
    assert common.failure_code(RuntimeError("Some provider message")) == "runtimeerror"
    error = probes["live_instructions_append"].provider_error
    assert str(error({"error": {"code": "invalid_value", "message": "x"}})) == (
        "live_error.invalid_value"
    )
    assert str(error({"error": {"code": "Has spaces"}})) == "live_provider_error"


@pytest.mark.quick
def test_only_a_400_counts_as_a_refused_payload(probes):
    common = probes["common"]

    def status(code):
        error = Exception()
        error.status_code = code
        return error

    assert common.refused(status(400))
    assert not any(common.refused(status(code)) for code in (401, 403, 404, 429, 500))
    assert not common.refused(TimeoutError())


@pytest.mark.quick
def test_every_probe_text_is_a_synthetic_constant(probes):
    common = probes["common"]
    p1, p2, p3 = (probes[name] for name in NAMES[:3])
    compat, timing = probes["text_model_compat"], probes["wait_feedback_timing"]
    payloads = [
        p1.commentary_event(),
        p1.update_event(3),
        p2.request("deployment", "minimal"),
        p2.request("deployment", "low"),
        p3.request("deployment"),
        compat.request("deployment"),
        timing.commentary_event(common.GERMAN_TURN),
        timing.commentary_event(common.GOODBYE_TEXT),
    ]
    found = [text for payload in payloads for text in texts(payload)]
    assert found
    assert set(found) <= common.SYNTHETIC_TEXTS
    settings = common.settings(SETTINGS)
    start = p1.start_event("shipped instructions", settings)
    assert texts(start) == ["shipped instructions"]
    assert start["session"]["delegation"] == {"type": "client"}
    assert timing.start_event("shipped instructions", settings) == start
    assert all(payload.get("store") is False for payload in payloads[2:6])


@pytest.mark.quick
def test_text_model_probe_calls_like_the_runtime(probes):
    compat = probes["text_model_compat"]
    request = compat.request("gpt-6.2-sol")
    assert request["model"] == "gpt-6.2-sol"
    assert request["reasoning"] == {"effort": "low"}
    assert request["max_output_tokens"] == 256
    assert request["store"] is False and request["stream"] is True
    assert [tool["name"] for tool in request["tools"]] == [
        probes["common"].TOOL_NAME,
        probes["common"].HANDOFF_NAME,
    ]
    value = compat.summary(10, 10, 0, [3.0, 1.0, 2.0, 4.0, 10.0])
    assert value["keep_model"] is True
    assert value["first_output_p50"] == 3.0
    assert value["first_output_p90"] == 10.0
    assert compat.summary(10, 9, 0, [])["keep_model"] is False
    assert compat.summary(10, 10, 1, [])["first_output_p50"] is None


@pytest.mark.quick
def test_wait_probe_follows_the_timetable_and_keeps_no_transcript(probes):
    timing = probes["wait_feedback_timing"]
    assert timing.cue_times(5, 2.5, (5, 6, 7, 8)) == [2.5]
    assert timing.cue_times(37, 2.5, (5, 6, 7, 8)) == [2.5, 7.5, 13.5, 20.5, 28.5, 36.5]
    assert timing.cue_times(2, 2.5, (5, 6, 7, 8)) == []
    assert timing.is_german("Einen Moment bitte, ich prüfe das noch.")
    assert not timing.is_german("One moment please, I am still checking that.")
    first = timing.judge_remark("en", 5, 0, 2.5, 4.1, "One moment please.", None)
    assert first == {
        "language": "en",
        "delay": 5,
        "remark": 0,
        "latency_seconds": 1.6,
        "speech_starts_at": 4.1,
        "words": 3,
        "german": False,
        "repeated": False,
    }
    again = timing.judge_remark(
        "en", 15, 1, 12.5, None, "One moment, please!", timing.fingerprint("one moment please")
    )
    assert again["repeated"] is True and again["latency_seconds"] is None
    lines = []
    probes["common"].result("P3", 0, "passed", first, lines.append)
    assert json.loads(lines[0])["value"] == first
    summary = timing.summarize([first, again])
    assert summary == {
        "waits": 1,
        "first_remark_on_time": 1,
        "repeated": 1,
        "german_remarks": 0,
        "german_expected": 0,
    }
    with pytest.raises(ValueError):
        timing.commentary_event("x" * 501)


@pytest.mark.quick
def test_wait_probe_times_speech_by_words_not_by_the_waiting_sound(probes, monkeypatch):
    # On int, the waiting sound streamed audio through the whole wait, so audio gave 0 s latency.
    import asyncio
    import time

    timing = probes["wait_feedback_timing"]
    monkeypatch.setattr(timing, "QUIET_END_SECONDS", 0.3)
    sound = {"type": "session.output_audio.delta", "delta": "AAAA"}
    events = [
        sound,
        sound,
        {"type": "session.output_transcript.delta", "delta": "One moment"},
        sound,
        {"type": "session.output_transcript.delta", "delta": " please."},
    ]

    class Connection:
        def __init__(self):
            self.sent = []

        async def send_raw(self, data):
            self.sent.append(json.loads(data))

        async def recv_bytes(self):
            await asyncio.sleep(0.05)
            return json.dumps(events.pop(0) if events else sound).encode()

    connection = Connection()
    started = time.monotonic()
    first, last, transcript = asyncio.run(
        timing.Session(connection).speak("One moment please.", 5.0)
    )
    assert transcript == "One moment please."
    # The first word came after two sound deltas; the endless sound does not hold the end open.
    assert first is not None and last is not None and 0.12 <= first < last
    assert time.monotonic() - started < 2
    assert connection.sent[0]["type"] == "session.commentary.append"


@pytest.mark.quick
def test_wait_probe_options_are_validated(probes):
    timing = probes["wait_feedback_timing"]
    options = timing.parse(["--delays", "5,15", "--languages", "en,de", "--goodbye"])
    assert options.delays == [5.0, 15.0]
    assert options.languages == ["en", "de"]
    assert options.goodbye is True
    for argv in (["--delays", "0"], ["--delays", "x"], ["--languages", "fr"]):
        with pytest.raises(SystemExit):
            timing.parse(argv)


def module_names(path):
    """The names a module assigns at its top level."""
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        targets = node.targets if isinstance(node, ast.Assign) else [getattr(node, "target", None)]
        names |= {target.id for target in targets if isinstance(target, ast.Name)}
    return names


@pytest.mark.quick
def test_wait_probe_imports_the_runtimes_cues_timetable_and_fallback_goodbye():
    # T003: the probe speaks exactly what the runtime speaks, so it imports it from the runtime.
    imported = {}
    for node in ast.walk(ast.parse((PROBES / "wait_feedback_timing.py").read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("caller_runtime"):
            imported.setdefault(node.module, set()).update(alias.name for alias in node.names)
    assert imported == {
        "caller_runtime.services.wait_feedback": {
            "FIRST_REMARK_SECONDS",
            "REMARK_CUES",
            "REMARK_PAUSES_SECONDS",
        },
        "caller_runtime.services.session_end": {"FALLBACK_GOODBYE"},
        # The shipped voice instructions (GPT-Live prompt).
        "caller_runtime.services.modality_defaults": {"VOICE_INSTRUCTIONS"},
        "caller_runtime.composition": {"LIVE_DELEGATION_SUFFIX"},
    }
    for module, names in imported.items():
        path = RUNTIME.joinpath(*module.split(".")).with_suffix(".py")
        assert names <= module_names(path), module


@pytest.mark.quick
def test_live_appends_fit_the_adapter_limit_and_the_update_contract(probes):
    common, p1 = probes["common"], probes["live_instructions_append"]
    for text in (common.LONG_COMMENTARY, common.DELEGATION_UPDATE):
        assert len(text.encode("utf-8")) <= 500
    update = p1.update_event(2)
    assert update["type"] == "session.instructions.append"
    assert update["delegation_id"] is None
    assert update["event_id"] == "probe-update-2"
    assert update["content"].startswith(
        "Delegation update. This replaces all earlier delegation updates.\nBackend tools:\n"
    )
    assert "Generate <|SpawnThinking|>" in update["content"]


@pytest.mark.quick
def test_p1_counts_a_run_as_cut_only_when_most_of_the_commentary_was_not_spoken(probes):
    p1 = probes["live_instructions_append"]
    full = len(probes["common"].LONG_COMMENTARY)
    kept = p1.judge(10.0, [9.0, 10.5, 30.2], full, 24.0, True)
    assert kept == {
        "cut": False,
        "acknowledged": True,
        "spoken_ratio": 1.0,
        "audio_seconds": 24.0,
        "transcript_after_update_seconds": 20.2,
    }
    cut = p1.judge(10.0, [9.0, 10.5], full // 4, 3.0, False)
    assert cut["cut"] is True and cut["spoken_ratio"] == 0.25
    assert p1.judge(10.0, [], 0, 0.0, True)["transcript_after_update_seconds"] == 0.0


@pytest.mark.quick
def test_settings_accept_only_azure_ai_origins(probes):
    common = probes["common"]
    settings = common.settings(SETTINGS)
    assert settings.live_endpoint == "https://live.services.ai.azure.com"
    assert settings.text_deployment == "gpt-6.2-sol"
    for name, bad in (
        ("CALLER_LIVE_ENDPOINT", "http://live.services.ai.azure.com"),
        ("CALLER_TEXT_ENDPOINT", "https://example.com"),
        ("CALLER_TEXT_ENDPOINT", "https://text.openai.azure.com/path"),
        ("CALLER_TEXT_DEPLOYMENT", ""),
    ):
        with pytest.raises(SystemExit):
            common.settings(SETTINGS | {name: bad})


@pytest.mark.quick
@pytest.mark.parametrize("name", ["live_instructions_append", "wait_feedback_timing"])
def test_a_voice_session_uses_the_deployment_and_the_words_of_the_settings(
    probes, name, monkeypatch
):
    # #586, FR-020: without the settings the start stays the one of gpt-live-1.
    monkeypatch.syspath_prepend(str(RUNTIME))
    common, probe = probes["common"], probes[name]
    text = "Generate <|SpawnThinking|> for work.\nDo not generate <|SpawnThinking|> for a greeting."
    today = common.settings(SETTINGS)
    assert (today.live_deployment, today.live_model) == ("gpt-live-1", "gpt-live-1")
    assert probe.start_event(text, today) == {
        "type": "session.start",
        "session": {
            "model": "gpt-live-1",
            "instructions": text,
            "audio": {"output": {"voice": "marin"}},
            "delegation": {"type": "client"},
        },
    }

    later = common.settings(
        SETTINGS | {"CALLER_LIVE_DEPLOYMENT": "voice-next", "CALLER_LIVE_MODEL": "gpt-live-1.1"}
    )
    session = probe.start_event(text, later)["session"]
    assert session["model"] == "voice-next"
    assert session["instructions"] == (
        "Delegate to the backend for work.\nDo not delegate for a greeting."
    )


@pytest.mark.quick
@pytest.mark.parametrize(
    ("model", "words"),
    [
        ("gpt-live-1", "Generate <|SpawnThinking|> when"),
        ("gpt-live-1.1", "Delegate to the backend when"),
    ],
)
def test_p1_sends_the_delegation_update_in_the_words_of_the_model(
    probes, monkeypatch, model, words
):
    monkeypatch.syspath_prepend(str(RUNTIME))
    p1 = probes["live_instructions_append"]
    monkeypatch.setattr(p1, "SPEECH_BEFORE_UPDATE_SECONDS", 0)
    monkeypatch.setattr(p1, "QUIET_END_SECONDS", 0)
    sent = []

    class Connection:
        received = iter(
            [{"type": "session.output_transcript.delta", "delta": "x"}, {"type": "session.closed"}]
        )

        async def send_raw(self, message):
            sent.append(json.loads(message))

        async def recv_bytes(self):
            return json.dumps(next(self.received)).encode()

    asyncio.run(p1.speak_and_update(Connection(), 1, False, model))

    assert [event["type"] for event in sent] == list(p1.CALLS[1:])
    assert words in sent[1]["content"]
    assert ("SpawnThinking" in sent[1]["content"]) is (model == "gpt-live-1")


@pytest.mark.quick
@pytest.mark.parametrize(
    "voice",
    [
        {"CALLER_LIVE_DEPLOYMENT": "voice-next"},
        {"CALLER_LIVE_MODEL": "gpt-live-1.1"},
        {"CALLER_LIVE_DEPLOYMENT": "", "CALLER_LIVE_MODEL": "gpt-live-1.1"},
        {"CALLER_LIVE_DEPLOYMENT": "bad name", "CALLER_LIVE_MODEL": "gpt-live-1.1"},
        {"CALLER_LIVE_DEPLOYMENT": "voice-next", "CALLER_LIVE_MODEL": "gpt-live-2"},
    ],
)
def test_the_voice_deployment_and_its_model_are_set_together(probes, voice):
    with pytest.raises(SystemExit, match="CALLER_LIVE_"):
        probes["common"].settings(SETTINGS | voice)
