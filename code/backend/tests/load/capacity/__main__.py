"""Measure how many voice calls one copy of the runtime can carry (feature 735).

`docs/capacity.md` explains the command and its results. It needs no Azure: the real runtime talks
to stand-ins on this computer.
"""

import argparse
import asyncio
import json
import math
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import aiohttp
import jwt
import psutil
from aiohttp.test_utils import unused_port
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.load.capacity import peers, report, runtime

BACKEND = Path(__file__).parents[3]
# What one copy has in Azure. docs/capacity.md says how to measure another size.
PROCESSORS, MEMORY_MB = 0.5, 1024
START_SECONDS, ANSWER_SECONDS, STOP_SECONDS = 240, 10, 30
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class ProgramEnded(Exception):
    """The runtime or the stand-ins didn't start or ended by themselves."""


def permit(number: int) -> dict[str, Any]:
    """The first message of a call, signed like the management application's, one person each."""
    now, known = datetime.now(UTC).replace(microsecond=0), runtime.options()
    claims = {
        "iss": known["manager_issuer"],
        "aud": known["manager_audience"],
        "iat": int(now.timestamp()),
        "exp": int(now.timestamp()) + 30,
        "issuedAt": now.isoformat(),
        "admissionStartedAt": now.isoformat(),
        "admissionDeadlineUtc": (now + timedelta(seconds=10)).isoformat(),
        "authExpiresAt": (now + timedelta(seconds=900)).isoformat(),
        "tenantId": "capacity",
        "actorId": f"person-{number}",
        "requestId": f"request-{number}",
        "managementSessionDigest": f"{number:064x}",
        "nonce": uuid.uuid4().hex * 2,
        "mode": "speech",
    }
    token = jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": "capacity"})
    return {"type": "authenticate", "permit": token, "requestId": f"request-{number}"}


class Caller:
    """One person on the phone, who speaks all the time and hears what comes back."""

    def __init__(self, socket: aiohttp.ClientWebSocketResponse) -> None:
        self.socket = socket
        self.session = ""
        self.lost: str | None = None
        self.stopping = False
        self.silent_until = 0.0
        self.heard: list[tuple[float, float]] = []
        self.own: list[tuple[float, float]] = []
        self.commands = self.generation = self.sent = self.room = 0
        self.tasks: list[asyncio.Task[None]] = []

    @classmethod
    async def call(cls, web: aiohttp.ClientSession, port: int, number: int) -> Caller:
        caller = cls(
            await web.ws_connect(
                f"http://{runtime.HOST}:{port}/v1/conversations/voice",
                protocols=("caller.voice.v1",),
                headers={"Authorization": runtime.WORKLOAD, "X-Forwarded-Proto": "https"},
            )
        )
        await caller.socket.send_json(permit(number))
        while not caller.session and not caller.lost:
            await caller.receive("refused")
        if not caller.lost:
            caller.tasks = [asyncio.create_task(f()) for f in (caller.speak, caller.listen)]
        return caller

    async def command(self, kind: str, **fields: Any) -> None:
        self.commands += 1
        fields |= {"type": kind, "sequence": self.commands, "sessionId": self.session}
        await self.socket.send_json(fields)

    async def receive(self, stage: str) -> None:
        message = await self.socket.receive()
        now = time.monotonic()
        if message.type is aiohttp.WSMsgType.BINARY:
            _, generation, sequence = struct.unpack(">BII", message.data[:9])
            self.heard.append((peers.due_of(message.data[9:]), now))
            await self.command("audio.played", audioSequence=sequence, generation=generation)
            return
        if message.type is not aiohttp.WSMsgType.TEXT:
            self.lost = self.lost or f"{stage}: connection closed"
            return
        event = message.json()
        kind = event["type"]
        if event.get("generation", self.generation) != self.generation:
            self.generation, self.sent, self.room = event["generation"], 0, 0
        # After an error that leaves the call active, only one answer is missing.
        if kind == "ended" or (kind == "error" and event.get("cleanupStatus") != "active"):
            self.lost = f"{stage}: {event.get('reason') or event['code']}"
        elif kind == "ready":
            self.session = event["sessionId"]
        elif kind == "ping":
            await self.command("pong", nonce=event["nonce"])
        elif kind == "audio.credit":
            on_its_way = self.sent - event.get("acceptedAudioSequence", 0)
            self.room = event["availableSamples"] // (peers.PIECE_BYTES // 2) - on_its_way

    async def listen(self) -> None:
        try:
            while not self.lost:
                await self.receive("ended")
        except ConnectionError:
            self.lost = self.lost or "ended: connection closed"

    async def speak(self) -> None:
        """A piece every 20 ms; it waits here while the runtime takes no more."""
        due, waiting = time.monotonic(), deque[float]()
        while not self.lost and not self.stopping:
            await asyncio.sleep(due - time.monotonic())
            self.own.append((due, (time.monotonic() - due) * 1000))
            if due < self.silent_until:
                waiting.clear()
            else:
                waiting.append(due)
            due += peers.PIECE_SECONDS
            while waiting and self.room > 0:
                self.sent, self.room = self.sent + 1, self.room - 1
                head = struct.pack(">BII", 1, self.generation, self.sent)
                try:
                    await self.socket.send_bytes(head + peers.piece(waiting.popleft()))
                except ConnectionError:
                    return

    async def stop(self) -> None:
        self.stopping = True
        if not self.lost:
            await self.command("stop")
        await asyncio.wait(self.tasks or [asyncio.create_task(self.socket.close())])


@asynccontextmanager
async def program(module: str, port: int, *prefix: str, **given: Any) -> AsyncIterator[Any]:
    """A program that runs as long as the block, also after an error or Ctrl+C."""
    with tempfile.TemporaryFile() as log:
        command = [*prefix, sys.executable, "-m", f"tests.load.capacity.{module}"]
        started = await asyncio.create_subprocess_exec(
            *command, json.dumps({"port": port, **given}), cwd=BACKEND, stdout=log, stderr=log
        )
        try:
            end = time.monotonic() + 60
            while True:
                if started.returncode is not None or time.monotonic() > end:
                    log.seek(0)
                    print(log.read()[-2000:].decode(errors="replace"), file=sys.stderr)
                    raise ProgramEnded(f"The program {module} didn't start.")
                try:
                    (await asyncio.open_connection(runtime.HOST, port))[1].close()
                    break
                except OSError:
                    await asyncio.sleep(0.1)
            yield started
        finally:
            if started.returncode is None:
                started.terminate()
                try:
                    await asyncio.wait_for(started.wait(), STOP_SECONDS)
                except TimeoutError:
                    started.kill()
                    await started.wait()


def limits() -> list[str]:
    """The command before the runtime that gives it as much as a copy in Azure, if possible."""
    wanted = [f"CPUQuota={PROCESSORS:.0%}", f"MemoryMax={MEMORY_MB}M", "MemorySwapMax=0"]
    prefix = ["systemd-run", "--user", "--scope", "-q", *(f"-p{one}" for one in wanted)]
    if shutil.which(prefix[0]) and not subprocess.run([*prefix, "true"], check=False).returncode:
        return prefix
    print("Without limits of the processor and the memory: systemd can't set them here.")
    return []


async def step(
    calls: int, seconds: float, slower: dict[str, float], limited: list[str]
) -> dict[str, Any]:
    here, there = unused_port(), unused_port()
    key = KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    given = {"peers": there, "calls": calls, "key": key.decode()}
    async with (
        program("peers", there, **slower),
        program("runtime", here, *limited, **given) as started,
        aiohttp.ClientSession(
            f"http://{runtime.HOST}:{there}", connector=aiohttp.TCPConnector(limit=0)
        ) as web,
    ):
        try:
            return await measure(web, here, psutil.Process(started.pid), calls, seconds)
        except psutil.NoSuchProcess, aiohttp.ClientError:
            raise ProgramEnded("The runtime or the stand-ins ended by themselves.") from None


async def measure(
    web: aiohttp.ClientSession, port: int, process: Any, calls: int, seconds: float
) -> dict[str, Any]:
    callers: list[Caller] = []
    lost: Counter[str] = Counter()
    try:
        async with asyncio.timeout(START_SECONDS):
            # One after the other, as a start takes a second of the runtime.
            for number in range(calls):
                try:
                    callers.append(await Caller.call(web, port, number))
                except aiohttp.ClientError as error:
                    lost[f"refused: {type(error).__name__}"] += 1
    except TimeoutError:
        pass
    start = time.monotonic() + 1
    # A delay from the start of the calls doesn't count, and sound can't catch up while they speak.
    for caller in callers:
        caller.silent_until = start
    await web.post("/measure", json=[start, start + seconds])
    await asyncio.sleep(start - time.monotonic())
    memory, before = 0, process.cpu_times()
    while (left := start + seconds - time.monotonic()) > 0:
        memory = max(memory, process.memory_info().rss)
        await asyncio.sleep(min(left, 1))
    after = process.cpu_times()
    end = time.monotonic() + ANSWER_SECONDS
    while time.monotonic() < end:
        async with web.get("/measure") as answer:
            if not await answer.json():
                break
        await asyncio.sleep(0.5)
    async with web.get("/figures") as answer:
        figures = await answer.json()
    now = time.monotonic()
    lost["not started"] = calls - len(callers) - lost.total()
    lost.update(caller.lost for caller in callers if caller.lost)
    try:
        async with asyncio.timeout(STOP_SECONDS):
            await asyncio.gather(*(caller.stop() for caller in callers), return_exceptions=True)
    except TimeoutError:
        pass
    heard = [one for caller in callers for one in caller.heard if start <= one[0] < start + seconds]
    silent = Counter(figures["sent"]) - Counter(due for due, _ in heard)
    own = [late for caller in callers for due, late in caller.own if start <= due < start + seconds]
    return report.step(
        calls=calls,
        held=calls - lost.total(),
        handovers=figures["handovers"],
        seconds=seconds,
        processors=(after.user + after.system - before.user - before.system) / seconds,
        memory_mb=memory / 2**20,
        sound_in=figures["sound_in"],
        sound_out=[(came - due) * 1000 for due, came in heard]
        + [(now - due) * 1000 for due in silent.elements()],
        added=[report.added_ms(*one) for one in figures["requests"] if one[1]],
        unanswered=sum(not one[1] for one in figures["requests"]),
        database=figures["database"],
        lost=+lost,
        own=own + figures["own"],
    )


def computer() -> dict[str, Any]:
    found = Path("/proc/cpuinfo")
    lines = found.read_text().splitlines() if found.exists() else []
    names = [line.split(": ")[1] for line in lines if line.startswith("model name")]
    return {
        "processor": names[0] if names else platform.machine(),
        "processors": psutil.cpu_count(),
        "memory_mb": psutil.virtual_memory().total // 2**20,
        "system": f"{platform.system()} {platform.release()}",
    }


def code() -> str:
    def git(*arguments: str) -> str:
        done = subprocess.run(
            ["git", *arguments], cwd=BACKEND, capture_output=True, text=True, check=False
        )
        return done.stdout.strip()

    changed = " with changes" if git("status", "--porcelain") else ""
    return (git("rev-parse", "--short", "HEAD") or "unknown") + changed


def earlier(path: str) -> dict[str, Any]:
    """A saved result to compare with; an error of `argparse` ends the command with 2."""
    try:
        found: dict[str, Any] = json.loads(Path(path).read_text())
        if found["format"] == report.FORMAT:
            report.render(found, found)
            return found
    except OSError, ValueError, KeyError, TypeError, AttributeError:
        pass
    raise argparse.ArgumentTypeError(f"{path} isn't a result of this version of the command")


def extra(text: str) -> float:
    if not 0 <= (seconds := float(text)) < math.inf:
        raise argparse.ArgumentTypeError("a time is 0 seconds or more")
    return seconds


def duration(text: str) -> float:
    if not (seconds := extra(text)):
        raise argparse.ArgumentTypeError("a step needs more than 0 seconds")
    return seconds


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tests.load.capacity", description=__doc__)
    parser.add_argument(
        "--calls", type=int, choices=range(1, 101), metavar="N", nargs="+", default=[5, 20, 50, 100]
    )
    parser.add_argument("--seconds", type=duration, default=120)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--compare", type=earlier, metavar="FILE")
    parser.add_argument("--slower-model", type=extra, default=0)
    parser.add_argument("--slower-database", type=extra, default=0)
    given = parser.parse_args(arguments)
    now, limited = datetime.now(UTC), limits()
    result: dict[str, Any] = {
        "format": report.FORMAT,
        "time": now.isoformat(timespec="seconds"),
        "commit": code(),
        "computer": computer(),
        "limits": {"processors": PROCESSORS, "memory_mb": MEMORY_MB} if limited else None,
        "stand_ins": {
            name: {"seconds": seconds, "source": source}
            for name, (seconds, source) in peers.TIMES.items()
        },
        "seconds": given.seconds,
        "steps": [],
    }
    slower = {"model": given.slower_model, "database": given.slower_database}
    for name, added in slower.items():
        if added:
            result["stand_ins"][f"added to each answer of the {name}"] = {
                "seconds": added,
                "source": "an option of the command",
            }
    output = given.output or BACKEND.parent / ".local/capacity" / f"{now:%Y%m%dT%H%M%S}.json"
    try:
        for calls in given.calls:
            print(f"{calls} calls ...", flush=True)
            result["steps"].append(asyncio.run(step(calls, given.seconds, slower, limited)))
    except ProgramEnded as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        if result["steps"]:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, indent=1) + "\n")
            print(report.render(result, given.compare), f"Saved: {output}", sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
