"""Test Lab provenance and exact origin selection through both management reads."""

from datetime import timedelta

import pytest

from caller_runtime.services import admission
from tests.contract import test_text_endpoint, test_voice_endpoint
from tests.contract.test_record_schema import BASE
from tests.contract.test_text_endpoint import WORKLOAD, open_conversation
from tests.contract.test_voice_endpoint import refusal
from tests.integration.test_text_records import identifier
from tests.integration.test_voice_records import (
    admission_case as admission_case,
)
from tests.integration.test_voice_records import (
    authority_store as authority_store,
)
from tests.integration.test_voice_records import (
    live_case as live_case,
)
from tests.integration.test_voice_records import (
    reviewed_runtime_options as reviewed_runtime_options,
)
from tests.integration.test_voice_records import (
    signed_test_permit as signed_test_permit,
)
from tests.integration.test_voice_records import (
    text_execution_case as text_execution_case,
)
from tests.integration.test_voice_session_end import start
from tests.record_doubles import RecordStore

text_endpoint = test_text_endpoint.endpoint
voice_endpoint = test_voice_endpoint.endpoint


def assert_origin(endpoint, *keys, origin="console_test"):
    endpoint.client.portal.call(endpoint.runtime.records.flush)
    for key in keys:
        versions = endpoint.records._versions[key]
        assert versions
        for version in versions:
            assert version.document["origin"] == origin
            assert not {"runId", "itemId"} & version.document.keys()


@pytest.mark.parametrize("voice_endpoint", [RecordStore()], indirect=True)
def test_voice_ready_and_stop_are_console_tests(voice_endpoint):
    endpoint = voice_endpoint
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, settings={"origin": "production"}))
        assert refusal(socket)[0]
    assert not endpoint.records.attempts
    with endpoint.connect() as socket:
        browser, _ = start(endpoint, socket, 2)
        browser.command({"type": "stop"})
        assert browser.until_ended()[-1]["code"] == "stopped"
    assert_origin(endpoint, browser.ready["sessionId"])


@pytest.mark.parametrize("text_endpoint", [RecordStore()], indirect=True)
def test_open_first_turn_and_continuation_are_console_tests(text_endpoint):
    endpoint = text_endpoint
    assert endpoint.post(1, origin="quality_run", runId="run").status_code == 400
    assert not endpoint.records.attempts
    opened = identifier(open_conversation(endpoint, 2))
    assert identifier(endpoint.post(3, conversationId=opened)) == opened
    first_turn = identifier(endpoint.post(4))
    assert_origin(endpoint, opened, first_turn)


@pytest.mark.parametrize("origin", ["quality_run", "simulated_caller"])
@pytest.mark.parametrize("text_endpoint", [RecordStore()], indirect=True)
def test_a_conversation_of_the_evaluation_has_the_origin_of_its_permit(
    text_endpoint, signed_test_permit, origin
):
    endpoint = text_endpoint

    def permit(number):
        digest = f"{number:064x}"
        return signed_test_permit[1](
            {
                "actorId": "evaluation-1",
                "requestId": f"request-{number}",
                "nonce": digest,
                "managementSessionDigest": digest,
                "origin": origin,
            }
        )

    opened = identifier(open_conversation(endpoint, 1, permit=permit(1)))
    assert identifier(endpoint.post(2, permit=permit(2), conversationId=opened)) == opened
    by_hand = identifier(open_conversation(endpoint, 3))
    assert_origin(endpoint, opened, origin=origin)
    assert_origin(endpoint, by_hand)


@pytest.mark.parametrize("text_endpoint", [RecordStore()], indirect=True)
def test_list_and_aggregates_include_all_origins_unless_filtered(text_endpoint):
    endpoint = text_endpoint
    writer = endpoint.runtime.records
    lower = endpoint.clock.utc_now()
    ids = {"console_test": identifier(endpoint.post(1))}

    async def admit_sources():
        await writer.flush()
        for origin in ("production", "simulated_caller", "quality_run"):
            endpoint.clock.advance(300)
            linkage = {} if origin == "production" else {"run_id": "run", "item_id": "item"}
            ids[origin] = f"chat-{origin}"
            turn = writer.admit(
                ids[origin],
                "text",
                new=True,
                agent="welcome",
                revision_id="r1",
                number=1,
                idle=30,
                source=admission.RecordSource(origin=origin, **linkage),
            )
            assert turn is not None
            turn.waiting()
            await writer.flush()

    endpoint.client.portal.call(admit_sources)
    query = {
        "from": lower.isoformat().replace("+00:00", "Z"),
        "to": (lower + timedelta(minutes=20)).isoformat().replace("+00:00", "Z"),
    }
    for selected in (None, *ids):
        params = query if selected is None else query | {"origin": selected}
        page = endpoint.client.get(BASE, headers=WORKLOAD, params=params)
        aggregate = endpoint.client.get(
            BASE + "/aggregates", headers=WORKLOAD, params=params | {"bucket": "5m"}
        )
        assert page.status_code == aggregate.status_code == 200
        expected = ids if selected is None else {selected: ids[selected]}
        items = page.json()["items"]
        assert {row["origin"]: row["id"] for row in items} == expected
        for row in items:
            if row["origin"] in ("simulated_caller", "quality_run"):
                assert (row["runId"], row["itemId"]) == ("run", "item")
            else:
                assert not {"runId", "itemId"} & row.keys()
        result = aggregate.json()
        assert result["totals"]["total"] == len(items) == len(expected)
        assert [row["counts"]["total"] for row in result["buckets"]] == [
            int(origin in expected) for origin in ids
        ]
