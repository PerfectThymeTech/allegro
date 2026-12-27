"""Revision history API: paging, access, changes and failures without content."""

import asyncio
import copy
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.contract.test_configuration_api import AuditDouble, IdentityDouble, problem

LIST = "/v2/revisions"
PRIVATE_TEXT = "synthetic-private-prompt"


class Audit(AuditDouble):
    async def record(self, record):
        self.revisions.append((record.action, record.outcome, record.actor_ref))
        return True


def repository_graph(repository, identifier):
    from management_app.adapters.configuration_repository import graph_document

    return graph_document(asyncio.run(repository.read_revision(identifier)))


@pytest.fixture
def releases(configuration_graph, validator):
    from management_app.adapters.configuration_repository import LocalConfigurationRepository
    from management_app.api.releases import create_router

    repository = LocalConfigurationRepository(validator=validator)
    identity, audit = IdentityDouble(), Audit()
    app = FastAPI()
    app.include_router(create_router(repository=repository, identity=identity, audit=audit))

    def publish(count):
        async def run():
            latest, etag = await repository.initialize(configuration_graph, actor_id="bootstrap")
            while latest["revisionNumber"] < count:
                graph = copy.deepcopy(configuration_graph)
                graph["agents"][3]["prompt"] = f"{PRIVATE_TEXT} {latest['revisionNumber'] + 1}"
                latest, etag = await repository.publish(
                    graph, if_match=etag, actor_id="manager", actor_name="System Administrator"
                )

        asyncio.run(run())
        return {row["number"]: row["id"] for row in client.get(LIST).json()["revisions"]}

    with TestClient(app) as client:
        yield client, identity, audit, repository, publish


def test_pages_start_with_the_live_revision_and_end_without_gaps(releases):
    client, _identity, _audit, _repository, publish = releases
    publish(23)
    response = client.get(LIST)
    assert response.headers["cache-control"] == "no-store"
    first = response.json()
    assert [row["number"] for row in first["revisions"]] == list(range(23, 3, -1))
    assert [row["live"] for row in first["revisions"]] == [True] + [False] * 19
    assert first["revisions"][0]["author"] == "System Administrator"
    assert first["revisions"][0]["title"] == "agent-alpha"
    assert first["next"] == 4
    last = client.get(LIST, params={"before": first["next"]}).json()
    assert [row["number"] for row in last["revisions"]] == [3, 2, 1]
    assert last["revisions"][-1]["title"] == "First revision"
    assert last["next"] is None
    assert PRIVATE_TEXT not in response.text


def test_changes_default_to_the_previous_revision_and_read_from_against(releases):
    client, _identity, _audit, _repository, publish = releases
    ids = publish(3)
    body = client.get(f"{LIST}/{ids[3]}/changes").json()
    assert (body["revision"]["number"], body["against"]["number"]) == (3, 2)
    assert [change["title"] for change in body["changes"]] == ["agent-alpha · Prompt"]
    assert [line["text"] for line in body["changes"][0]["lines"]] == [
        f"{PRIVATE_TEXT} 2",
        f"{PRIVATE_TEXT} 3",
    ]

    backwards = client.get(f"{LIST}/{ids[1]}/changes", params={"against": ids[3]}).json()
    assert (backwards["revision"]["live"], backwards["against"]["live"]) == (False, True)
    assert backwards["changes"][0]["lines"][0]["text"] == f"{PRIVATE_TEXT} 3"

    first = client.get(f"{LIST}/{ids[1]}/changes").json()
    assert first["against"] is None and first["changes"] == []


def test_a_release_note_titles_the_list_and_is_whole_only_in_the_detail(releases):
    client, _identity, _audit, repository, publish = releases
    ids = publish(2)
    graph = copy.deepcopy(repository_graph(repository, ids[2]))
    graph["agents"][3]["prompt"] = f"{PRIVATE_TEXT} 3"
    _live, etag = asyncio.run(repository.read_active())
    note = "Clearer answers\nThe desk asks first."
    asyncio.run(repository.publish(graph, if_match=etag, actor_id="manager", note=note))
    rows = client.get(LIST).json()["revisions"]
    assert [row["title"] for row in rows] == ["Clearer answers", "agent-alpha", "First revision"]
    assert "The desk asks first" not in str(rows)
    detail = client.get(f"{LIST}/{rows[0]['id']}/changes").json()
    assert detail["revision"]["note"] == note and "note" not in detail["against"]
    assert "note" not in client.get(f"{LIST}/{ids[2]}/changes").json()["revision"]


def test_a_tester_never_receives_a_release_note(releases, validator):
    from management_app.api.configuration import create_router

    class ReaderIdentity(IdentityDouble):
        async def require_reader(self, request, *, reader_role):
            return "tester-application"

    client, identity, audit, repository, publish = releases
    ids = publish(2)
    _live, etag = asyncio.run(repository.read_active())
    graph = repository_graph(repository, ids[1])
    note = "Clearer answers\nThe desk asks first."
    asyncio.run(repository.publish(graph, if_match=etag, actor_id="manager", note=note))
    live = client.get(LIST).json()["revisions"][0]
    assert live["title"] == "Clearer answers"
    identity.mode = "forbidden"
    refused = [client.get(LIST), client.get(f"{LIST}/{live['id']}/changes")]
    for response in refused:
        problem(response, 403)
    app = FastAPI()
    app.include_router(
        create_router(
            repository=repository,
            identity=ReaderIdentity(mode="forbidden"),
            validator=validator,
            audit=audit,
            reader_role="Conversation.Tester",
        )
    )
    with TestClient(app) as tester:
        configuration = tester.get("/v2/configuration")
    assert configuration.status_code == 200 and configuration.json()["revisionNumber"] == 3
    for response in (*refused, configuration):
        assert not any(line in response.text for line in note.splitlines())


def test_an_unknown_field_in_an_earlier_record_costs_only_its_details(releases):
    """What an older console does with a revision whose record has a field it doesn't know."""
    from management_app.adapters.configuration_repository import verified_revision

    client, _identity, _audit, repository, publish = releases
    ids = publish(3)
    earlier = json.loads(repository._revisions[ids[2]])
    earlier["publication"]["laterField"] = "synthetic"
    repository._revisions[ids[2]] = json.dumps(earlier).encode()
    read = repository.read_revision

    async def verified(identifier):  # as the Cosmos repository reads
        return verified_revision(await read(identifier))

    repository.read_revision = verified
    assert [row["number"] for row in client.get(LIST).json()["revisions"]] == [3, 2, 1]
    problem(client.get(f"{LIST}/{ids[2]}/changes"), 503)
    against = client.get(f"{LIST}/{ids[3]}/changes", params={"against": ids[1]})
    assert against.status_code == 200


@pytest.mark.parametrize("missing", [(3,), (1, 2, 3)], ids=["gap", "nothing-older"])
def test_a_missing_previous_revision_is_a_failure_not_another_comparison(releases, missing):
    client, _identity, _audit, repository, publish = releases
    ids = publish(4)
    for number in missing:
        del repository._revisions[ids[number]]
    path = f"{LIST}/{ids[4]}/changes"
    problem(client.get(path), 503)
    if 1 not in missing:
        assert client.get(path, params={"against": ids[1]}).json()["against"]["number"] == 1


@pytest.mark.parametrize("mode,status", [("anonymous", 401), ("forbidden", 403)])
@pytest.mark.parametrize("path", [LIST, f"{LIST}/revision-1/changes"])
def test_only_editors_read_the_history(releases, mode, status, path):
    client, identity, audit, repository, _publish = releases
    identity.mode = mode
    repository.read_active = repository.read_revision = None
    problem(client.get(path), status)
    assert audit.revisions == [("authorization.check", "denied", "anonymous")]


def test_reading_the_history_writes_nothing(releases):
    client, _identity, _audit, repository, publish = releases
    ids = publish(3)

    def stored():
        names = ("_state", "_revisions", "_admissions", "_security_audits")
        return copy.deepcopy([getattr(repository, name) for name in names])

    before = stored()
    for url in (LIST, f"{LIST}/{ids[3]}/changes", f"{LIST}/{ids[1]}/changes?against={ids[3]}"):
        assert client.get(url).status_code == 200
        assert client.post(url).status_code == client.delete(url).status_code == 405
    assert stored() == before


def test_unusable_requests_are_rejected(releases):
    client, _identity, _audit, _repository, publish = releases
    ids = publish(2)
    path = f"{LIST}/{ids[2]}/changes"
    for query in ("before=0", "before=x", "before=²", "before=1&before=2", "limit=500"):
        problem(client.get(f"{LIST}?{query}"), 422)
    problem(client.get(path, params={"against": ids[2]}), 422)
    problem(client.get(path, params={"other": "1"}), 422)
    problem(client.get(path, params={"against": "active"}), 404)
    for missing in ("revision-missing", "active", "security-authority"):
        problem(client.get(f"{LIST}/{missing}/changes"), 404)


def test_failures_and_logs_never_contain_configuration_content(releases, caplog):
    client, _identity, _audit, repository, publish = releases
    ids = publish(2)
    path = f"{LIST}/{ids[2]}/changes"

    async def fail(*_args, **_options):
        raise RuntimeError(PRIVATE_TEXT)

    with caplog.at_level(logging.DEBUG):
        assert client.get(path).status_code == 200
        repository.list_revisions = repository.read_revision = fail
        for url in (LIST, path):
            assert PRIVATE_TEXT not in str(problem(client.get(url), 503))
    assert PRIVATE_TEXT not in caplog.text
