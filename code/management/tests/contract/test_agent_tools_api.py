"""Blocked tools API: this agent's blocks only, access and failures without content."""

import asyncio
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import IdentityDouble, problem
from tests.contract.test_releases_api import PRIVATE_TEXT, Audit

ALPHA, BETA = "agent-alpha", "agent-beta"
ACCOUNT = "synthetic-account-id"


def path(agent=ALPHA):
    return f"/v2/agents/{agent}/blocked-tools"


@pytest.fixture
def blocked(capability_graph, validator):
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.api.agent_tools import create_router

    repository = LocalConfigurationRepository(validator=validator)
    capability_graph["agents"][3]["prompt"] = PRIVATE_TEXT
    asyncio.run(repository.initialize(capability_graph, actor_id=ACCOUNT))
    authority = asyncio.run(repository.read_authority())
    asyncio.run(
        repository.revoke_capabilities(
            {
                "disabledToolIds": ["tool-blocked"],
                "disabledConnectionIds": ["connection-blocked"],
                "revokedAssignments": [
                    {"agentId": agent, "toolId": "tool-public", "actionName": action}
                    for agent, action in ((ALPHA, "lookup"), (BETA, "search"))
                ],
            },
            if_match=authority["_etag"],
            actor_id=ACCOUNT,
        )
    )
    identity, audit = IdentityDouble(), Audit()
    app = FastAPI()
    app.include_router(create_router(repository=repository, identity=identity, audit=audit))
    with TestClient(app) as client:
        yield client, identity, audit, repository


def test_an_editor_reads_the_blocks_of_one_agent(blocked):
    client, _identity, audit, _repository = blocked
    response = client.get(path())
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "toolIds": ["tool-blocked"],
        "connectionIds": ["connection-blocked"],
        "assignments": [{"toolId": "tool-public", "actionName": "lookup"}],
    }
    never_published = client.get(path("agent-new"))
    assert never_published.json() == {**response.json(), "assignments": []}
    assert not audit.revisions


@pytest.mark.parametrize("record", ["missing", "invalid", "unreadable", "slow"])
def test_a_record_that_cannot_be_read_is_a_failure(blocked, record, monkeypatch):
    from management_app.api import agent_tools

    client, _identity, _audit, repository = blocked
    document = asyncio.run(repository.read_authority())

    async def read():
        if record == "unreadable":
            raise RuntimeError(PRIVATE_TEXT)
        if record == "slow":
            await asyncio.Event().wait()
        return None if record == "missing" else {**document, "disabledToolIds": "tool-blocked"}

    repository.read_authority = read
    monkeypatch.setattr(agent_tools, "TIME_LIMIT", 0.05)
    response = client.get(path())
    problem(response, 503)
    assert response.json()["code"] == "configuration_unavailable"


@pytest.mark.parametrize("mode,status", [("anonymous", 401), ("forbidden", 403)])
def test_only_editors_read_the_blocks(blocked, mode, status):
    client, identity, audit, repository = blocked
    identity.mode = mode
    repository.read_authority = None
    problem(client.get(path()), status)
    problem(client.get(path("-agent")), status)
    assert audit.revisions == [("authorization.check", "denied", "anonymous")] * 2


def test_unusable_requests_are_rejected(blocked):
    client, _identity, _audit, _repository = blocked
    problem(client.get(path() + "?agent=agent-beta"), 422)
    for agent in ("-agent", "agent%20alpha", "a" * 129):
        problem(client.get(path(agent)), 422)


def test_answers_and_logs_hold_only_this_agents_identifiers(blocked, caplog):
    client, _identity, _audit, repository = blocked

    async def fail():
        raise RuntimeError(PRIVATE_TEXT)

    with caplog.at_level(logging.DEBUG):
        answers = [client.get(path())]
        repository.read_authority = fail
        answers.append(client.get(path()))
    problem(answers[1], 503)
    texts = [json.dumps(answer.json()) for answer in answers] + [caplog.text]
    for text in texts:
        for private in (PRIVATE_TEXT, ACCOUNT, BETA, "search", "olicyVersion", "etag", "secret:"):
            assert private not in text
