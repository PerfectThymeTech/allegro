"""The command that measures how many calls one copy of the runtime can carry (feature 735)."""

import asyncio
import base64
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import time
from contextlib import asynccontextmanager, contextmanager, suppress
from types import SimpleNamespace

import aiohttp
import httpx
import jwt
import psutil
import pytest
from aiohttp import WSMsgType, web
from aiohttp.test_utils import TestServer, unused_port
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from caller_runtime.adapters import foundry_text
from tests.load.capacity import __main__ as capacity
from tests.load.capacity import peers, report, runtime
from tests.model_server import ToLocal

BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def public_key():
    public = rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()
    return public.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


@contextmanager
def program(*arguments):
    started = subprocess.Popen([sys.executable, *arguments], cwd=BACKEND)
    try:
        yield started
    finally:
        started.terminate()
        started.wait(30)


def test_the_stand_in_for_the_database_answers_the_real_client_like_the_service():
    async def scenario():
        window = peers.Window()
        store = peers.Database(window)
        app = web.Application()
        app.add_routes(store.routes())
        runner = web.AppRunner(app)
        await runner.setup()
        port = unused_port()
        await web.TCPSite(runner, "127.0.0.1", port).start()
        client = runtime.database(f"http://127.0.0.1:{port}", retry_total=0)
        container = client.get_database_client("capacity").get_container_client("call-sessions")
        with pytest.raises(CosmosHttpResponseError) as missing:
            await container.read_item("none", partition_key="none")
        window.start, window.end = time.monotonic(), float("inf")
        created = await container.create_item({"id": "one", "value": 1})
        found = await container.read_item("one", partition_key="one")
        changed = await container.replace_item(
            "one",
            {"id": "one", "value": 2},
            etag=created["_etag"],
            match_condition=MatchConditions.IfNotModified,
        )
        with pytest.raises(CosmosHttpResponseError) as old:
            await container.replace_item(
                "one",
                {"id": "one", "value": 3},
                etag=created["_etag"],
                match_condition=MatchConditions.IfNotModified,
            )
        with pytest.raises(CosmosHttpResponseError) as twice:
            await container.create_item({"id": "one"})
        with pytest.raises(CosmosHttpResponseError) as unknown:
            await container.delete_item("one", partition_key="one")
        last = await container.read_item("one", partition_key="one")
        await client.close()
        await runner.cleanup()
        refused = [error.value.status_code for error in (missing, old, twice, unknown)]
        assert refused == [404, 412, 409, 405]
        assert (found["value"], changed["value"], last["value"]) == (1, 2, 2)
        assert store.counts == {"reads": 2, "writes": 4, "repeated": 1}

    asyncio.run(scenario())


def test_one_write_in_a_hundred_is_slow_with_the_same_ones_in_each_run(monkeypatch):
    async def times():
        waited = []

        async def sleep(seconds):
            waited.append(seconds)

        monkeypatch.setattr(peers.asyncio, "sleep", sleep)
        store = peers.Database(peers.Window())
        await store.read()
        for _ in range(10_000):
            await store.write()
        return waited

    first, second = asyncio.run(times()), asyncio.run(times())
    assert first == second and first[0] == 0.02
    assert set(first[1:]) == {0.03, 0.14}
    assert 80 <= first.count(0.14) <= 120


@pytest.mark.parametrize(
    ("words", "routing", "expected"),
    [
        ("hello", False, 1.0),
        ("case 1 3", False, 1.6),
        ("case 1 0 handover", True, 1.3),
        ("case 1 0 handover", False, 1.6),
        # One handover in ten takes 4.1 s with its answer instead of 2.9 s.
        ("case 10 0 handover", True, 2.5),
    ],
)
def test_the_stand_ins_for_the_models_are_as_slow_as_in_int(monkeypatch, words, routing, expected):
    waited = []

    async def sleep(seconds):
        waited.append(seconds)

    async def body():
        tool = {"name": "handover_beta", "description": "Synthetic beta routing"}
        prompt = "Synthetic routing prompt" if routing else "Synthetic prompt"
        return json.dumps({"instructions": prompt, "tools": [tool], "input": words})

    monkeypatch.setattr(peers.asyncio, "sleep", sleep)
    for slower in (0, 0.5):
        waited.clear()
        models = peers.Models(peers.Window(), slower)
        asyncio.run(models.text(SimpleNamespace(text=body)))
        assert waited == [pytest.approx(expected + slower)]
        voice = peers.Call(models, None, 0)
        voice.say(words, 100.0)
        assert (voice.first, voice.until) == pytest.approx((101.4 + slower, 106.4 + slower))


LIMITS = """
from pydantic import ValidationError
from caller_runtime.domain.conversation import TestAuthority
from tests.load.capacity.runtime import raise_limit

def accepted(calls):
    try:
        TestAuthority.model_validate({"slots": [None] * calls})
    except ValidationError as error:
        return not any(e["type"] == "too_long" for e in error.errors())

before = accepted(5), accepted(6)
raise_limit(100)
print(before, (accepted(100), accepted(101)))
"""


def test_only_the_process_of_the_command_accepts_more_calls():
    done = subprocess.run(
        [sys.executable, "-c", LIMITS], cwd=BACKEND, capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "(True, False) (True, False)"
    from caller_runtime.domain.conversation import TestAuthority

    assert TestAuthority.model_fields["slots"].metadata[0].max_length == 5


STARTED = """
import runpy
import uvicorn
from caller_runtime.domain.conversation import TestAuthority

uvicorn.run = lambda *_, **__: None
found = runpy.run_module("tests.load.capacity.runtime", run_name="__main__")
print(found["runtime"]._max_calls, TestAuthority.model_fields["slots"].metadata[0].max_length)
"""


def test_the_runtime_of_the_command_accepts_the_calls_of_its_step():
    given = json.dumps({"port": 1, "peers": 1, "calls": 20, "key": public_key()})
    done = subprocess.run(
        [sys.executable, "-c", STARTED, given],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.split() == ["20", "20"]


def test_each_call_has_its_own_connections_to_the_models(monkeypatch):
    """With shared ones, the first call that ends would end the requests of all others."""
    monkeypatch.setattr(foundry_text, "connection_pool", foundry_text.connection_pool)
    built = runtime.build(peers=1, calls=5, key=public_key())
    assert built._text_transport is None
    first, second = foundry_text.connection_pool(), foundry_text.connection_pool()
    assert isinstance(first, ToLocal) and first.pool is not second.pool


def test_the_runtime_starts_against_the_stand_ins():
    here, there = unused_port(), unused_port()
    stand_ins = json.dumps({"port": there, "model": 0, "database": 0})
    given = json.dumps({"port": here, "peers": there, "calls": 100, "key": public_key()})
    with (
        program("-m", "tests.load.capacity.peers", stand_ins),
        program("-m", "tests.load.capacity.runtime", given) as started,
    ):
        end = time.monotonic() + 60
        while True:
            assert started.poll() is None and time.monotonic() < end
            try:
                answer = httpx.get(f"http://127.0.0.1:{here}/healthz")
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        assert answer.status_code == 200


def command(*arguments):
    return subprocess.Popen(
        [sys.executable, "-m", "tests.load.capacity", *arguments],
        cwd=BACKEND,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )


def programs(started):
    """What still runs of the command and the programs that it started."""
    found = []
    for one in psutil.process_iter(["cmdline"]):
        with suppress(ProcessLookupError):
            if os.getsid(one.pid) == started.pid:
                found.append(" ".join(one.info["cmdline"] or []))
    return found


def test_the_short_version_holds_five_calls_and_reports_every_figure(tmp_path):
    saved = tmp_path / "result.json"
    started = command("--calls", "5", "--seconds", "15", "--output", str(saved))
    shown, errors = started.communicate(timeout=90)
    assert started.returncode == 0, errors
    text = saved.read_text()
    result = json.loads(text)
    (step,) = result["steps"]
    assert step["lost"] == {}, step["lost"]
    assert (step["calls"], step["held"], step["handovers"]) == (5, 5, 5)
    # Two requests for each call, at the start and after ten seconds.
    assert (step["answers"], step["unanswered"]) == (10, 0)
    for name in ("processors", "memory_mb", "reads", "writes"):
        assert step[name] > 0, name
    for name in ("sound_in_ms", "sound_out_ms", "added_ms"):
        assert len(step[name]) == 3 and None not in step[name], name
    assert step.keys() == {
        "calls",
        "held",
        "handovers",
        "processors",
        "memory_mb",
        "sound_in_ms",
        "sound_out_ms",
        "added_ms",
        "answers",
        "unanswered",
        "reads",
        "writes",
        "repeated_writes",
        "lost",
        "reliable",
        "broken",
    }
    # Nothing that names a person, a computer or the words of a call.
    for private in ("person-", "case", "synthetic", "Synthetic", socket.gethostname(), "127.0.0.1"):
        assert private not in text
    if result["limits"] is None:
        assert "Without limits" in shown and "runtime: no limits" in shown
    assert str(saved) in shown
    assert programs(started) == []


def test_the_command_says_when_it_cannot_limit_the_runtime(capfd, monkeypatch):
    monkeypatch.setattr(capacity.shutil, "which", lambda _name: None)
    assert capacity.limits() == []
    assert "Without limits of the processor" in capfd.readouterr().out


@pytest.mark.parametrize("works", [True, False])
def test_the_runtime_gets_half_a_processor_and_1_gb_where_that_works(monkeypatch, capfd, works):
    tried = []

    def run(arguments, **_options):
        tried.append(arguments)
        return SimpleNamespace(returncode=int(not works))

    monkeypatch.setattr(capacity.shutil, "which", lambda name: name)
    monkeypatch.setattr(capacity.subprocess, "run", run)
    prefix = capacity.limits()
    assert {"-pCPUQuota=50%", "-pMemoryMax=1024M", "-pMemorySwapMax=0"} <= set(tried[0])
    assert prefix == (tried[0][:-1] if works else [])
    assert ("Without limits" in capfd.readouterr().out) is not works


def test_only_the_runtime_is_limited_and_only_the_stand_ins_get_slower(monkeypatch):
    started = {}

    @asynccontextmanager
    async def program(module, _port, *prefix, **given):
        started[module] = prefix, given
        yield SimpleNamespace(pid=os.getpid())

    async def measure(*_arguments):
        return {}

    monkeypatch.setattr(capacity, "program", program)
    monkeypatch.setattr(capacity, "measure", measure)
    slower = {"model": 0.2, "database": 0.1}
    asyncio.run(capacity.step(7, 1, slower, ["limit"]))
    assert started["peers"] == ((), slower)
    prefix, given = started["runtime"]
    assert prefix == ("limit",) and given["calls"] == 7


@pytest.mark.parametrize("calls", ["0", "101"])
def test_a_wrong_number_of_calls_is_a_wrong_option(calls):
    with pytest.raises(SystemExit) as stopped:
        capacity.main(["--calls", calls])
    assert stopped.value.code == 2


def test_a_program_that_does_not_start_ends_the_command(tmp_path, monkeypatch, capfd):
    saved = tmp_path / "result.json"
    monkeypatch.setattr(capacity.sys, "executable", "/bin/false")
    assert capacity.main(["--calls", "5", "--output", str(saved)]) == 1
    assert "didn't start" in capfd.readouterr().err
    assert not saved.exists()


def test_all_steps_run_and_one_that_is_not_carried_is_no_failure(monkeypatch, tmp_path, capfd):
    steps = []

    async def measured(calls, seconds, slower, limited):
        steps.append((calls, seconds))
        return report.step(
            calls=calls,
            held=calls - 1,
            handovers=calls,
            seconds=seconds,
            processors=1,
            memory_mb=1,
            sound_in=[1],
            sound_out=[500],
            added=[1],
            unanswered=0,
            database={},
            lost={"refused: busy": 1},
            own=[1],
        )

    monkeypatch.setattr(capacity, "step", measured)
    saved = tmp_path / "result.json"
    assert capacity.main(["--output", str(saved), "--slower-database", "0.1"]) == 0
    assert steps == [(5, 120), (20, 120), (50, 120), (100, 120)]
    result = json.loads(saved.read_text())
    head = ["git", "rev-parse", "--short", "HEAD"]
    assert result["commit"].split()[0] == subprocess.check_output(head, text=True).strip()
    assert result["computer"] == capacity.computer()
    named = {name: (one["seconds"], one["source"]) for name, one in result["stand_ins"].items()}
    slower = {"added to each answer of the database": (0.1, "an option of the command")}
    assert named == peers.TIMES | slower
    assert "1 refused: busy" in capfd.readouterr().out


def test_each_call_has_a_person_of_its_own():
    people = [
        jwt.decode(capacity.permit(number)["permit"], options={"verify_signature": False})
        for number in range(100)
    ]
    for claim in ("actorId", "managementSessionDigest", "nonce", "requestId"):
        assert len({person[claim] for person in people}) == 100


def measured(behave, calls, seconds=0.5):
    """A short step against a small server instead of the runtime."""

    async def voice(request):
        socket = web.WebSocketResponse(protocols=("caller.voice.v1",))
        await socket.prepare(request)
        number = int((await socket.receive_json())["requestId"].removeprefix("request-"))
        await behave(number, socket)
        return socket

    async def scenario():
        small = web.Application()
        small.add_routes([web.get("/v1/conversations/voice", voice)])
        async with (
            TestServer(small) as runtime_server,
            TestServer(peers.application()) as stand_ins,
        ):
            async with aiohttp.ClientSession(str(stand_ins.make_url("/"))) as client:
                return await capacity.measure(
                    client, runtime_server.port, psutil.Process(), calls, seconds
                )

    return asyncio.run(scenario())


async def hold(socket):
    """A call without a fault: it lasts until the caller stops it."""
    await socket.send_json({"type": "ready", "sessionId": "one"})
    async for message in socket:
        if message.type is WSMsgType.TEXT and message.json()["type"] == "stop":
            return


def test_a_refused_call_and_one_that_ends_too_early_are_named():
    async def behave(number, socket):
        if number == 0:
            await socket.send_json({"type": "error", "code": "capacity_exhausted"})
        elif number == 1:
            await socket.send_json({"type": "ready", "sessionId": "one"})
            await socket.send_json({"type": "ended", "reason": "provider_failure"})
        elif number == 2:
            await socket.send_json({"type": "ready", "sessionId": "one"})
        elif number == 3:
            # Only one answer failed: the runtime and the browser keep this call.
            failed = {"code": "upstream_unavailable", "cleanupStatus": "active"}
            await socket.send_json({"type": "error", **failed})
            await hold(socket)
        else:
            await hold(socket)

    step = measured(behave, 5)
    assert step["held"] == 2 and "lost calls" in step["broken"]
    assert step["lost"] == {
        "ended: connection closed": 1,
        "ended: provider_failure": 1,
        "refused: capacity_exhausted": 1,
    }


def test_only_sound_from_callers_in_the_measured_time_counts():
    window = peers.Window()
    window.start, window.end = 100.0, 200.0
    models = peers.Models(window)
    call = peers.Call(models, None, 0)

    async def scenario():
        for due in (99.0, 150.0, 201.0):
            sound = base64.b64encode(peers.piece(due)).decode()
            await call.receive({"type": "session.input_audio.append", "audio": sound})

    asyncio.run(scenario())
    assert len(models.sound_in) == 1


@pytest.fixture
def started_models(monkeypatch):
    """The models of a short step, as soon as its measured time is known."""
    made = []

    class Models(peers.Models):
        def __init__(self, *arguments):
            super().__init__(*arguments)
            made.append(self)

    monkeypatch.setattr(peers, "Models", Models)
    monkeypatch.setattr(capacity, "ANSWER_SECONDS", 0.1)

    async def models():
        while made[0].window.start == float("inf"):  # noqa: ASYNC110 - the condition is a value
            await asyncio.sleep(0.01)
        return made[0]

    return models


@pytest.mark.parametrize("late", ["callers", "stand-ins"])
def test_late_callers_or_stand_ins_make_the_step_unreliable(started_models, late):
    async def behave(_number, socket):
        holding = asyncio.create_task(hold(socket))
        models = await started_models()
        models.own += [500.0] * 5 if late == "stand-ins" else [0.0]
        if late == "callers":
            await asyncio.sleep(models.window.start + 0.1 - time.monotonic())
            time.sleep(0.2)  # noqa: ASYNC251 - the callers share this loop and have to wait
        await holding

    assert measured(behave, 1)["reliable"] is False


def test_sound_that_still_waits_at_the_end_counts_with_its_delay_so_far(started_models):
    async def behave(_number, socket):
        holding = asyncio.create_task(hold(socket))
        models = await started_models()
        # The voice spoke once, and nothing of either side ever arrived.
        call = peers.Call(models, None, 0)
        call.sent.append(models.window.start)
        models.open.add(call)
        # Sound from before the measured time is a minute late, which must not count.
        early = peers.piece(models.window.start - 60)
        await socket.send_bytes(struct.pack(">BII", 1, 0, 1) + early)
        # One request got its answer, the other one never did.
        models.asked |= {(0, 0): models.window.start, (0, 1): models.window.start}
        models.answered[0, 0] = models.window.start + 0.01
        await holding

    step = measured(behave, 1)
    assert step["lost"] == {}
    assert step["broken"] == ["handovers", "sound in", "sound out", "added time"]
    assert (step["answers"], step["unanswered"]) == (1, 1)
    assert step["sound_out_ms"][0] >= 500 and step["sound_out_ms"][2] < 30_000
    assert step["sound_in_ms"][0] >= 200 and step["sound_in_ms"][2] >= 450


def test_a_runtime_that_stops_answering_ends_the_step_after_its_limits(monkeypatch):
    monkeypatch.setattr(capacity, "START_SECONDS", 1)
    monkeypatch.setattr(capacity, "STOP_SECONDS", 0.5)

    async def behave(number, socket):
        if number == 0:
            await socket.send_json({"type": "ready", "sessionId": "one"})
        # Neither a start nor a stop gets an answer.
        await asyncio.sleep(60)

    start = time.monotonic()
    step = measured(behave, 3)
    assert time.monotonic() - start < 20
    assert step["lost"] == {"not started": 2}


def test_stopping_the_command_while_it_starts_leaves_no_program():
    started = command("--calls", "5")
    end = time.monotonic() + 60
    while not any("tests.load.capacity.runtime" in one for one in programs(started)):
        assert started.poll() is None and time.monotonic() < end
        time.sleep(0.05)
    started.send_signal(signal.SIGINT)
    started.communicate(timeout=60)
    assert started.returncode != 0
    assert programs(started) == []
