"""Probe P3 (feature 008): remark timing and wording, and goodbye time, against GPT-Live.

Each run starts a session with the voice deployment of the settings (`CALLER_LIVE_DEPLOYMENT` and
`CALLER_LIVE_MODEL`, `gpt-live-1` without them), client delegation and the shipped voice
conversation instructions in the words of that model, feeds silent caller audio like an open
microphone, and then:

- `--delays 5,15,25`: for each delay, sends the runtime's remark cues on the runtime's timetable
  (first at `FIRST_REMARK_SECONDS`, then after each of `REMARK_PAUSES_SECONDS` until the delay) as
  `session.commentary.append`. It records the cue-to-first-word latency of every remark, whether
  the first remark starts within 5 s of the simulated request, and whether a remark repeats the
  previous one word for word.
- `--languages en,de`: for `de`, first has the model speak German (a synthetic turn), then runs
  the delays and records whether each remark is German.
- `--goodbye`: appends a synthetic two-sentence goodbye and then the runtime's fallback goodbye
  guidance, and records the time from each append to the last output.

The remark cues and the fallback goodbye are imported from the runtime, so a real run needs the
runtime's environment. Transcripts are never printed: only word counts, flags and timings. Speech is
timed by the output transcript, not the audio: the waiting sound streams wordless audio in a wait.
"""

import argparse
import asyncio
import base64
import hashlib
import json
import re
import sys
import time
from collections.abc import Sequence
from typing import Any

import common

PROBE = "P3"
FIRST_REMARK_LIMIT_SECONDS = 5.0
QUIET_END_SECONDS = 2.0
SPEECH_LIMIT_SECONDS = 20.0
GOODBYE_LIMIT_SECONDS = 15.0
SILENCE = base64.b64encode(bytes(1920)).decode("ascii")
GERMAN_WORDS = frozenset(
    "ich sie wir noch einen augenblick bitte gleich dass das der und ist sind mit für "
    "nicht ihre ihr ihnen danke weiter suche prüfe arbeite kurz".split()
)


def remark_schedule() -> tuple[tuple[str, ...], float, tuple[float, ...]]:
    """The runtime's remark cues and timetable."""
    from caller_runtime.services.wait_feedback import (
        FIRST_REMARK_SECONDS,
        REMARK_CUES,
        REMARK_PAUSES_SECONDS,
    )

    return tuple(REMARK_CUES), float(FIRST_REMARK_SECONDS), tuple(REMARK_PAUSES_SECONDS)


def fallback_goodbye() -> str:
    from caller_runtime.services.session_end import FALLBACK_GOODBYE

    return FALLBACK_GOODBYE


def shipped_instructions() -> str:
    from caller_runtime.composition import LIVE_DELEGATION_SUFFIX
    from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS

    return VOICE_INSTRUCTIONS + LIVE_DELEGATION_SUFFIX


def start_event(instructions: str, settings: common.ProbeSettings) -> dict[str, Any]:
    return {
        "type": "session.start",
        "session": {
            "model": settings.live_deployment,
            "instructions": common.words_for(instructions, settings.live_model),
            "audio": {"output": {"voice": settings.live_voice}},
            "delegation": {"type": "client"},
        },
    }


def commentary_event(content: str) -> dict[str, Any]:
    if not content.strip() or len(content.encode("utf-8")) > 500:
        raise ValueError("probe_commentary_invalid")
    return {"type": "session.commentary.append", "delegation_id": None, "content": content}


def cue_times(delay: float, first: float, pauses: Sequence[float]) -> list[float]:
    """When each remark cue is sent during a wait of `delay` seconds; the last pause repeats."""
    times: list[float] = []
    moment = first
    while moment < delay:
        times.append(round(moment, 3))
        moment += pauses[min(len(times), len(pauses)) - 1]
    return times


def words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", text.lower())


def is_german(text: str) -> bool:
    found = words(text)
    return bool(found) and sum(word in GERMAN_WORDS for word in found) * 4 >= len(found)


def fingerprint(text: str) -> str:
    return hashlib.sha256(" ".join(words(text)).encode("utf-8")).hexdigest()


def judge_remark(
    language: str,
    delay: float,
    index: int,
    sent_at: float,
    first_audio_at: float | None,
    transcript: str,
    previous: str | None,
) -> dict[str, Any]:
    """Classify one remark; only counts, flags and timings are kept, never the transcript."""
    latency = None if first_audio_at is None else round(first_audio_at - sent_at, 3)
    return {
        "language": language,
        "delay": int(delay),
        "remark": index,
        "latency_seconds": latency,
        "speech_starts_at": None if latency is None else round(sent_at + latency, 3),
        "words": len(words(transcript)),
        "german": is_german(transcript),
        "repeated": previous is not None and fingerprint(transcript) == previous,
    }


class Session:
    """One GPT-Live session with an open, silent microphone."""

    def __init__(self, connection: Any) -> None:
        self.connection = connection

    async def receive(self, seconds: float) -> dict[str, Any] | None:
        try:
            async with asyncio.timeout(seconds):
                raw = await self.connection.recv_bytes()
        except TimeoutError:
            return None
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise RuntimeError("live_provider_error")
        if event.get("type") == "error":
            raise RuntimeError("live_provider_error")
        return event

    async def speak(self, content: str, limit: float) -> tuple[float | None, float | None, str]:
        """Append one commentary; return first and last spoken-word time and the transcript."""
        await self.connection.send_raw(json.dumps(commentary_event(content)))
        sent = time.monotonic()
        first: float | None = None
        last: float | None = None
        transcript = ""
        while True:
            now = time.monotonic()
            if now - sent >= limit:
                break
            if last is None:
                wait = limit - (now - sent)
            else:
                wait = last + QUIET_END_SECONDS - now
                if wait <= 0:
                    break
            event = await self.receive(max(0.05, wait))
            if event is None:
                continue
            kind = event.get("type")
            if kind == "session.output_transcript.delta":
                now = time.monotonic()
                first = now if first is None else first
                last = now
                transcript += str(event.get("delta", ""))
        return (
            None if first is None else first - sent,
            None if last is None else last - sent,
            transcript,
        )


async def silence(connection: Any) -> None:
    event = json.dumps({"type": "session.input_audio.append", "audio": SILENCE})
    while True:
        await connection.send_raw(event)
        await asyncio.sleep(0.04)


async def with_session(settings: common.ProbeSettings, credential: Any, work: Any) -> Any:
    from openai import AsyncOpenAI

    token = await credential.get_token(common.TOKEN_SCOPE)
    client = AsyncOpenAI(
        api_key=token.token, base_url=settings.live_endpoint + "/openai/v1", max_retries=0
    )
    try:
        connection = await client.live.connect().enter()
        try:
            await connection.send_raw(json.dumps(start_event(shipped_instructions(), settings)))
            session = Session(connection)
            started = await session.receive(10)
            if started is None or started.get("type") != "session.started":
                raise RuntimeError("live_not_started")
            microphone = asyncio.create_task(silence(connection))
            try:
                return await work(session)
            finally:
                microphone.cancel()
                await connection.send_raw(json.dumps({"type": "session.close"}))
        finally:
            await connection.close()
    finally:
        await client.close()


async def remarks_run(session: Session, language: str, delay: float) -> list[dict[str, Any]]:
    cues, first, pauses = remark_schedule()
    if language == "de":
        await session.speak(common.GERMAN_TURN, SPEECH_LIMIT_SECONDS)
    began = time.monotonic()
    results: list[dict[str, Any]] = []
    previous: str | None = None
    for index, at in enumerate(cue_times(delay, first, pauses)):
        await asyncio.sleep(max(0.0, began + at - time.monotonic()))
        sent_at = time.monotonic() - began
        latency, _last, transcript = await session.speak(
            cues[index % len(cues)], SPEECH_LIMIT_SECONDS
        )
        first_audio = None if latency is None else sent_at + latency
        results.append(
            judge_remark(language, delay, index, sent_at, first_audio, transcript, previous)
        )
        previous = fingerprint(transcript)
    return results


async def goodbye_run(session: Session) -> dict[str, Any]:
    _first, written_last, _text = await session.speak(common.GOODBYE_TEXT, GOODBYE_LIMIT_SECONDS)
    _first, fallback_last, _text = await session.speak(fallback_goodbye(), GOODBYE_LIMIT_SECONDS)
    return {
        "goodbye_seconds": None if written_last is None else round(written_last, 3),
        "fallback_seconds": None if fallback_last is None else round(fallback_last, 3),
        "within_limit": all(
            value is not None and value <= GOODBYE_LIMIT_SECONDS
            for value in (written_last, fallback_last)
        ),
    }


def summarize(remarks: Sequence[dict[str, Any]]) -> dict[str, Any]:
    first = [item for item in remarks if item["remark"] == 0]
    on_time = sum(
        item["speech_starts_at"] is not None
        and item["speech_starts_at"] <= FIRST_REMARK_LIMIT_SECONDS
        for item in first
    )
    german = [item for item in remarks if item["language"] == "de"]
    return {
        "waits": len(first),
        "first_remark_on_time": on_time,
        "repeated": sum(item["repeated"] for item in remarks),
        "german_remarks": sum(item["german"] for item in german),
        "german_expected": len(german),
    }


async def run_all(delays: Sequence[float], languages: Sequence[str], goodbye: bool) -> int:
    settings = common.settings()
    credential = common.credential()
    remarks: list[dict[str, Any]] = []
    errors = 0
    index = 0
    try:
        for language in languages:
            for delay in delays:

                async def work(session: Session, language=language, delay=delay) -> Any:
                    return await remarks_run(session, language, delay)

                try:
                    found = await with_session(settings, credential, work)
                except Exception as error:
                    errors += 1
                    common.result(PROBE, index, "error", {"code": common.failure_code(error)})
                    index += 1
                    continue
                for item in found:
                    common.result(PROBE, index, "passed", item)
                    index += 1
                remarks.extend(found)
        goodbye_value: dict[str, Any] | None = None
        if goodbye:
            try:
                goodbye_value = await with_session(settings, credential, goodbye_run)
                common.result(PROBE, index, "passed", goodbye_value)
            except Exception as error:
                errors += 1
                common.result(PROBE, index, "error", {"code": common.failure_code(error)})
    finally:
        await credential.close()
    value = summarize(remarks) | {"errors": errors}
    if goodbye_value is not None:
        value["goodbye_within_limit"] = goodbye_value["within_limit"]
    common.result(PROBE, "total", "summary", value)
    return 0 if errors == 0 else 1


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__ or PROBE)
    parser.add_argument("--preview", action="store_true", help="print the planned calls only")
    parser.add_argument("--delays", default="5,15,25")
    parser.add_argument("--languages", default="en")
    parser.add_argument("--goodbye", action="store_true")
    options = parser.parse_args(argv)
    try:
        options.delays = [float(value) for value in options.delays.split(",") if value]
    except ValueError:
        parser.error("--delays takes comma-separated seconds")
    if not options.delays or any(not 0 < value <= 60 for value in options.delays):
        parser.error("--delays must be between 0 and 60 seconds")
    options.languages = [value for value in options.languages.split(",") if value]
    if not set(options.languages) <= {"en", "de"} or not options.languages:
        parser.error("--languages takes en and/or de")
    return options


def main(argv: Sequence[str] | None = None) -> int:
    options = parse(argv)
    if options.preview:
        calls = [
            "session.start",
            *(f"session.commentary.append.remark_{language}" for language in options.languages),
            *(["session.commentary.append.goodbye"] if options.goodbye else []),
            "session.close",
        ]
        return common.preview(PROBE, calls)
    return asyncio.run(run_all(options.delays, options.languages, options.goodbye))


if __name__ == "__main__":
    sys.exit(main())
