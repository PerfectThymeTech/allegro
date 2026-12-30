"""US4 publication preserves immutable revisions and immediate current permission ordering."""

import asyncio
import copy
import hashlib
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from tests.contract.test_drafts import command, headers, publish
from tests.contract.test_drafts import draft_access as draft_access
from tests.contract.test_drafts import draft_api as draft_api
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


@pytest.fixture
def notified(configuration_graph):
    """The publish request on doubles; returns its status after every event has settled."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from management_app.adapters.notification_store import NotificationStore
    from management_app.api.configuration import create_router
    from management_app.services.notifications import Notifications
    from tests.contract import test_configuration_api as doubles
    from tests.notifications_double import Log, NotificationsDouble

    container, log = NotificationsDouble(), Log()
    service = Notifications(NotificationStore(container), log)
    validator = doubles.ValidatorDouble()

    def run(*, enabled=True, etag=doubles.ETAG, **ports):
        repository = ports.get("repository") or doubles.RepositoryDouble(
            doubles.revision(configuration_graph, 12, "bootstrap-fixture")
        )
        app = FastAPI()
        app.include_router(
            create_router(
                repository=repository,
                identity=doubles.IdentityDouble(),
                validator=validator,
                audit=doubles.AuditDouble(),
                notifications=service if enabled else None,
            )
        )
        with TestClient(app) as client:
            answer = client.put(
                "/v2/configuration", json=configuration_graph, headers={"If-Match": etag}
            )
            open_sends = len(service._sending)
            client.portal.call(service.settle)
        return answer, open_sends

    run.container, run.log, run.validator, run.doubles = container, log, validator, doubles
    return run


@pytest.mark.parametrize("fault", [None, "failing", "hanging"])
def test_a_notification_never_changes_or_delays_a_publish(notified, fault):
    from tests.notifications_double import FAILED

    expected, _ = notified(enabled=False)
    assert expected.status_code == 200 and notified.container.calls == []
    if fault:
        setattr(notified.container, fault, True)
    answer, open_sends = notified()
    assert (answer.status_code, answer.json()) == (200, expected.json())
    assert answer.headers["X-Audit-Status"] == expected.headers["X-Audit-Status"]
    # A hanging store is still being asked after the answer has arrived.
    assert open_sends == (1 if fault == "hanging" else 0)
    stored = [item["revision"] for item in notified.container.documents.values()]
    assert stored == ([] if fault else [13]) and notified.log.events == ([FAILED] if fault else [])


@pytest.mark.parametrize("reason,status", [("stale", 409), ("invalid", 422), ("unknown", 503)])
def test_a_refused_or_unknown_publish_sends_nothing(notified, configuration_graph, reason, status):
    doubles = notified.doubles

    class Unknown(doubles.RepositoryDouble):
        async def publish(self, *_args, **_fields):
            raise RuntimeError("synthetic-private-storage-details")

    if reason == "invalid":
        notified.validator.errors = [
            {"path": "agents", "rule_id": "schema", "code": "schema", "policy_version": 1}
        ]
    unknown = Unknown(doubles.revision(configuration_graph, 12, "bootstrap-fixture"))
    answer, _ = notified(
        etag='"stale"' if reason == "stale" else doubles.ETAG,
        repository=unknown if reason == "unknown" else None,
    )
    assert answer.status_code == status and notified.container.calls == []


@pytest.mark.teardown_pending
def test_two_reviewers_update_and_publish_once_even_with_pending_audit(draft_api):
    client, access, sink = draft_api
    auth, peer = headers(access), headers(access, 1)
    path = "/draft/v1"
    for session, timeout in ((auth, 45), (peer, 55)):
        base = client.get(path, headers=session).json()
        save = command(base, conversationSettings={"idleTimeoutSeconds": timeout})
        assert client.put(path, headers=session, json=save).status_code == 200
    first = client.get(path + "/review", headers=auth).json()
    old = client.get(path + "/review", headers=peer).json()
    assert first["overlaps"] and publish(client, auth, first).json()["publishedRevision"] == 2
    assert publish(client, peer, old).status_code == 409
    stale = client.get(path + "/review", headers=peer).json()
    assert stale["updateRequired"] and publish(client, peer, stale).status_code == 409
    choices = dict.fromkeys(stale["conflicts"], "mine")
    update = command(stale, action="update", choices=choices)
    result = client.put(path, headers=peer, json=update)
    assert result.status_code == 200
    assert publish(client, peer, result.json()).status_code == 409
    fresh = client.get(path + "/review", headers=peer).json()

    sink.offline = True
    published = publish(client, peer, fresh)
    assert published.headers["X-Audit-Status"] == "pending"
    assert published.json()["publishedRevision"] == 3
    assert publish(client, peer, fresh).status_code == 409
    active = client.get(path, headers=auth).json()
    assert active["graph"]["conversationSettings"] == {"idleTimeoutSeconds": 55}
    assert not client.get(path, headers=peer).json()["changes"]


def test_review_warns_for_unreachable_but_blocks_missing_description(draft_api):
    client, access, _ = draft_api
    auth = headers(access)
    path = "/draft/v1"
    for description in ("", "Valid"):
        view = client.get(path, headers=auth).json()
        graph = view["graph"]
        graph["communities"][0].update(routable=False, routingDescription=description)
        assert client.put(path, headers=auth, json=command(view, graph=graph)).status_code == 200
        review = client.get(path + "/review", headers=auth).json()
        assert review["unreachable"] == ["community-alpha"]
        assert bool(review["blockers"]) == (not description)
        assert publish(client, auth, review).status_code == (200 if description else 422)


def test_v2_publication_keeps_atomic_authority_and_full_hash(publication_store, graph_v2):
    from management_app.adapters.configuration_repository import graph_document
    from management_app.services.configuration_validation import encoded

    repository, container = publication_store

    async def scenario():
        before, etag = await repository.initialize(graph_v2, actor_id="manager-fixture")
        assert before["schemaVersion"] == "2.1.0"
        assert before["layout"] == {"communities": [], "agentsByCommunity": {}}
        authority = await repository.read_authority()
        changed = copy.deepcopy(graph_v2)
        changed["agents"][3]["prompt"] += " changed"
        saved = await repository.publish(changed, if_match=etag, actor_id="manager-fixture")
        assert saved is not None and saved[1] != etag
        assert saved[0]["graphHash"] != before["graphHash"]
        assert (
            saved[0]["graphHash"] == hashlib.sha256(encoded(graph_document(saved[0]))).hexdigest()
        )
        current_authority = await repository.read_authority()
        for field in (
            "policyVersion",
            "disabledToolIds",
            "disabledConnectionIds",
            "revokedAssignments",
        ):
            assert current_authority[field] == authority[field]
        assert await repository.read_revision(before["id"]) == before
        assert await repository.read_active() == saved
        assert await repository.publish(changed, if_match=etag, actor_id="other-manager") is None
        assert await repository.read_active() == saved

    asyncio.run(scenario())


def test_a_release_note_changes_neither_hash_nor_what_the_runtime_reads(
    publication_store, graph_v2
):
    from management_app.adapters.configuration_repository import graph_document
    from management_app.services.configuration_publication import runtime_projection

    repository, _container = publication_store

    async def scenario():
        _first, etag = await repository.initialize(graph_v2, actor_id="manager-fixture")
        plain, etag = await repository.publish(graph_v2, if_match=etag, actor_id="manager-fixture")
        note = "Synthetic note\nSecond line"
        noted, _etag = await repository.publish(
            graph_v2, if_match=etag, actor_id="manager-fixture", note=note
        )
        assert noted["publication"]["releaseNote"] == note
        assert "releaseNote" not in plain["publication"]
        assert (await repository.read_active())[0] == noted
        assert await repository.read_revision(noted["id"]) == noted
        assert noted["graphHash"] == plain["graphHash"]
        assert noted["schemaVersion"] == plain["schemaVersion"]
        assert graph_document(noted) == graph_document(plain)
        projected = runtime_projection(noted)
        assert projected["policyHash"] == runtime_projection(plain)["policyHash"]
        assert "Synthetic note" not in str(projected) and "releaseNote" not in str(projected)

    asyncio.run(scenario())


def test_only_a_version_with_a_fast_agent_has_the_field_and_the_new_schema_version(
    publication_store, graph_v2
):
    from management_app.services.configuration_publication import runtime_projection
    from management_app.services.configuration_validation import encoded

    repository, _container = publication_store

    async def scenario():
        before, etag = await repository.initialize(graph_v2, actor_id="manager-fixture")
        fast = copy.deepcopy(graph_v2)
        fast["agents"][1]["model"] = "fast"
        chosen, etag = await repository.publish(fast, if_match=etag, actor_id="manager-fixture")
        assert chosen["schemaVersion"] == "2.4.0" and chosen["agents"][1]["model"] == "fast"
        assert sum("model" in agent for agent in chosen["agents"]) == 1
        assert chosen["graphHash"] != before["graphHash"]
        assert (await repository.read_active())[0] == chosen
        # Without the choice, the version is the same as before there was one.
        again, _etag = await repository.publish(graph_v2, if_match=etag, actor_id="manager-fixture")
        assert again["schemaVersion"] == "2.1.0"
        assert encoded(again["agents"]) == encoded(before["agents"])
        assert again["graphHash"] == before["graphHash"]
        assert runtime_projection(again)["policyHash"] == runtime_projection(before)["policyHash"]

    asyncio.run(scenario())


def test_restoring_a_version_keeps_its_text_models(publication_store, graph_v2):
    from management_app.adapters.configuration_repository import graph_document

    repository, _container = publication_store

    async def scenario():
        _first, etag = await repository.initialize(graph_v2, actor_id="manager-fixture")
        fast = copy.deepcopy(graph_v2)
        fast["agents"][1]["model"] = "fast"
        chosen, etag = await repository.publish(fast, if_match=etag, actor_id="manager-fixture")
        _later, etag = await repository.publish(graph_v2, if_match=etag, actor_id="manager-fixture")
        earlier = graph_document(await repository.read_revision(chosen["id"]))
        restored, _etag = await repository.publish(
            earlier, if_match=etag, actor_id="manager-fixture"
        )
        assert restored["agents"] == chosen["agents"]
        assert restored["schemaVersion"] == chosen["schemaVersion"] == "2.4.0"

    asyncio.run(scenario())


def test_agent_stamps_follow_changes_across_three_publications(publication_store, graph_v2):
    from management_app.adapters.configuration_repository import graph_document
    from management_app.services.configuration_validation import encoded

    repository, _container = publication_store

    async def scenario():
        first, etag = await repository.initialize(graph_v2, actor_id="bootstrap-fixture")
        stamps = first["publication"]["agentStamps"]
        assert {stamp["revisionNumber"] for stamp in stamps.values()} == {1}
        changed = copy.deepcopy(graph_v2)
        changed["agents"][3]["prompt"] += " second"
        second, etag = await repository.publish(
            changed, if_match=etag, actor_id="actor-two", actor_name="Second Editor"
        )
        stamps = second["publication"]["agentStamps"]
        assert stamps["agent-alpha"] == {
            "revisionNumber": 2,
            "changedAt": second["publication"]["publishedAt"],
            "changedBy": "actor-two",
            "changedByName": "Second Editor",
        }
        assert stamps["agent-beta"] == first["publication"]["agentStamps"]["agent-beta"]
        assert second["publication"]["publishedByName"] == "Second Editor"
        third_graph = copy.deepcopy(changed)
        third_graph["agents"].append(
            {**third_graph["agents"][4], "agentId": "agent-beta-new", "name": "Beta new"}
        )
        third, _etag = await repository.publish(
            third_graph, if_match=etag, actor_id="actor-three", actor_name="Third Editor"
        )
        stamps = third["publication"]["agentStamps"]
        assert stamps["agent-beta-new"]["revisionNumber"] == 3
        assert stamps["agent-alpha"]["revisionNumber"] == 2
        assert stamps["agent-beta"]["revisionNumber"] == 1
        # Stamps sit outside the graph hash.
        assert third["graphHash"] == hashlib.sha256(encoded(graph_document(third))).hexdigest()

    asyncio.run(scenario())


def test_v2_manager_conditions_and_legacy_route_rejection(editor_test_app, graph_v2):
    from management_app.health import lifecycle

    editor_test_app.fixture["graph"] = graph_v2

    async def scenario():
        async with (
            lifecycle(editor_test_app.api, editor_test_app.settings),
            editor_test_app.seed_editor(),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=editor_test_app.api),
                base_url=editor_test_app.origin,
            ) as client:
                assert (await client.get("/v2/configuration")).status_code == 401
                await client.get("/_test/login/manager-one")
                current = await client.get("/v2/configuration")
                assert current.status_code == 200 and current.json()["schemaVersion"] == "2.1.0"
                assert (
                    current.headers["etag"] == (await editor_test_app.repository.read_active())[1]
                )
                assert (await client.get("/v1/configuration")).status_code == 404
                csrf = (await client.get("/auth/session")).json()["csrf"]
                headers = {"Origin": editor_test_app.origin, "X-CSRF-Token": csrf}
                assert (
                    await client.put("/v2/configuration", json=graph_v2, headers=headers)
                ).status_code == 428
                headers["If-Match"] = "*"
                assert (
                    await client.put("/v2/configuration", json=graph_v2, headers=headers)
                ).status_code == 422
                headers["If-Match"] = '"stale"'
                assert (
                    await client.put("/v2/configuration", json=graph_v2, headers=headers)
                ).status_code == 409
                headers["If-Match"] = current.headers["etag"]
                changed = copy.deepcopy(graph_v2)
                changed["agents"][3]["prompt"] += " changed"
                saved = await client.put("/v2/configuration", json=changed, headers=headers)
                assert saved.status_code == 200 and saved.headers["etag"] != current.headers["etag"]
                assert saved.json()["revisionNumber"] == current.json()["revisionNumber"] + 1
                assert saved.headers["X-Audit-Status"] == "recorded"
                assert (await client.get("/v2/configuration")).json() == saved.json()

    asyncio.run(scenario())


@pytest.fixture(params=["local", "cosmos-double"])
def publication_store(request, validator):
    from management_app.adapters import configuration_repository
    from management_app.services.configuration_publication import publication
    from tests.integration.test_configuration_persistence import ContainerDouble

    assert configuration_repository.publication is publication
    if request.param == "local":
        return configuration_repository.LocalConfigurationRepository(validator=validator), None
    container = ContainerDouble()
    return configuration_repository.CosmosConfigurationRepository(
        container=container, validator=validator
    ), container


@pytest.fixture
def cosmos_publication_store(validator):
    from management_app.adapters.configuration_repository import CosmosConfigurationRepository
    from tests.integration.test_configuration_persistence import ContainerDouble

    container = ContainerDouble()
    return CosmosConfigurationRepository(container=container, validator=validator), container


def test_twenty_publications_retain_old_revisions_and_reject_stale_manager_edits(
    publication_store, configuration_graph
):
    repository, container = publication_store

    async def scenario():
        original, original_etag = await repository.initialize(
            configuration_graph, actor_id="manager-fixture"
        )
        etag = original_etag
        for number in range(2, 22):
            graph = copy.deepcopy(configuration_graph)
            graph["agents"][3]["prompt"] += f" revision {number}"
            saved = await repository.publish(graph, if_match=etag, actor_id="manager-fixture")
            assert saved is not None and saved[0]["revisionNumber"] == number
            assert await repository.read_revision(original["id"]) == original
            assert (
                await repository.publish(graph, if_match=original_etag, actor_id="other-manager")
                is None
            )
            etag = saved[1]
        assert (await repository.read_active())[0]["revisionNumber"] == 21

    asyncio.run(scenario())


@pytest.fixture
def capability_graph(capability_graph, validator):
    """The fixture tool with a second reviewed action, both permitted."""
    from management_app.models.capabilities import ApprovedCapabilities

    [lookup] = capability_graph["mcpConnections"][0]["reviewedCapabilityCatalog"]
    capability_graph["mcpConnections"][0]["reviewedCapabilityCatalog"] = [
        lookup,
        {**copy.deepcopy(lookup), "actionName": "search"},
    ]
    capability_graph["agents"][3]["capabilityAssignments"][0]["permittedActionNames"] = [
        "lookup",
        "search",
    ]
    validator.reviewed = ApprovedCapabilities.from_reviewed(capability_graph)
    return capability_graph


@pytest.fixture
def tool_calls(publication_store, capability_graph, validator):
    """Calls of the reviewed tool through the gateway, on the store of the test."""
    from management_app.models.permissions import CapabilityAttempt
    from management_app.observability import Telemetry
    from management_app.services.capability_gateway import CapabilityGateway, GatewayError
    from management_app.services.capability_policy import CapabilityPolicy

    class Calls:
        effects = 0

        async def execute(self, selected, *, request_id, deadline):
            self.effects += 1
            return {"name": "Synthetic public result"}

        async def status(self, revision, **changes):
            """The answer to one call by a conversation that started with this revision."""
            attempt = CapabilityAttempt(
                **{
                    "requestId": "request-fixture",
                    "sessionId": "session-fixture",
                    "agentId": "agent-alpha",
                    "agentEpoch": 1,
                    "pinnedRevisionId": revision["id"],
                    "toolId": "tool-public",
                    "actionId": "lookup",
                    "inputs": {},
                    "deadlineAt": datetime.now(UTC) + timedelta(seconds=10),
                    **changes,
                }
            )
            effects = self.effects
            try:
                answer = await gateway.execute(attempt, actor_id="runtime-fixture")
            except GatewayError as error:
                assert self.effects == effects
                return error.status
            assert answer["result"] == {"name": "Synthetic public result"}
            assert self.effects == effects + 1
            return 200

    calls, telemetry = Calls(), Telemetry("management", "local")
    gateway = CapabilityGateway(
        repository=publication_store[0],
        policy=CapabilityPolicy(
            reviewed=validator.reviewed,
            destinations={"fixture-public-endpoint": "https://public.example.invalid/rpc"},
            detector=validator.detector,
        ),
        transport=calls,
        telemetry=telemetry,
    )
    yield calls
    telemetry.close()


def blocks(authority):
    lists = "disabledToolIds", "disabledConnectionIds", "revokedAssignments"
    return authority["policyVersion"], *(authority[name] for name in lists)


def edited(graph, change):
    graph = copy.deepcopy(graph)
    change(graph)
    return graph


def remove_tool(graph):
    graph["tools"] = []
    graph["agents"][3]["capabilityAssignments"] = []


def assign(**values):
    return lambda graph: graph["agents"][3]["capabilityAssignments"][0].update(values)


# What an editor publishes, and the answer to a call of "lookup" while it is published.
CHANGES = {
    "tool off": (lambda graph: graph["tools"][0].update(enabled=False), 403),
    "tool removed": (remove_tool, 403),
    "connection off": (lambda graph: graph["mcpConnections"][0].update(enabled=False), 403),
    "assignment removed": (
        lambda graph: graph["agents"][3].update(capabilityAssignments=[]),
        403,
    ),
    "action removed": (assign(permittedActionNames=["search"]), 403),
    "constraints changed": (assign(allowedInputConstraints={"minProperties": 1}), 422),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_publication_refuses_a_tool_at_once_and_the_next_one_allows_it_again(
    publication_store, capability_graph, tool_calls, change
):
    repository, _container = publication_store
    edit, refused = CHANGES[change]

    async def scenario():
        first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        assert blocks(await repository.read_authority()) == (1, [], [], [])
        without, etag = await repository.publish(
            edited(capability_graph, edit), if_match=etag, actor_id="manager-fixture"
        )
        assert [await tool_calls.status(item) for item in (first, without)] == [refused] * 2
        if change == "action removed":
            assert await tool_calls.status(first, actionId="search") == 200
        assert blocks(await repository.read_authority()) == (1, [], [], [])
        again, _etag = await repository.publish(
            capability_graph, if_match=etag, actor_id="manager-fixture"
        )
        # Both revisions must allow a call, so one that started without the tool never gets it.
        answers = [await tool_calls.status(item) for item in (first, without, again)]
        assert answers == [200, refused, 200]
        assert blocks(await repository.read_authority()) == (1, [], [], [])

    asyncio.run(scenario())


def test_changed_constraints_permit_at_once_what_fits_them(
    publication_store, capability_graph, tool_calls
):
    repository, _container = publication_store
    change = assign(allowedInputConstraints={"type": "object", "maxProperties": 1})

    async def scenario():
        first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        changed, _etag = await repository.publish(
            edited(capability_graph, change), if_match=etag, actor_id="manager-fixture"
        )
        assert [await tool_calls.status(item) for item in (first, changed)] == [200, 200]

    asyncio.run(scenario())


LOOKUP = {"agentId": "agent-alpha", "toolId": "tool-public", "actionName": "lookup"}
NO_BLOCKS = {"disabledToolIds": [], "disabledConnectionIds": [], "revokedAssignments": []}
BLOCKS = {
    "tool": NO_BLOCKS | {"disabledToolIds": ["tool-public"]},
    "connection": NO_BLOCKS | {"disabledConnectionIds": ["connection-one"]},
    "action": NO_BLOCKS | {"revokedAssignments": [LOOKUP]},
}


@pytest.mark.parametrize("blocked", BLOCKS)
def test_publishing_never_changes_a_security_block(
    publication_store, capability_graph, tool_calls, blocked
):
    repository, _container = publication_store
    stored = (2, *BLOCKS[blocked].values())

    async def scenario():
        first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        before = await repository.read_authority()
        await repository.revoke_capabilities(
            BLOCKS[blocked], if_match=before["_etag"], actor_id="manager-fixture"
        )
        for edit in (CHANGES["tool off"][0], CHANGES["tool removed"][0], lambda graph: None):
            revision, etag = await repository.publish(
                edited(capability_graph, edit), if_match=etag, actor_id="editor-fixture"
            )
            assert blocks(await repository.read_authority()) == stored
            assert [await tool_calls.status(item) for item in (first, revision)] == [403, 403]
        others = [await tool_calls.status(item, actionId="search") for item in (first, revision)]
        assert others == [200 if blocked == "action" else 403] * 2

    asyncio.run(scenario())


@pytest.mark.parametrize("blocked", BLOCKS)
def test_after_a_lift_the_published_revision_decides(
    publication_store, capability_graph, tool_calls, blocked
):
    repository, _container = publication_store

    async def change(store):
        authority = await repository.read_authority()
        await store(BLOCKS[blocked], if_match=authority["_etag"], actor_id="manager-fixture")

    async def scenario():
        first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        await change(repository.revoke_capabilities)
        assert await tool_calls.status(first) == 403
        await change(repository.lift_blocks)
        assert await tool_calls.status(first) == 200
        await change(repository.revoke_capabilities)
        off, _etag = await repository.publish(
            edited(capability_graph, CHANGES["tool off"][0]),
            if_match=etag,
            actor_id="editor-fixture",
        )
        await change(repository.lift_blocks)
        assert blocks(await repository.read_authority()) == (5, [], [], [])
        assert [await tool_calls.status(item) for item in (first, off)] == [403, 403]

    asyncio.run(scenario())


def test_a_block_set_during_a_publication_is_not_lost(
    cosmos_publication_store, capability_graph, monkeypatch
):
    repository, container = cosmos_publication_store
    write, batches = container.execute_item_batch, []

    async def block_first(**fields):
        batches.append(fields)
        if len(batches) == 1:
            authority = await repository.read_authority()
            await repository.revoke_capabilities(
                BLOCKS["tool"], if_match=authority["_etag"], actor_id="manager-fixture"
            )
        return await write(**fields)

    async def scenario():
        _first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        monkeypatch.setattr(container, "execute_item_batch", block_first)
        assert await repository.publish(capability_graph, if_match=etag, actor_id="editor-fixture")
        assert len(batches) == 3
        assert blocks(await repository.read_authority()) == (2, ["tool-public"], [], [])

    asyncio.run(scenario())


def test_a_tool_outside_the_reviewed_catalog_is_neither_published_nor_called(
    publication_store, capability_graph, tool_calls
):
    from management_app.adapters.configuration_repository import ConfigurationRejected

    repository, _container = publication_store
    foreign = copy.deepcopy(capability_graph)
    foreign["tools"][0]["toolId"] = "tool-foreign"
    foreign["agents"][3]["capabilityAssignments"][0]["toolId"] = "tool-foreign"

    async def scenario():
        first, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        with pytest.raises(ConfigurationRejected):
            await repository.publish(foreign, if_match=etag, actor_id="manager-fixture")
        assert await tool_calls.status(first, toolId="tool-foreign") == 403
        for store in (repository.revoke_capabilities, repository.lift_blocks):
            authority = await repository.read_authority()
            await store(
                NO_BLOCKS | {"disabledToolIds": ["tool-foreign"]},
                if_match=authority["_etag"],
                actor_id="manager-fixture",
            )
        assert await tool_calls.status(first, toolId="tool-foreign") == 403

    asyncio.run(scenario())


def test_save_revocation_is_effective_for_the_next_pinned_gateway_attempt(
    publication_store, capability_graph, tool_calls
):
    repository, _container = publication_store

    async def scenario():
        original, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        assert await tool_calls.status(original) == 200
        graph = copy.deepcopy(capability_graph)
        graph["agents"][3]["capabilityAssignments"] = []
        saved = await repository.publish(graph, if_match=etag, actor_id="manager-fixture")
        assert saved is not None and saved[0]["id"] != original["id"]
        assert await tool_calls.status(original, requestId="request-next") == 403
        assert tool_calls.effects == 1
        assert await repository.read_revision(original["id"]) == original

    asyncio.run(scenario())


def test_a_publication_between_check_and_admission_makes_the_gateway_check_again(
    publication_store, capability_graph, tool_calls, monkeypatch
):
    repository, _container = publication_store
    admit, admissions = repository.admit_capability, []

    async def scenario():
        original, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        before = await repository.read_authority()
        graph = copy.deepcopy(capability_graph)
        graph["tools"][0]["enabled"] = False

        async def publish_first(request, *, if_match, actor_id):
            admissions.append(if_match)
            assert await repository.publish(graph, if_match=etag, actor_id="manager-fixture")
            return await admit(request, if_match=if_match, actor_id=actor_id)

        monkeypatch.setattr(repository, "admit_capability", publish_first)
        assert await tool_calls.status(original) == 403
        assert admissions == [before["_etag"]] and tool_calls.effects == 0
        after = await repository.read_authority()
        assert after["_etag"] != before["_etag"] and after["admissionSequence"] == 0
        assert blocks(after) == (1, [], [], [])

    asyncio.run(scenario())


def test_authority_only_admission_race_retries_without_losing_sequence_or_pointer(
    cosmos_publication_store, capability_graph
):
    repository, container = cosmos_publication_store

    async def scenario():
        original, etag = await repository.initialize(capability_graph, actor_id="manager-fixture")
        container.authority_conflict = True
        graph = copy.deepcopy(capability_graph)
        graph["agents"][3]["capabilityAssignments"] = []
        saved = await repository.publish(graph, if_match=etag, actor_id="manager-fixture")
        assert saved is not None and saved[0]["revisionNumber"] == 2
        authority = await repository.read_authority()
        assert authority["admissionSequence"] == 1
        assert blocks(authority) == (1, [], [], [])
        assert await repository.read_revision(original["id"]) == original

    asyncio.run(scenario())


def test_failed_authority_batch_never_partially_publishes_revision_or_pointer(
    cosmos_publication_store, configuration_graph
):
    repository, container = cosmos_publication_store

    async def scenario():
        before = await repository.initialize(configuration_graph, actor_id="manager-fixture")
        documents = copy.deepcopy(container.items)
        container.fail_operation = 2
        graph = copy.deepcopy(configuration_graph)
        graph["agents"][3]["prompt"] += " rejected save"
        with pytest.raises(RuntimeError, match="configuration_store_unavailable"):
            await repository.publish(graph, if_match=before[1], actor_id="manager-fixture")
        assert container.items == documents and await repository.read_active() == before

    asyncio.run(scenario())
