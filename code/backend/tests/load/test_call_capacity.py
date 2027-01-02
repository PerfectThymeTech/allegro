"""The command that measures how many calls one copy of the runtime can carry (feature 735)."""

import asyncio
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
import pytest
from aiohttp import web
from aiohttp.test_utils import unused_port
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.load.capacity import peers, runtime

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
