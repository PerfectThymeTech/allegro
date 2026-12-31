"""Scan actual record writes, management reads and diagnostic boundaries."""

import json

import pytest

from tests.contract.test_text_endpoint import REPLY, WORKLOAD
from tests.doubles import LOOKUP, answer_lookup
from tests.integration.test_text_records import (
    admission_case as admission_case,
)
from tests.integration.test_text_records import (
    authority_store as authority_store,
)
from tests.integration.test_text_records import (
    endpoint as endpoint,
)
from tests.integration.test_text_records import (
    identifier,
)
from tests.integration.test_text_records import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.integration.test_text_records import (
    signed_test_permit as signed_test_permit,
)
from tests.integration.test_text_records import (
    text_execution_case as text_execution_case,
)
from tests.record_doubles import RecordStore, assert_content_free

BASE = "/v1/conversation-records"


@pytest.mark.parametrize("endpoint", [RecordStore()], indirect=True)
def test_no_caller_content_or_credentials_escape_the_record_boundary(endpoint, caplog, monkeypatch):
    answer_lookup(monkeypatch, {"status": "sentinel-private-result"})
    endpoint.controls["wire_actions"] = [
        ("handover_1", {}),
        (LOOKUP, {"inputs": {}}),
    ]
    key = identifier(
        endpoint.post(1, actor="sentinel-private-actor", text="sentinel-private +15550100999")
    )
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    assert len(endpoint.records._versions[key]) == 2
    assert "sentinel-private" in json.dumps(endpoint.history.records[key])
    query = {"from": "2026-10-30T00:00:00Z", "to": "2026-10-31T00:00:00Z"}
    headers = WORKLOAD | {"X-Correlation-ID": "read-test", "X-Forwarded-For": "203.0.113.44"}
    bodies = []
    for suffix, params, status in (
        ("/" + key, {}, 200),
        ("", query, 200),
        ("/aggregates", query | {"bucket": "hour"}, 200),
        ("/live", {}, 200),
        ("", {"sentinel-private": "private"}, 400),
        ("/unknown", {}, 404),
    ):
        response = endpoint.client.get(BASE + suffix, params=params, headers=headers)
        assert response.status_code == status
        bodies.append(response.json())
    assert bodies[1]["items"] == [bodies[0]] and bodies[2]["totals"]["total"] == 1
    assert [row["id"] for row in bodies[3]] == [key]
    telemetry = endpoint.application.state.telemetry
    reads = [e for e in telemetry.events if e["event"] == "conversation_record.read"]
    assert len(reads) == 6 and {e["correlation_id"] for e in reads} == {"read-test"}
    assert all(e["trace_id"] and e["span_id"] for e in reads)
    assert [e["outcome"] for e in reads] == ["success"] * 4 + ["failure"] * 2
    for item in (
        bodies,
        endpoint.records._container.records,
        telemetry.events,
        [span.to_json() for span in telemetry.spans],
        caplog.text,
    ):
        assert_content_free(item)
        assert REPLY not in json.dumps(item)
