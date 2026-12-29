"""Exercise erasure through the authenticated API with conditional Blob and Cosmos doubles."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from azure.core import MatchConditions
from azure.core.exceptions import HttpResponseError, ResourceModifiedError, ResourceNotFoundError

from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.recording_audit import RecordingAudit
from management_app.adapters.recording_store import RecordingStore
from management_app.services.recordings import Recordings
from tests.contract.test_recordings import LAB, NOW, OWNER, RUN, browser, missing, private
from tests.contract.test_recordings import access as access
from tests.contract.test_recordings import audio as audio
from tests.evaluation_double import AuditDouble, RecordsDouble
from tests.unit.test_recording_store import METADATA, VECTOR
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

BASE = "/v1/recordings/"
RUN_URL = BASE + "runs/" + RUN
PREFIX = f"v1/run/{RUN}/"


def not_found(code):
    error = ResourceNotFoundError(response=Mock(status_code=404))
    error.error_code = code
    return error


class Blobs:
    def __init__(self):
        self.entries = {}
        self.deleted = []
        self.pages = []
        self.fault = None
        self.fail_at = None

    def add(self, identifier, data=None, owner=OWNER, started=NOW):
        payload = VECTOR["COMPLETE"] if data is None else data
        fields = METADATA | {
            "id": identifier,
            "ownerKey": owner,
            "startedAt": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if identifier.startswith("r_"):
            fields.update(source="quality_run", runId=identifier[2:34])
            prefix = f"v1/run/{identifier[2:34]}/"
        else:
            prefix = "v1/test/"
        name = prefix + identifier[-32:]
        entry = SimpleNamespace(
            name=name, size=len(payload), metadata=fields, etag='"v1"', data=payload
        )
        self.entries[name] = entry
        return entry

    def list_blobs(self, *, name_starts_with, results_per_page, include=None):
        entries = self.entries

        async def items(cursor=None):
            for name in sorted(entries):
                if name.startswith(name_starts_with) and (not cursor or name > cursor):
                    yield entries[name]

        class Listing:
            def __aiter__(self):
                return items()

            def by_page(inner, continuation_token=None):
                assert include == ["metadata"]
                assert results_per_page == (1 if name_starts_with == PREFIX else 256)
                self.pages.append(continuation_token)

                class Pages:
                    continuation_token = None

                    async def __anext__(page):
                        if self.fault == "unavailable":
                            raise RuntimeError("provider detail")
                        if self.fail_at is not None and self.fail_at == continuation_token:
                            raise TimeoutError
                        found = [item async for item in items(continuation_token)]
                        if len(found) > results_per_page:
                            page.continuation_token = found[results_per_page - 1].name

                        async def rows():
                            for item in found[:results_per_page]:
                                yield item

                        return rows()

                return Pages()

        return Listing()

    def get_blob_client(self, name):
        async def properties():
            if name not in self.entries:
                raise not_found("BlobNotFound")
            return self.entries[name]

        async def download(*, offset, length, etag, match_condition):
            item = await properties()
            assert etag == item.etag and match_condition == MatchConditions.IfNotModified
            if self.fault == "disappear":
                del self.entries[name]
                raise not_found("BlobNotFound")
            if self.fault in {"ContainerNotFound", "unknown"}:
                raise not_found(self.fault)
            if self.fault == "append":
                item.data = VECTOR["COMPLETE"]
                item.size, item.etag = len(item.data), '"v2"'
                raise HttpResponseError(response=Mock(status_code=412))
            return SimpleNamespace(
                readall=AsyncMock(return_value=item.data[offset : offset + length])
            )

        async def delete(*, etag, match_condition):
            assert etag and etag != "*" and match_condition == MatchConditions.IfNotModified
            await asyncio.sleep(0)
            item = await properties()
            if self.fault == "changed":
                item.etag = '"v2"'
            if etag != item.etag:
                raise ResourceModifiedError(status_code=412)
            if self.fault == "timeout":
                raise TimeoutError
            if self.fault == "erase_unavailable":
                raise HttpResponseError(response=Mock(status_code=403))
            self.deleted.append(name)
            del self.entries[name]
            if self.fault == "lost":
                raise TimeoutError

        return SimpleNamespace(
            get_blob_properties=properties, download_blob=download, delete_blob=delete
        )


@pytest.fixture
def erasure(audio):
    blobs = Blobs()
    with patch("management_app.adapters.recording_store.ContainerClient", return_value=blobs):
        audio.gate.service.store = RecordingStore(
            "https://fixture.blob.core.windows.net", Mock(), "int"
        )
    audio.blobs = blobs
    return audio


def member(n, run=RUN):
    return f"r_{run}_{n:032x}"


def remove(case, status, url=RUN_URL, headers=None):
    result = case.client.delete(url, headers=headers or case.headers)
    private(result)
    assert result.status_code == status
    if status in {202, 204}:
        assert not result.content
    if status == 404:
        return missing(result)


def restart(case):
    prior = case.gate.service
    prior.playback.close()
    case.gate.service = Recordings(
        prior.store, RecordingAudit(case.container, "int", case.clock), "int", case.clock
    )


@pytest.mark.parametrize("state", ["complete", "incomplete", "failed"])
def test_owner_only_after_finalization(erasure, state):
    url = BASE + LAB
    absent = remove(erasure, 404, url)
    for data in (b"", VECTOR["OPEN_PREFIX"]):
        erasure.blobs.add(LAB, data)
        assert remove(erasure, 404, url) == absent
    finalized = VECTOR["COMPLETE"].replace(b"complete", state.encode())
    if state != "complete":
        import struct

        length = len(finalized) - len(VECTOR["OPEN_PREFIX"]) - 8
        finalized = finalized[:-8] + struct.pack("<I", length) + b"REC1"
    erasure.blobs.add(LAB, finalized)
    assert remove(erasure, 404, url, browser(erasure.identity, "other")) == absent
    assert not erasure.blobs.deleted
    remove(erasure, 204, url)
    assert not erasure.blobs.entries
    assert remove(erasure, 404, url) == absent
    missing(erasure.client.get(url + "/audio", headers=erasure.headers | {"Range": "bytes=0-"}))
    assert [d["reason"] for d in erasure.container.documents.values()] == [
        "not_found",
        "not_found",
        "not_found",
        "not_found",
        "delete",
        "not_found",
        "not_found",
    ]


@pytest.mark.parametrize("fault", ["append", "disappear"])
@pytest.mark.parametrize(
    "method,suffix,action",
    [
        ("DELETE", "", "delete"),
        ("GET", "/audio", "play"),
        ("GET", "/peaks?track=caller&fromMs=0&toMs=20", "peaks"),
    ],
)
def test_blob_race_during_authorization_is_audited_as_missing(
    erasure, method, suffix, action, fault
):
    url = BASE + LAB + suffix
    absent = missing(erasure.client.request(method, url, headers=erasure.headers))
    item = erasure.blobs.add(LAB, VECTOR["OPEN_PREFIX"])
    erasure.blobs.fault = fault
    metrics = erasure.gate.service.metrics = Mock()
    response = erasure.client.request(method, url, headers=erasure.headers)
    private(response)
    assert missing(response) == absent
    assert not erasure.blobs.deleted
    if fault == "append":
        assert item.etag == '"v2"'
    else:
        assert not erasure.blobs.entries
    metrics.dependency_failure.assert_not_called()
    _, refused = erasure.container.documents.values()
    assert refused["action"] == action and refused["recordingId"] == LAB
    assert refused["reason"] == "not_found" and refused["outcome"] == "failure"


@pytest.mark.parametrize("fault", ["ContainerNotFound", "unknown", "disappear"])
def test_unconfirmed_absence_or_audit_is_unavailable(erasure, fault):
    erasure.blobs.add(LAB)
    erasure.blobs.fault = fault
    erasure.container.reject_replace = fault == "disappear"
    remove(erasure, 503, BASE + LAB)
    assert not erasure.blobs.deleted
    (item,) = erasure.container.documents.values()
    assert item["reason"] == ("pending" if fault == "disappear" else "storage_unavailable")


def test_audit_outage_and_individual_version_race_never_delete_replacement(erasure):
    erasure.blobs.add(LAB)
    erasure.container.offline = True
    remove(erasure, 503, BASE + LAB)
    erasure.container.offline = False
    erasure.blobs.fault = "changed"
    remove(erasure, 409, BASE + LAB)
    assert not erasure.blobs.deleted


def test_verify_all_members_before_deleting_and_keep_other_prefixes(erasure):
    blobs = erasure.blobs
    blobs.add(member(1))
    last = blobs.add(member(2), owner="b" * 64)
    other = blobs.add(member(1, RUN[:-1] + "b"))
    remove(erasure, 404)
    assert not blobs.deleted
    blobs.add(member(2), VECTOR["OPEN_PREFIX"])
    remove(erasure, 409)
    assert not blobs.deleted
    blobs.add(member(2))
    remove(erasure, 204)
    assert set(blobs.entries) == {other.name} and last.name in blobs.deleted


def test_checkpoint_must_be_confirmed_before_deleting(erasure):
    erasure.blobs.add(member(1))
    erasure.container.reject_replace = True
    remove(erasure, 503)
    assert not erasure.blobs.deleted
    erasure.container.reject_replace = False
    erasure.container.lose_reply = True
    remove(erasure, 204)
    (item,) = erasure.container.documents.values()
    assert item["deletedCount"] == 1 and item["outcome"] == "success"


@pytest.mark.parametrize("fault", ["stale_read", "lost_ack"])
def test_pending_retry_must_confirm_etag_before_erasing(erasure, monkeypatch, fault):
    blobs = erasure.blobs
    blobs.add(member(1))
    blobs.fault = "timeout"
    remove(erasure, 202)
    (stale,) = erasure.container.documents.values()
    assert stale["checkpoint"]["pending"]["id"] == member(1)
    remove(erasure, 202)
    (current,) = erasure.container.documents.values()
    assert current["_etag"] != stale["_etag"]
    blobs.fault = None
    restart(erasure)
    with monkeypatch.context() as patcher:
        if fault == "stale_read":
            patcher.setattr(erasure.container, "read_item", AsyncMock(return_value=stale))
        else:
            patcher.setattr(erasure.container, "lose_reply", True)
        remove(erasure, 503)
    (saved,) = erasure.container.documents.values()
    assert not blobs.deleted and saved["checkpoint"] == current["checkpoint"]
    assert saved["deletedCount"] == 0 and saved["outcome"] == "pending"
    remove(erasure, 204)
    (completed,) = erasure.container.documents.values()
    assert completed["deletedCount"] == len(blobs.deleted) == 1


def test_invalid_run_request_and_missing_csrf_do_not_delete(erasure):
    erasure.blobs.add(member(1))
    remove(erasure, 404, RUN_URL + "?invalid=1", headers=erasure.headers | {"X-CSRF-Token": ""})
    remove(erasure, 400, RUN_URL + "?cursor=untrusted")
    response = erasure.client.request("DELETE", RUN_URL, headers=erasure.headers, content=b"x")
    assert response.status_code == 400 and not erasure.blobs.deleted
    denied, query, body = erasure.container.documents.values()
    assert denied["reason"] == "not_found"
    for item in (query, body):
        assert item["reason"] == "invalid_request" and "checkpoint" not in item


def test_invalid_retries_audit_separately_before_and_after_completion(erasure):
    for i in range(257):
        erasure.blobs.add(member(i))
    remove(erasure, 202)
    remove(erasure, 202)
    documents = erasure.container.documents
    (pending,) = documents.values()
    assert 0 < pending["deletedCount"] < 257

    for outcome in ("pending", "success"):
        owner = documents[pending["dayBucket"], pending["id"]]
        assert owner["outcome"] == outcome
        before = len(documents)
        remove(erasure, 400, RUN_URL + "?cursor=private-query")
        response = erasure.client.request(
            "DELETE", RUN_URL, headers=erasure.headers, content=b"private-body"
        )
        assert response.status_code == 400
        assert documents[owner["dayBucket"], owner["id"]] == owner
        assert len(erasure.blobs.deleted) == owner["deletedCount"]
        assert len(documents) == before + 2
        for item in list(documents.values())[-2:]:
            assert item["outcome"] == "failure" and item["reason"] == "invalid_request"
            assert item["actor"] == OWNER and item["runId"] == RUN
            assert item["action"] == "delete_run" and item["deletedCount"] == 0
            assert "checkpoint" not in item and "private-" not in str(item)
        remove(erasure, 204)
        assert len(documents) == before + 2
        completed = documents[owner["dayBucket"], owner["id"]]
        assert completed["deletedCount"] == len(erasure.blobs.deleted) == 257
        if outcome == "success":
            assert completed == owner


def test_unavailable_store_is_not_a_batch_timeout(erasure):
    erasure.blobs.add(member(1))
    erasure.blobs.fault = "unavailable"
    remove(erasure, 503)
    assert not erasure.blobs.deleted
    erasure.blobs.fault = None
    remove(erasure, 204)
    remove(erasure, 204)
    (item,) = erasure.container.documents.values()
    assert item["outcome"] == "success" and item["deletedCount"] == 1


def test_failed_first_attempt_signals_only_durable_owner_work(erasure):
    from management_app.observability import Telemetry

    erasure.blobs.add(member(1))
    telemetry = erasure.gate.telemetry = Telemetry("management", "local")
    try:
        erasure.blobs.fault = "unavailable"
        remove(erasure, 503)
        (owner,) = erasure.container.documents.values()
        assert owner["outcome"] == "pending" and owner["checkpoint"] == {"phase": "verify"}
        (first,) = telemetry.events
        assert first["reason_code"] == "storage_unavailable" and first["outcome"] == "failure"
        assert first["owner_pending"] == "1" and first["progress"] == "0"

        remove(erasure, 404, headers=browser(erasure.identity, "foreign"))
        remove(erasure, 400, RUN_URL + "?invalid=1")
        for refusal in telemetry.events[-2:]:
            assert "owner_pending" not in refusal and "progress" not in refusal

        erasure.blobs.fault = "erase_unavailable"
        remove(erasure, 503)
        remove(erasure, 503)
        advanced, stalled = telemetry.events[-2:]
        assert advanced["progress"] == "1" and stalled["progress"] == "0"
        assert advanced["owner_pending"] == stalled["owner_pending"] == "1"
        erasure.blobs.fault = None
        remove(erasure, 204)
        done = telemetry.events[-1]
        assert done["reason_code"] == "delete_run" and done["deleted_count"] == "1"
        assert "owner_pending" not in done and "progress" not in done
        assert {event["run_ref"] for event in telemetry.events} == {first["run_ref"]}
        assert RUN not in str(telemetry.events) and "cursor" not in str(telemetry.events)
    finally:
        telemetry.close()


def test_quiet_run_check_survives_outage_and_clears_only_after_completion(erasure):
    from management_app.observability import Telemetry
    from management_app.services.recording_expiry import Expiry

    erasure.blobs.add(member(1))
    erasure.blobs.fault = "unavailable"
    remove(erasure, 503)
    erasure.clock.return_value += timedelta(hours=2)
    restart(erasure)
    telemetry = Telemetry("management", "local")
    monitor = Expiry(erasure.gate.service, telemetry)
    try:
        asyncio.run(monitor.check_pending())
        assert telemetry.events[-1]["stalled"] == "1"
        remove(erasure, 503)
        erasure.container.offline = True
        asyncio.run(monitor.check_pending())
        failed = telemetry.events[-1]
        assert failed["reason_code"] == "audit_unavailable" and "stalled" not in failed
        erasure.container.offline = False
        asyncio.run(monitor.check_pending())
        assert telemetry.events[-1]["stalled"] == "1"
        erasure.blobs.fault = None
        remove(erasure, 204)
        asyncio.run(monitor.check_pending())
        assert telemetry.events[-1]["stalled"] == "0"
        assert erasure.container.queries == len(telemetry.events) == 4
        assert all(e["event"] == "recording.run_check" for e in telemetry.events)
        assert all(value not in str(telemetry.events) for value in (RUN, OWNER, "private-"))
    finally:
        telemetry.close()


def test_pending_monitor_runs_while_expiry_is_busy_and_stops_on_shutdown(erasure):
    from management_app.services.recording_expiry import Expiry

    async def scenario():
        monitor = Expiry(erasure.gate.service, erasure.telemetry)
        sweeping, second = asyncio.Event(), asyncio.Event()

        async def busy():
            sweeping.set()
            await asyncio.Event().wait()

        async def tick(delay):
            assert 0 < delay <= 60
            if erasure.container.queries == 2:
                second.set()
                await asyncio.Event().wait()

        monitor.sweep = busy
        with patch("management_app.services.recording_expiry.asyncio.sleep", tick):
            task = asyncio.create_task(monitor.run())
            async with asyncio.timeout(2):
                await sweeping.wait()
                await second.wait()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert erasure.container.queries == 2 and not erasure.blobs.pages

    asyncio.run(scenario())


def test_completed_run_cannot_mask_invalid_retry_audit_outage(erasure):
    erasure.blobs.add(member(1))
    remove(erasure, 204)
    (owner,) = erasure.container.documents.values()
    erasure.container.reject_replace = True
    remove(erasure, 503, RUN_URL + "?invalid=1")
    erasure.container.reject_replace = False
    remove(erasure, 204)
    saved, attempt = erasure.container.documents.values()
    assert saved == owner and attempt["outcome"] == "pending"
    assert "checkpoint" not in attempt and len(erasure.blobs.deleted) == 1


def test_resume_both_phases_after_batch_timeout_restart_and_lost_ack(erasure):
    blobs = erasure.blobs
    for i in range(257):
        blobs.add(member(i))
    blobs.fail_at = PREFIX + f"{3:032x}"
    remove(erasure, 202)
    (audit,) = erasure.container.documents.values()
    assert audit["checkpoint"] == {"phase": "verify", "cursor": blobs.fail_at}
    assert erasure.telemetry.event.call_args.kwargs["fields"]["progress"] == 1
    remove(erasure, 202)
    assert erasure.telemetry.event.call_args.kwargs["fields"]["progress"] == 0
    assert not blobs.deleted
    restart(erasure)
    remove(erasure, 404, headers=browser(erasure.identity, "foreign"))
    assert len(erasure.container.documents) == 2
    saved, blobs.fail_at = blobs.fail_at, None
    blobs.pages.clear()
    blobs.fault = "timeout"
    remove(erasure, 202)
    assert blobs.pages[0] == saved and not blobs.deleted
    operation = next(iter(erasure.container.documents.values()))
    assert operation["checkpoint"]["phase"] == "delete"
    assert operation["checkpoint"]["pending"] == {"id": member(0), "etag": '"v1"'}
    blobs.fault = "lost"
    restart(erasure)
    remove(erasure, 202)
    assert 0 < len(blobs.deleted) <= 256
    blobs.fault = None
    remove(erasure, 204)
    remove(erasure, 204)
    assert not blobs.entries and len(blobs.deleted) == 257
    completed, denied = erasure.container.documents.values()
    assert completed["id"] == audit["id"] and completed["deletedCount"] == 257
    assert completed["checkpoint"] == {"phase": "done"} and completed["outcome"] == "success"
    assert denied["reason"] == "not_found"


def test_empty_verification_tail_does_not_complete_a_nonempty_run(erasure):
    blobs = erasure.blobs
    for i in range(257):
        blobs.add(member(i))
    remove(erasure, 202)
    assert not blobs.deleted

    # The owner removes the only unverified member between batches.
    remove(erasure, 204, BASE + member(256))
    restart(erasure)
    remove(erasure, 202)
    run, individual = erasure.container.documents.values()
    assert individual["recordingId"] == member(256)
    assert run["outcome"] == "pending" and run["deletedCount"] == len(blobs.deleted) - 1
    remove(erasure, 204)
    assert not blobs.entries
    remove(erasure, 204)
    completed, _ = erasure.container.documents.values()
    assert completed["id"] == run["id"] and completed["outcome"] == "success"
    assert completed["deletedCount"] == 256


def test_batch_limit_and_conflicting_pending_version(erasure):
    for i in range(257):
        erasure.blobs.add(member(i))
    remove(erasure, 202)
    assert not erasure.blobs.deleted and len(erasure.blobs.pages) == 256
    erasure.blobs.fault = "changed"
    remove(erasure, 409)
    remove(erasure, 409)
    assert not erasure.blobs.deleted


def test_parallel_owner_retries_never_fork_or_count_twice(erasure):
    import httpx

    for i in range(5):
        erasure.blobs.add(member(i))

    async def race():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=erasure.client.app),
            base_url=erasure.headers["Origin"],
        ) as client:
            results = await asyncio.gather(
                *(client.delete(RUN_URL, headers=erasure.headers) for _ in range(3))
            )
            assert all(r.status_code in {202, 204} for r in results), results

    asyncio.run(race())
    remove(erasure, 204)
    (item,) = erasure.container.documents.values()
    assert item["deletedCount"] == len(erasure.blobs.deleted) == 5


def test_expiry_denies_reads_and_sweeps_even_with_delayed_lifecycle(erasure):
    from management_app.services.recording_expiry import Expiry

    service = erasure.gate.service
    service.metrics = Mock()
    sweep = Expiry(service, erasure.telemetry)
    erasure.blobs.add(LAB)
    erasure.clock.return_value += timedelta(days=30, microseconds=-1)
    asyncio.run(sweep.sweep())
    assert erasure.blobs.entries
    erasure.clock.return_value += timedelta(microseconds=1)
    missing(erasure.client.get(BASE + LAB + "/audio", headers=erasure.headers))
    erasure.blobs.fault = "timeout"
    asyncio.run(sweep.sweep())
    assert erasure.blobs.entries
    erasure.clock.return_value += timedelta(hours=1)
    erasure.blobs.fault = None
    asyncio.run(sweep.sweep())
    assert not erasure.blobs.entries
    _, system = erasure.container.documents.values()
    assert system["actor"] == "system" and system["reason"] == "expired"
    assert system["outcome"] == "success"
    asyncio.run(sweep.sweep())
    service.metrics.recording_sweep_lag.assert_called_with(0)


def test_sweep_resumes_after_interrupted_page_without_touching_foreign_data(erasure):
    from management_app.observability import Telemetry
    from management_app.services.recording_expiry import Expiry

    blobs = erasure.blobs
    for i in range(256):
        blobs.add(member(i))
    foreign = blobs.add(member(0), started=NOW - timedelta(days=31))
    foreign.metadata["environment"] = "dev"
    expired = blobs.add(LAB, started=NOW - timedelta(days=31))
    telemetry = Telemetry("management", "local")
    try:
        sweep = Expiry(erasure.gate.service, telemetry)
        blobs.fail_at = PREFIX + f"{255:032x}"
        asyncio.run(sweep.sweep())
        assert sweep.cursor == blobs.fail_at and not blobs.deleted
        assert telemetry.events[-1]["outcome"] == "failure"
        blobs.fail_at = None
        asyncio.run(sweep.sweep())
        assert sweep.cursor is None and blobs.deleted == [expired.name]
        assert foreign.name in blobs.entries
        assert telemetry.events[-1]["lag_seconds"] == "86400"
        assert telemetry.events[-2]["event"] == "recording.deleted"
    finally:
        telemetry.close()


def recorded_as(kind, ended):
    """The stored call or run whose recordings share the ID."""
    return {
        "recordType": f"evaluation-{kind}-v1",
        "recordings": RUN,
        "endedAt": ended.isoformat() if ended else None,
    }


@pytest.mark.parametrize("kind", ["try", "run"])
@pytest.mark.parametrize(
    ("ended", "refused"),
    [(None, True), (59, True), (60, False), ("expired", False)],
    ids=["goes_on", "59_seconds_ago", "60_seconds_ago", "record_expired"],
)
def test_nothing_is_deleted_until_every_recording_is_stored(erasure, kind, ended, refused):
    records = RecordsDouble()
    erasure.gate.service.goes_on = EvaluationRunStore(records, AuditDouble()).goes_on
    end = NOW - timedelta(seconds=ended) if isinstance(ended, int) else None
    # Another run that goes on doesn't matter.
    records.documents["runs", "run-2"] = recorded_as("run", None) | {"recordings": "b" * 32}
    if ended != "expired":
        records.documents["runs", f"{kind}-1"] = recorded_as(kind, end)
    # Between two calls, every recording so far is complete.
    erasure.blobs.add(member(1))
    if refused:
        result = erasure.client.delete(RUN_URL, headers=erasure.headers)
        assert (result.status_code, result.json()) == (409, {"code": "conflict"})
        private(result)
        assert not erasure.blobs.deleted
        assert [d["reason"] for d in erasure.container.documents.values()] == ["conflict"]
        # The next call is stored, and the run ends.
        erasure.blobs.add(member(2))
        records.documents["runs", f"{kind}-1"] = recorded_as(kind, NOW - timedelta(seconds=60))
    results = deepcopy(records.documents)
    for _ in range(3):
        if (result := erasure.client.delete(RUN_URL, headers=erasure.headers)).status_code != 202:
            break
    assert result.status_code == 204
    assert not erasure.blobs.entries and len(erasure.blobs.deleted) == 1 + refused
    assert records.documents == results


@pytest.mark.parametrize("damaged", [False, True])
def test_a_run_that_cannot_be_read_keeps_its_recordings(erasure, damaged):
    records = RecordsDouble()
    erasure.gate.service.goes_on = EvaluationRunStore(records, AuditDouble()).goes_on
    if damaged:
        records.documents["runs", "run-1"] = recorded_as("run", None) | {"endedAt": "soon"}
    else:
        records.query_items = Mock(side_effect=TimeoutError)
    erasure.blobs.add(member(1))
    result = erasure.client.delete(RUN_URL, headers=erasure.headers)
    assert result.status_code == 503
    private(result)
    assert erasure.blobs.entries and not erasure.blobs.deleted
