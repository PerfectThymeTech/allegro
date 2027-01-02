"""The command that measures how many calls one copy of the runtime can carry (feature 735)."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager, suppress

import httpx
import jwt
import psutil
import pytest
from aiohttp import web
from aiohttp.test_utils import unused_port
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.load.capacity import __main__ as capacity
from tests.load.capacity import peers, report, runtime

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


def test_a_step_that_is_not_carried_is_no_failure(monkeypatch, tmp_path, capfd):
    async def measured(calls, seconds, slower, limited):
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
    assert capacity.main(["--calls", "5", "--output", str(tmp_path / "result.json")]) == 0
    assert "1 refused: busy" in capfd.readouterr().out


def test_each_call_has_a_person_of_its_own():
    people = [
        jwt.decode(capacity.permit(number)["permit"], options={"verify_signature": False})
        for number in range(100)
    ]
    for claim in ("actorId", "managementSessionDigest", "nonce", "requestId"):
        assert len({person[claim] for person in people}) == 100
