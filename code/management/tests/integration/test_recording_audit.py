"""One content-free call-audit item per attempt, even across ambiguous store writes."""

import asyncio
import json
from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from azure.core import MatchConditions
from azure.cosmos.exceptions import CosmosHttpResponseError
from fastapi import Request, Response

from management_app.observability import Telemetry
from tests.contract.test_recordings import LAB, MEMBER, NOW, OWNER, RUN, browser, invoke, missing
from tests.contract.test_recordings import access as access
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key


class Container:
    def __init__(self):
        self.documents = {}
        self.offline = self.lose_reply = self.reject_replace = False
        self.writes = 0
        self.queries = 0

    async def query_items(self, *, query, parameters, max_item_count):
        self.queries += 1
        assert max_item_count == 1 and query.startswith("SELECT TOP 1 VALUE 1 ")
        assert "c.action = 'delete_run'" in query and "c.outcome = 'pending'" in query
        assert "IS_DEFINED(c.checkpoint)" in query and "c.lastProgressMs <= @cutoff" in query
        if self.offline:
            raise TimeoutError("private-store-detail")
        (cutoff,) = parameters
        assert cutoff["name"] == "@cutoff"
        for item in self.documents.values():
            if item["outcome"] == "pending" and "checkpoint" in item:
                start = datetime.fromisoformat(item["timestamp"])
                if item.get("lastProgressMs", int(start.timestamp() * 1000)) <= cutoff["value"]:
                    yield 1
                    return

    async def read_item(self, *, item, partition_key, initial_headers):
        assert initial_headers == {"x-ms-consistency-level": "Session"}
        if self.offline:
            raise TimeoutError("private-store-detail")
        if (partition_key, item) not in self.documents:
            raise CosmosHttpResponseError(status_code=404)
        return self.documents[partition_key, item].copy()

    async def create_item(self, *, body, retry_write):
        assert retry_write == 0
        if (body["dayBucket"], body["id"]) in self.documents:
            raise CosmosHttpResponseError(status_code=409)
        return self.write(body)

    async def replace_item(self, *, item, body, etag, match_condition, retry_write):
        assert retry_write == 0 and match_condition == MatchConditions.IfNotModified
        assert item == body["id"]
        if self.reject_replace:
            raise TimeoutError("private-store-detail")
        if self.documents[body["dayBucket"], item]["_etag"] != etag:
            raise CosmosHttpResponseError(status_code=412)
        return self.write(body)

    def write(self, body):
        if self.offline:
            raise TimeoutError("private-store-detail")
        self.writes += 1
        saved = body | {"_etag": str(self.writes)}
        self.documents[body["dayBucket"], body["id"]] = saved
        if self.lose_reply:
            raise TimeoutError("lost-acknowledgement")
        return saved.copy()


@pytest.fixture
def audit():
    from management_app.adapters.recording_audit import RecordingAudit

    container, clock = Container(), Mock(return_value=NOW)
    return RecordingAudit(container, "int", clock), container, clock


def test_lost_create_and_completion_acknowledgements_reconcile_without_replay(audit):
    repository, container, _ = audit
    container.lose_reply = True

    async def attempt():
        reserved = await repository.reserve("play", LAB, OWNER)
        assert reserved.record.outcome == "pending"
        await repository.complete(reserved, "success", "play")
        await repository.complete(reserved, "success", "play")

    asyncio.run(attempt())
    (item,) = container.documents.values()
    assert container.writes == 2
    assert item["dayBucket"] == NOW.date().isoformat() and item["timestamp"].endswith("Z")
    assert item["actor"] == OWNER and item["recordingId"] == LAB and item["ttl"] == 86400
    assert item["outcome"] == "success" and item["reason"] == item["action"] == "play"
    assert item["correlationId"] and "runId" not in item


def test_run_retries_across_midnight_keep_one_owner_count_and_absolute_ttl(audit):
    from management_app.adapters.recording_audit import AuditUnavailable, RecordingAudit

    repository, container, clock = audit

    async def scenario():
        initial = await repository.reserve("delete_run", RUN, OWNER, owner_run=True)
        clock.return_value += timedelta(days=1)
        await repository.complete(initial, "pending", "pending", deleted_count=3)
        restarted = RecordingAudit(container, "int", clock)
        current = await restarted.reserve("delete_run", RUN, OWNER, owner_run=True)
        assert current.record.id == initial.record.id and current.record.deleted_count == 3
        assert current.record.ttl == 30 * 86400
        assert await RecordingAudit(container, "dev", clock).run(RUN) is None
        with pytest.raises(AuditUnavailable):
            await repository.complete(initial, "success", "delete_run", deleted_count=1)
        await restarted.complete(current, "success", "delete_run", deleted_count=4)
        assert (await repository.run(RUN)).record.deleted_count == 4

    asyncio.run(scenario())
    (item,) = container.documents.values()
    assert item["actor"] == OWNER and item["ttl"] == 86400
    assert item["runId"] == RUN and item["deletedCount"] == 4


def test_pending_monitor_uses_durable_progress_not_retry_or_request_time(audit):
    from management_app.adapters.recording_audit import AuditUnavailable, RecordingAudit
    from management_app.models.recording import Checkpoint

    repository, container, clock = audit

    async def scenario():
        # A separate, unconfirmed refusal has no owner checkpoint.
        await repository.reserve("delete_run", RUN, OWNER)
        clock.return_value += timedelta(minutes=10)
        assert not await repository.stalled()
        first = await repository.reserve("delete_run", RUN, OWNER, owner_run=True)
        current = await repository.complete(first, "failure", "storage_unavailable")
        clock.return_value += timedelta(seconds=299)
        assert not await repository.stalled()
        clock.return_value += timedelta(seconds=1)
        assert await repository.stalled()
        clock.return_value += timedelta(hours=2)
        restarted = RecordingAudit(container, "int", clock)
        assert await restarted.stalled()
        retry = await restarted.reserve("delete_run", RUN, OWNER, owner_run=True)
        assert retry == current
        current = await restarted.complete(retry, "pending", "pending")
        assert await restarted.stalled()
        progress = Checkpoint(phase="verify", cursor="private-continuation")
        current = await restarted.complete(current, "pending", "pending", checkpoint=progress)
        assert not await restarted.stalled()
        clock.return_value += timedelta(seconds=299)
        current = await restarted.complete(current, "pending", "pending", checkpoint=progress)
        assert not await restarted.stalled()
        clock.return_value += timedelta(seconds=1)
        assert await restarted.stalled()
        assert current.record.timestamp == first.record.timestamp
        assert current.record.ttl < first.record.ttl
        container.reject_replace = True
        with pytest.raises(AuditUnavailable):
            await restarted.complete(current, "pending", "pending", deleted_count=1)
        assert await restarted.stalled()
        container.reject_replace = False
        current = await restarted.complete(current, "pending", "pending", deleted_count=1)
        assert not await restarted.stalled()
        clock.return_value += timedelta(hours=2)
        assert await restarted.stalled()
        await restarted.complete(current, "success", "delete_run")
        assert not await restarted.stalled()

    asyncio.run(scenario())


def test_legacy_pending_owner_survives_another_runs_completion(audit):
    repository, container, clock = audit

    async def scenario():
        first = await repository.reserve("delete_run", RUN, OWNER, owner_run=True)
        (legacy,) = container.documents.values()
        del legacy["lastProgressMs"]
        other = await repository.reserve("delete_run", "b" * 32, OWNER, owner_run=True)
        clock.return_value += timedelta(hours=2)
        await repository.complete(other, "success", "delete_run")
        assert await repository.stalled()
        current = await repository.run(RUN)
        assert current.record.timestamp == first.record.timestamp
        await repository.complete(current, "success", "delete_run")
        assert not await repository.stalled()

    asyncio.run(scenario())


@pytest.mark.parametrize("conflict", [False, True])
def test_checkpoint_cannot_reconcile_to_an_older_session_read(audit, conflict):
    from management_app.adapters.recording_audit import Advanced, AuditUnavailable
    from management_app.models.recording import Checkpoint

    repository, container, _ = audit

    async def scenario():
        first = await repository.reserve("delete_run", RUN, OWNER, owner_run=True)
        (stale,) = container.documents.values()
        current = await repository.complete(
            first, "pending", "pending", checkpoint=Checkpoint(phase="delete"), deleted_count=1
        )
        if conflict:
            await repository.complete(current, "pending", "pending", deleted_count=2)
        else:
            container.reject_replace = True

        async def stale_read(**kwargs):
            return stale

        container.read_item = stale_read
        with pytest.raises(AuditUnavailable) as error:
            await repository.complete(current, "pending", "pending", deleted_count=2)
        assert not isinstance(error.value, Advanced)
        (saved,) = container.documents.values()
        assert saved["deletedCount"] == (2 if conflict else 1)
        assert saved["checkpoint"] == {"phase": "delete"}

    asyncio.run(scenario())


def test_every_attempt_including_each_seek_and_denial_is_audited(access, audit):
    repository, container, _ = audit
    access.gate.service.audit = repository
    headers = browser(access.identity)
    for start in (0, 44):
        assert (
            invoke(access, "play", LAB, headers | {"Range": f"bytes={start}-"}).status_code == 204
        )
    access.operation.return_value = Response(status_code=400)
    assert invoke(access, "peaks", LAB, headers).status_code == 400
    missing(invoke(access, "delete", LAB, browser(access.identity, "foreign")))
    missing(invoke(access, "play", "private-invalid-content", {}))
    items = list(container.documents.values())
    assert len(items) == 5
    assert [item["reason"] for item in items] == [
        "play",
        "play",
        "invalid_request",
        "not_found",
        "not_found",
    ]
    assert items[-1]["actor"] == "anonymous" and "recordingId" not in items[-1]
    evidence = json.dumps(items) + str(access.telemetry.event.call_args_list)
    assert all(
        value not in evidence for value in ("private-invalid-content", "foreign", headers["Cookie"])
    )


def test_run_owner_retries_share_one_audit_but_denials_never_touch_it(access, audit):
    repository, container, _ = audit
    access.gate.service.audit = repository
    access.item.id, access.item.source, access.item.run_id = MEMBER, "quality_run", RUN
    headers = browser(access.identity)
    access.operation.return_value = Response(status_code=202)
    assert invoke(access, "delete_run", RUN, headers).status_code == 202
    (pending,) = container.documents.values()
    access.store.first.return_value = None
    for _ in range(2):
        missing(invoke(access, "delete_run", RUN, browser(access.identity, "other")))
    assert container.documents[pending["dayBucket"], pending["id"]] == pending
    access.operation.return_value = Response(status_code=204)
    for _ in range(2):
        assert invoke(access, "delete_run", RUN, headers).status_code == 204
    assert access.operation.await_count == 2
    assert [v["outcome"] for v in container.documents.values()] == ["success", "failure", "failure"]


def test_storage_and_operation_exceptions_are_sanitized_and_audited(access, audit, caplog):
    repository, container, _ = audit
    access.gate.service.audit = repository
    metrics = access.gate.service.metrics = Mock()
    telemetry = access.gate.telemetry = Telemetry("management", "local")
    try:
        headers = browser(access.identity)
        access.store.open.side_effect = RuntimeError("private-storage-message")
        first = invoke(access, "play", LAB, headers)
        access.operation.assert_not_awaited()
        metrics.dependency_failure.assert_called_once_with("recording_store", "unavailable")
        assert {call.args[0] for call in metrics.recording_latency.call_args_list} == {
            "store",
            "audit",
        }
        access.store.open.side_effect = None
        access.operation.side_effect = RuntimeError("private-operation-message")
        second = invoke(access, "play", LAB, headers)
        assert first.status_code == second.status_code == 503
        assert first.json() == second.json() == {"code": "storage_unavailable"}
        assert len(telemetry.events) == len(container.documents) == 2
        for event, item in zip(telemetry.events, container.documents.values(), strict=True):
            assert item["outcome"] == "failure" and event["reason_code"] == "storage_unavailable"
            assert event["correlation_id"] == item["correlationId"]
        assert LAB not in caplog.text
        assert "private-" not in caplog.text + str(container.documents)
    finally:
        telemetry.close()


def test_interrupted_operation_preserves_cancellation_and_audit(access, audit):
    repository, container, _ = audit
    access.gate.service.audit = repository
    access.operation.side_effect = asyncio.CancelledError()
    headers = [(k.lower().encode(), v.encode()) for k, v in browser(access.identity).items()]
    request = Request({"type": "http", "scheme": "https", "method": "GET", "headers": headers})
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(access.gate.dispatch(request, "play", LAB, access.operation))
    (item,) = container.documents.values()
    assert item["reason"] == "interrupted" and item["outcome"] == "failure"


@pytest.mark.parametrize("action", ["play", "peaks", "delete"])
def test_unconfirmed_audit_fails_closed_and_never_replays_effects(access, audit, action):
    repository, container, _ = audit
    access.gate.service.audit = repository
    metrics = access.gate.service.metrics = Mock()
    headers = browser(access.identity)
    container.offline = True
    result = invoke(access, action, LAB, headers)
    assert result.status_code == 503 and "private-store-detail" not in result.text
    access.operation.assert_not_awaited()
    metrics.dependency_failure.assert_called_once_with("audit_store", "unavailable")
    assert access.telemetry.event.call_args.kwargs["reason"] == "audit_unavailable"
    container.offline, container.reject_replace = False, True

    async def effect(grant):
        assert (
            container.documents[grant.audit.record.day_bucket, grant.audit.record.id]["outcome"]
            == "pending"
        )
        return Response(status_code=204)

    access.operation.side_effect = effect
    assert invoke(access, action, LAB, headers).status_code == 503
    access.operation.assert_awaited_once()
    (item,) = container.documents.values()
    assert item["outcome"] == "pending"
    assert "private-store-detail" not in str(access.telemetry.event.call_args_list)
