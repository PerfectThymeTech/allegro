"""Provide fresh, offline dependencies for each evaluation test."""

import os
from unittest.mock import AsyncMock

import pytest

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
