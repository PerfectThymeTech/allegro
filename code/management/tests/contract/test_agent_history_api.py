"""Agent history API: which revisions it lists, paging, access and failures without content."""

import asyncio
import copy
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import IdentityDouble, problem
from tests.contract.test_releases_api import PRIVATE_TEXT, Audit

ALPHA, BETA, PEER = "agent-alpha", "agent-beta", "agent-alpha-peer"
PRIVATE_NAME = "Synthetic private name"
ACCOUNT = "synthetic-account-id"
EDITOR = "System Administrator"


def path(agent=ALPHA):
    return f"/v2/agents/{agent}/revisions"


class Store:
    """Publishes one revision for each call, and rewrites stored ones as older releases did."""

    def __init__(self, repository, graph):
        self.repository, self.graph = repository, copy.deepcopy(graph)
        self.graph["agents"][3]["name"] = PRIVATE_NAME
        self.active, self.etag = asyncio.run(
            repository.initialize(copy.deepcopy(self.graph), actor_id=ACCOUNT)
        )

    def publish(self, *changed, add=(), remove=()):
        number = self.active["revisionNumber"] + 1
        agents = self.graph["agents"]
        agents.extend({**agents[3], "agentId": added, "name": f"Peer {number}"} for added in add)
        self.graph["agents"] = [agent for agent in agents if agent["agentId"] not in remove]
        for agent in self.graph["agents"]:
            if agent["agentId"] in changed:
                agent["prompt"] = f"{PRIVATE_TEXT} {number}"
        self.graph["communities"][0]["routingDescription"] = f"Revision {number}"
        self.active, self.etag = asyncio.run(
            self.repository.publish(
                copy.deepcopy(self.graph),
                if_match=self.etag,
                actor_id=ACCOUNT,
                actor_name=EDITOR,
            )
        )

    def rewrite(self, change):
        for identifier, body in list(self.repository._revisions.items()):
            document = json.loads(body)
            change(document)
            self.repository._revisions[identifier] = json.dumps(document).encode()
            if identifier == self.active["id"]:
                state = self.repository._state
                self.repository._state = (self.repository._revisions[identifier], *state[1:])

    def remove(self, number):
        for identifier, body in list(self.repository._revisions.items()):
            if json.loads(body)["revisionNumber"] == number:
                del self.repository._revisions[identifier]


@pytest.fixture
def history(configuration_graph, validator):
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.api.agent_history import create_router

    repository = LocalConfigurationRepository(validator=validator)
    identity, audit = IdentityDouble(), Audit()
    app = FastAPI()
    app.include_router(create_router(repository=repository, identity=identity, audit=audit))
    with TestClient(app) as client:
        yield client, identity, audit, Store(repository, configuration_graph)


def numbers(body):
    return [row["number"] for row in body["revisions"]]


def test_only_the_revisions_that_changed_the_agent_are_listed(history):
    client, _identity, _audit, store = history
    for changed in ((ALPHA,), (BETA,), (), (ALPHA, BETA), (BETA,)):
        store.publish(*changed)
    response = client.get(path())
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert numbers(body) == [5, 2, 1]
    assert [row["created"] for row in body["revisions"]] == [False, False, True]
    assert [row["author"] for row in body["revisions"]] == [EDITOR, EDITOR, ""]
    assert all(row["publishedAt"].endswith("Z") for row in body["revisions"])
    assert body["next"] is None
    assert set(body["revisions"][0]) == {"number", "publishedAt", "author", "created"}


def test_pages_have_no_gaps_or_duplicates_after_a_new_publication(history):
    client, _identity, _audit, store = history
    for _ in range(12):
        store.publish(ALPHA)
        store.publish(BETA)
    first = client.get(path()).json()
    assert numbers(first) == list(range(24, 5, -2)) and first["next"] == 6
    store.publish(ALPHA)
    last = client.get(path(), params={"before": first["next"]}).json()
    assert numbers(last) == [4, 2, 1] and last["next"] is None
    assert client.get(path(), params={"before": 1}).json() == {"revisions": [], "next": None}
    ahead = client.get(path(), params={"before": 900}).json()
    assert ahead == client.get(path()).json()


def test_a_page_that_ends_with_the_creation_offers_nothing_older(history):
    client, _identity, _audit, store = history
    for _ in range(9):
        store.publish(ALPHA)
    body = client.get(path()).json()
    assert len(body["revisions"]) == 10
    assert body["revisions"][-1]["created"] is True and body["next"] is None


def test_an_agent_added_later_was_created_by_that_revision(history):
    client, _identity, _audit, store = history
    assert client.get(path(PEER)).json() == {"revisions": [], "next": None}
    store.publish(BETA)
    store.publish(add=[PEER])
    store.publish(PEER)
    body = client.get(path(PEER)).json()
    assert [(row["number"], row["created"]) for row in body["revisions"]] == [
        (4, False),
        (3, True),
    ]
    store.publish(remove=[PEER])
    assert client.get(path(PEER)).json() == {"revisions": [], "next": None}


@pytest.mark.parametrize("record", ["no stamps", "no publication"])
def test_revisions_without_records_lead_to_the_creation(history, record):
    client, _identity, _audit, store = history
    store.publish()
    store.publish(add=[PEER])
    for _ in range(60):
        store.publish()

    def older(document):
        if record == "no publication":
            document["publication"] = None
        else:
            document["publication"]["agentStamps"] = {}

    store.rewrite(older)
    reads = []
    listed = store.repository.list_revisions

    async def counted(**options):
        reads.append(options["limit"])
        return await listed(**options)

    store.repository.list_revisions = counted
    body = client.get(path(PEER)).json()
    assert [(row["number"], row["created"]) for row in body["revisions"]] == [(3, True)]
    assert body["revisions"][0]["author"] == (EDITOR if record == "no stamps" else "")
    assert body["revisions"][0]["publishedAt"]
    assert body["next"] is None and len(reads) == 2
    # A change after the records began still comes first.
    store.active, store.etag = asyncio.run(store.repository.read_active())
    store.publish(PEER)
    assert numbers(client.get(path(PEER)).json()) == [64, 3]


@pytest.mark.parametrize("stamped", [True, False])
def test_a_gap_is_a_failure_not_a_shorter_history(history, stamped):
    client, _identity, _audit, store = history
    for _ in range(3):
        store.publish(ALPHA)
    if not stamped:
        store.rewrite(lambda document: document["publication"].update(agentStamps={}))
    store.remove(2)
    problem(client.get(path()), 503)


@pytest.mark.parametrize("mode,status", [("anonymous", 401), ("forbidden", 403)])
def test_only_editors_read_the_history(history, mode, status):
    client, identity, audit, store = history
    identity.mode = mode
    store.repository.read_active = store.repository.list_revisions = None
    problem(client.get(path()), status)
    assert audit.revisions == [("authorization.check", "denied", "anonymous")]


def test_unusable_requests_are_rejected(history):
    client, _identity, _audit, _store = history
    for query in ("before=0", "before=x", "before=²", "before=1&before=2", "limit=500"):
        problem(client.get(f"{path()}?{query}"), 422)
    for agent in ("-agent", "agent%20alpha", "a" * 129):
        problem(client.get(path(agent)), 422)


def test_answers_failures_and_logs_contain_no_private_text(history, caplog):
    client, _identity, _audit, store = history
    store.publish(ALPHA)

    async def fail(*_args, **_options):
        raise RuntimeError(PRIVATE_TEXT)

    with caplog.at_level(logging.DEBUG):
        answers = [client.get(path())]
        assert answers[0].status_code == 200
        for port in ("list_revisions", "read_active"):
            setattr(store.repository, port, fail)
            answers.append(client.get(path()))
            problem(answers[-1], 503)
    for text in (*(answer.text for answer in answers), caplog.text):
        assert not any(private in text for private in (PRIVATE_TEXT, PRIVATE_NAME, ACCOUNT))
