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
