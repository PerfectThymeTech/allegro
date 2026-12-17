"""Provide fresh, offline dependencies for each evaluation test."""

import os
from hashlib import sha256
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.doubles import Audit, Blob, Clock, Cosmos, Identity


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in tuple(os.environ):
        if name.startswith(("EVALUATION_", "CALLER_", "AZURE_", "OPENAI_")):
            monkeypatch.delenv(name)


@pytest.fixture
def identity() -> Identity:
    return Identity()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def cosmos() -> Cosmos:
    return Cosmos()


@pytest.fixture
def blob() -> Blob:
    return Blob()


@pytest.fixture
def records():
    return Cosmos()


@pytest.fixture
def send(settings, cosmos, records, audit, clock, assertion):
    from evaluation.api import create_app
    from tests.http import sender

    return sender(create_app(settings, cosmos, records, audit, clock.now), assertion)


@pytest.fixture
def catalogue():
    from evaluation.datasets import Catalogue

    return Catalogue("synthetic-v1", frozenset({"hours"}), frozenset({("agent", "shop")}))


@pytest.fixture
def dataset_api(settings, cosmos, records, audit, clock, assertion, blob, catalogue):
    from evaluation.api import create_app
    from tests.http import sender

    app = create_app(settings, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue)
    return sender(app, assertion)


@pytest.fixture
def restart(settings, cosmos, records, audit, clock, blob, catalogue):
    from evaluation.store import Store

    return lambda: Store(
        settings, cosmos, records, audit, clock.now, blob=blob, catalogue=catalogue
    )


@pytest.fixture
def restricted(cosmos, records, clock, blob):
    """Invent legacy state directly. No API permission or configuration can create it."""
    from evaluation.retention import sample_key

    async def seed(asset="original", *, draft=False, shared=False, legacy=False, member=False):
        entry = {
            "firstStoredAt": clock.now().isoformat(),
            "channel": "voice",
            "scenarioTag": "hours",
            "expectedTarget": {"kind": "agent", "id": "shop"},
            "duration": 1,
            "textRef": asset + ".json",
            "audioRef": asset + ".pcm",
        }
        if member:
            entry["sourcePolicy"] = "real"
        blob.objects[entry["textRef"]] = b'{"name":"invented private text"}'
        blob.objects[entry["audioRef"]] = b"synthetic bytes"
        control = {}
        if not draft:
            control["head:datasets:" + asset] = (
                None,
                {
                    "policy": "synthetic" if member else "real",
                    "counter": 2 if shared else 1,
                    "latest": "v2" if shared else "v1",
                    "etag": '"1"',
                },
            )
        for version in ("v1", "v2") if shared else ("v1",):
            pub = asset + version
            pointer = {"count": 1, "publication": pub, "updatedAt": clock.now().isoformat()}
            if draft:
                pointer.update(
                    assetId=asset,
                    draftId=asset,
                    kind="datasets",
                    owner="editor",
                    real=True,
                    etag='"1"',
                )
            key = "draft:" + asset if draft else f"pin:datasets:{asset}:{version}"
            control[key] = (None, pointer)
            await records.commit(
                "tenant:" + pub,
                {
                    "cases:0": (None, {"entries": [["case", entry]]}),
                    pub: (None, {"content": {"name": "invented private text"}}),
                },
            )
        if legacy:
            control[sample_key(entry)] = (None, {"publication": "legacy", "until": 9999999999})
            await records.commit(
                "tenant:legacy",
                {
                    "legacy": (
                        None,
                        {
                            "content": {
                                "checked": {
                                    "name": {"status": "passed", "value": "invented derived text"}
                                }
                            }
                        },
                    )
                },
            )
        await cosmos.commit("tenant", control)
        return entry

    return seed


@pytest.fixture
def model() -> AsyncMock:
    return AsyncMock(side_effect=AssertionError("unexpected model call"))


@pytest.fixture
def audit() -> Audit:
    return Audit()


@pytest.fixture(scope="session")
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def settings(signing_key):
    from evaluation.settings import Settings

    return Settings(
        environment="tests",
        tenant="tenant",
        issuer="management",
        audience="evaluation",
        tester_role="Test.User",
        keys={"test": signing_key.public_key()},
    )


@pytest.fixture
def assertion(signing_key, clock):
    def sign(method="GET", target="/v1/counts", body=b"", *, typ="evaluation+jwt", **claims):
        now = int(clock.now().timestamp())
        return jwt.encode(
            {
                "iss": "management",
                "aud": "evaluation",
                "tid": "tenant",
                "sub": "editor",
                "idtyp": "user",
                "roles": ["Configuration.Manager"],
                "jti": uuid4().hex,
                "iat": now,
                "exp": now + 30,
                "method": method,
                "target": target,
                "sha256": sha256(body).hexdigest(),
                **claims,
            },
            signing_key,
            algorithm="RS256",
            headers={"kid": "test", "typ": typ},
        )

    return sign
