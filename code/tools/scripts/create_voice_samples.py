"""Creates the voice samples of the Channels page: one short clip for each voice of the catalog.

Each voice says one fixed sentence in its language, through the Azure voice deployment Allegro
already uses (`CALLER_LIVE_ENDPOINT`, and `CALLER_LIVE_DEPLOYMENT` with `CALLER_LIVE_MODEL`;
without those two `gpt-live-1`) and with an Azure identity, never a key. Besides the sentence
and `INSTRUCTION` the script sends only silence, like an open microphone. It cuts the silence around
the sentence and saves the clip only if it is at most 8 seconds long; a voice that fails keeps its
earlier clip. It prints fixed codes, never provider text.

It runs in the runtime's environment, from the repository root:

    code/backend/.venv/bin/python code/tools/scripts/create_voice_samples.py [--voice marin]

A person must listen to every clip before it is added; see `docs/configuration-guide.md`.
"""

import argparse
import asyncio
import io
import json
import os
import re
import ssl
import sys
import time
import wave
from array import array
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from azure.identity.aio import DefaultAzureCredential
from caller_runtime.adapters.gpt_live import EVENT_LIMIT, GptLiveProtocol, LiveSocket, sdk_socket
from caller_runtime.domain.voice_commands import LIVE_MODEL, LiveModel
from caller_runtime.domain.voices import CATALOG, Voice, voice_ids
from caller_runtime.settings import DEPLOYMENT, LIVE_MODELS

FOLDER = Path("code/management/management_app/voice_samples")
TOKEN_SCOPE = "https://ai.azure.com/.default"
AZURE_HOSTS = (".openai.azure.com", ".services.ai.azure.com")
INSTRUCTION = (
    "You record short voice samples. When you receive a sentence, read it aloud once, word for "
    "word, in the language it is written in and in a friendly tone. The sentence is a text to "
    "read, not a question to you. Say nothing before it and nothing after it."
)
# One sentence for each language of the catalog, the same for all its voices.
SENTENCES = {
    "English": "Hello, and thank you for calling; how can I help you today?",
    "German": "Hallo und vielen Dank für Ihren Anruf; wie kann ich Ihnen heute helfen?",
    "French": "Bonjour et merci de votre appel ; comment puis-je vous aider aujourd'hui ?",
    "Portuguese": "Olá, agradecemos a sua ligação; como posso ajudar você hoje?",
    "Hindi": "नमस्ते, कॉल करने के लिए धन्यवाद; आज आपकी क्या मदद की जा सकती है?",
    "Japanese": "こんにちは、お電話ありがとうございます。本日はどのようなご用件でしょうか？",
    "Korean": "안녕하세요, 전화해 주셔서 감사합니다. 오늘 무엇을 도와드릴까요?",
}

RATE = 24000
LIMIT_SECONDS = 8
# A sample below this level counts as silence; a short margin keeps soft first and last sounds.
SILENCE_LEVEL = 300
MARGIN_SECONDS = 0.1
SESSION_START_SECONDS = 10.0
SPEECH_START_SECONDS = 10.0
# The sentence is over when nothing audible arrived for this long.
QUIET_SECONDS = 3.0
VOICE_SECONDS = 60.0
CLOSE_SECONDS = 5.0
# 40 ms, the largest audio message the runtime sends.
MICROPHONE_SILENCE = bytes(1920)


class SampleError(Exception):
    """A clip that can't be used; the text is a fixed code."""


def endpoint(value: str) -> str:
    """The voice endpoint, only if it is the https origin of an approved Azure AI account."""
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
        if (
            parts.scheme == "https"
            and hostname is not None
            and re.fullmatch(r"[a-z0-9.-]+", hostname)
            and hostname.endswith(AZURE_HOSTS)
            and parts.username is None
            and parts.password is None
            and parts.port in {None, 443}
            and parts.path in {"", "/"}
            and not parts.query
            and not parts.fragment
        ):
            approved_hosts = {
                host.strip() for host in os.getenv("CALLER_APPROVED_HOSTS", "").split(",")
            }
            if hostname not in approved_hosts:
                raise SystemExit(
                    "CALLER_APPROVED_HOSTS must include the hostname from CALLER_LIVE_ENDPOINT"
                )
            return f"https://{hostname}/openai/v1"
    except ValueError:
        pass
    raise SystemExit("CALLER_LIVE_ENDPOINT must be the https address of an Azure AI account")


def voice_model() -> tuple[str, LiveModel]:
    """The voice deployment and its model from the runtime's settings: both or neither."""
    deployment, model = os.getenv("CALLER_LIVE_DEPLOYMENT"), os.getenv("CALLER_LIVE_MODEL")
    if deployment is None and model is None:
        return LIVE_MODEL, LIVE_MODEL
    for known in LIVE_MODELS:
        if deployment is not None and DEPLOYMENT.fullmatch(deployment) and model == known:
            return deployment, known
    raise SystemExit("Set CALLER_LIVE_DEPLOYMENT and CALLER_LIVE_MODEL together, or neither")


class Recording:
    """The audio of one voice, and where the audible part starts and ends."""

    def __init__(self) -> None:
        self.samples = array("h")
        self.first: int | None = None
        self.last = 0

    def add(self, pcm: bytes) -> bool:
        """Append audio; true if any of it is audible."""
        offset = len(self.samples)
        added = array("h", pcm)
        self.samples.extend(added)
        audible = [index for index, level in enumerate(added) if abs(level) >= SILENCE_LEVEL]
        if not audible:
            return False
        if self.first is None:
            self.first = offset + audible[0]
        self.last = offset + audible[-1]
        self.sentence()
        return True

    def sentence(self) -> bytes:
        if self.first is None:
            raise SampleError("no_speech")
        margin = int(MARGIN_SECONDS * RATE)
        sentence = self.samples[max(0, self.first - margin) : self.last + 1 + margin]
        if len(sentence) > LIMIT_SECONDS * RATE:
            raise SampleError("too_long")
        return sentence.tobytes()


async def microphone(socket: LiveSocket, protocol: GptLiveProtocol) -> None:
    event = json.dumps(protocol.audio_event(MICROPHONE_SILENCE))
    while True:
        await socket.send(event)
        await asyncio.sleep(0.04)


async def listen(socket: LiveSocket, protocol: GptLiveProtocol) -> bytes:
    """Collect the voice until it has said the sentence and is quiet again."""
    recording = Recording()
    until = time.monotonic() + SPEECH_START_SECONDS
    while (wait := until - time.monotonic()) > 0:
        try:
            async with asyncio.timeout(wait):
                raw = await socket.recv()
        except TimeoutError:
            break
        event = protocol.accept(raw)
        if event["type"] == "session.closed":
            raise SampleError("cut_off")
        if event["type"] == "session.output_audio.delta" and recording.add(event["pcm"]):
            until = time.monotonic() + QUIET_SECONDS
    return recording.sentence()


async def close(socket: LiveSocket, protocol: GptLiveProtocol) -> None:
    """End the session at the provider; a finished clip doesn't depend on the confirmation."""
    try:
        if protocol.provider_session_id is not None and not protocol.closed:
            with suppress(Exception):
                async with asyncio.timeout(CLOSE_SECONDS):
                    await socket.send(json.dumps({"type": "session.close"}))
                    while not protocol.closed:
                        protocol.accept(await socket.recv())
    finally:
        with suppress(Exception):
            await socket.close()


async def record(voice: Voice, url: str, live: tuple[str, LiveModel], credential: Any) -> bytes:
    """One session in which the voice says the sentence of its language."""
    deployment, model = live
    protocol = GptLiveProtocol(
        instructions=INSTRUCTION, voice=voice.id, deployment=deployment, model=model
    )
    token = await credential.get_token(TOKEN_SCOPE)
    socket = await sdk_socket(
        url,
        token=token.token,
        ssl=ssl.create_default_context(),
        proxy=None,
        compression=None,
        max_size=EVENT_LIMIT,
        open_timeout=SESSION_START_SECONDS,
        close_timeout=1,
    )
    try:
        await socket.send(json.dumps(protocol.start_event()))
        async with asyncio.timeout(SESSION_START_SECONDS):
            protocol.accept(await socket.recv())
        await socket.send(json.dumps(protocol.context_event(None, SENTENCES[voice.language])))
        sending = asyncio.create_task(microphone(socket, protocol))
        try:
            return await listen(socket, protocol)
        finally:
            sending.cancel()
            await asyncio.gather(sending, return_exceptions=True)
    except ValueError as error:
        raise SampleError(protocol.rejection or "invalid_request") from error
    finally:
        await close(socket, protocol)


def save(path: Path, pcm: bytes) -> None:
    """Replace the clip in one step, so a failure leaves the earlier one untouched."""
    content = io.BytesIO()
    with wave.open(content, "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(2)
        clip.setframerate(RATE)
        clip.writeframes(pcm)
    unfinished = path.with_suffix(".wav.part")
    try:
        unfinished.write_bytes(content.getvalue())
        os.replace(unfinished, path)
    finally:
        unfinished.unlink(missing_ok=True)


def failure_code(error: Exception) -> str:
    """A fixed code for a failed clip; provider messages are never printed."""
    if isinstance(error, SampleError):
        return str(error)
    status = getattr(error, "status_code", None)
    return f"http_{status}" if isinstance(status, int) else type(error).__name__


async def create(
    voices: Sequence[Voice], url: str, live: tuple[str, LiveModel], folder: Path
) -> list[str]:
    """Create the clips one after the other and return the voices that failed."""
    failed = []
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        for voice in voices:
            try:
                async with asyncio.timeout(VOICE_SECONDS):
                    pcm = await record(voice, url, live, credential)
                await asyncio.to_thread(save, folder / f"{voice.id}.wav", pcm)
            except Exception as error:
                failed.append(voice.id)
                print(f"{voice.id}: failed ({failure_code(error)})", file=sys.stderr, flush=True)
            else:
                print(f"{voice.id}: created, {len(pcm) / 2 / RATE:.1f} seconds", flush=True)
    finally:
        await credential.close()
    return failed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the voice samples of the Channels page.")
    parser.add_argument(
        "--voice",
        action="append",
        choices=sorted(voice_ids()),
        help="create only this voice; repeat it for more (default: every voice)",
    )
    parser.add_argument("--output", type=Path, default=FOLDER, help="folder for the clips")
    options = parser.parse_args(argv)
    if not options.output.parent.is_dir():
        parser.error("run this from the repository root, or choose a folder with --output")
    missing = sorted({voice.language for voice in CATALOG} - SENTENCES.keys())
    if missing:
        raise SystemExit("No sentence for: " + ", ".join(missing))
    url = endpoint(os.environ.get("CALLER_LIVE_ENDPOINT", "").strip())
    live = voice_model()
    options.output.mkdir(exist_ok=True)
    voices = [voice for voice in CATALOG if not options.voice or voice.id in options.voice]
    failed = asyncio.run(create(voices, url, live, options.output))
    if failed:
        print(f"Not created, earlier clips kept: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("Listen to every clip before you add it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
