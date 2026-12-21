"""Authority 1.1.0: owner heartbeats, the `closing` phase, `fencedAt` and unconfirmed release.

The rules are those of `specs/008-allegro-platform-hardening/data-model.md` (test authority, test
slot and cleanup evidence) and guarantee G6 of the test-authority contract: `closing` never
outlives `closeBy`, and `closeBy` never passes `expiresAt`.
"""

import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from caller_runtime.domain.conversation import CleanupEvidence, TestAuthority, TestSlot

START = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
UNCONFIRMED = "released-unconfirmed-0001"


def at(seconds: float) -> str:
    return (START + timedelta(seconds=seconds)).isoformat()


def slot_document(**changes):
    document = {
        "sessionId": "test-slot",
        "actorKey": "a" * 64,
        "requestId": "request-slot",
        "mode": "speech",
        "ownerId": "owner-a",
        "ownerEpoch": 1,
        "revisionId": "revision-slot",
        "graphHash": "b" * 64,
        "policyHash": "c" * 64,
        "startedAt": at(0),
        "admissionDeadlineUtc": at(10),
        "authExpiresAt": at(900),
        "expiresAt": at(600),
        "idleExpiresAt": at(120),
        "phase": "active",
        "readyAt": at(2),
        "activeAgentId": "welcome",
        "activeCommunityId": None,
    }
    document.update(changes)
    return document


def authority_document(slots=(), **changes):
    document = {
        "ttl": -1,
        "id": "browser-test-authority-v1",
        "sessionId": "browser-test-authority-v1",
        "schemaVersion": "1.1.0",
        "utcHighWater": at(700),
        "slots": list(slots),
        "consumedNonces": {},
    }
    document.update(changes)
    return document


def slot(**changes) -> TestSlot:
    return TestSlot.model_validate_json(json.dumps(slot_document(**changes)))


def authority(slots=(), **changes) -> TestAuthority:
    return TestAuthority.load(json.dumps(authority_document(slots, **changes)))


def test_released_text_predecessors_are_per_conversation_bounded_and_expire():
    from caller_runtime.adapters.admission_repository import _AuthorityBody

    current = authority()
    now = current.utc_high_water
    for i in range(101):
        order = current.next_order("chat", now)
        if i == 16:
            assert len(order.predecessors) == 16
        if i > 16:
            assert order.predecessors is None
        slot = slot_document(mode="text", textOrder=order.model_dump(mode="json"))
        prior = current.model_copy(
            update={"slots": [TestSlot.model_validate_json(json.dumps(slot))]}
        )
        prepared = _AuthorityBody.prepare(prior).transition(authority())
        current = current.with_releases(prior)
        assert prepared.model == current
        assert prepared.document() == current.model_dump(mode="json", by_alias=True)
        assert prepared.wire_size == len(current.model_dump_json(by_alias=True).encode())
        if i < 100:
            assert current.next_order("other", now).predecessors == ()
    assert len(current.released_turns) == 100
    assert current.next_order("chat", now).nonce > order.nonce
    assert current.next_order("other", now).predecessors is None
    later = authority(utcHighWater=at(722)).with_releases(current)
    assert (
        not later.released_turns
        and later.next_order("chat", later.utc_high_water).predecessors == ()
    )


@pytest.mark.parametrize("expired", [False, True])
def test_reservation_orders_after_the_largest_unexpired_matching_predecessor(expired):
    from caller_runtime.adapters.admission_repository import _AuthorityBody

    rows = [
        {"key": key, "nonce": nonce * 32, "until": at(expiry)}
        for key, nonce, expiry in (
            ("chat", "b", 719),
            ("other", "e", 720),
            ("chat", "9", 721),
        )
    ]
    if expired:
        rows.insert(0, {"key": "chat", "nonce": "f" * 32, "until": at(700)})
    previous = authority(releasedTurns=rows)
    order = previous.next_order("chat", previous.utc_high_water)
    assert order.predecessors == ("b" * 32, "9" * 32)
    assert order.nonce == "b" * 31 + "c"
    added = authority([slot_document(mode="text", textOrder=order.model_dump(mode="json"))])
    prepared = _AuthorityBody.prepare(previous).transition(added)
    expected = added.with_releases(previous)
    assert prepared.document() == expected.model_dump(mode="json", by_alias=True)


@pytest.mark.parametrize("prior_gap, expected", [(721, 721), (705, 720), (None, 720)])
def test_overflow_keeps_the_latest_gap_across_unsorted_evicted_rows(prior_gap, expected):
    from caller_runtime.adapters.admission_repository import _AuthorityBody

    rows = [
        {"key": "chat", "nonce": f"{i + 1:032x}", "until": at(expiry)}
        for i, expiry in enumerate((720, 710))
    ]
    rows += [{"key": "other", "nonce": f"{i:032x}", "until": at(722)} for i in range(200, 298)]
    released = [
        slot_document(
            sessionId=f"text-slot-{i}",
            actorKey=f"{i + 1:064x}",
            mode="text",
            textOrder={"key": "chat", "nonce": f"{i + 900:032x}", "predecessors": []},
        )
        for i in range(2)
    ]
    changes = {"releasedTurns": rows}
    if prior_gap is not None:
        changes["orderGapUntil"] = at(prior_gap)
    previous = authority(released, **changes)
    current = authority().with_releases(previous)
    prepared = _AuthorityBody.prepare(previous).transition(authority())
    assert prepared.model == current
    assert len(current.released_turns) == 100
    assert current.order_gap_until == START + timedelta(seconds=expected)
    for second in (711, expected - 0.5):
        assert current.next_order("chat", START + timedelta(seconds=second)).predecessors is None
    after = current.next_order("chat", START + timedelta(seconds=expected))
    assert after.predecessors == (f"{900:032x}", f"{901:032x}")


def test_release_window_tracks_the_first_expiry_even_for_unsorted_rows():
    from caller_runtime.adapters.admission_repository import _AuthorityBody

    rows = [
        {"key": "chat", "nonce": f"{i:032x}", "until": at(expiry)}
        for i, expiry in enumerate((719, 703, 715))
    ]
    current = authority(releasedTurns=rows, orderGapUntil=at(701))
    prepared = _AuthorityBody.prepare(current)
    for second, expected in ((700, 3), (701, 3), (703, 2), (715, 1), (719, 0)):
        changed = authority(utcHighWater=at(second))
        prepared = prepared.transition(changed)
        assert len(prepared.model.released_turns) == expected
        assert (prepared.model.order_gap_until is not None) == (second < 701)
        assert prepared.document() == json.loads(prepared.model.model_dump_json(by_alias=True))
        assert prepared.wire_size == len(prepared.model.model_dump_json(by_alias=True).encode())


def test_prepared_authority_isolates_and_rechecks_nonce_expiries():
    from caller_runtime.adapters.admission_repository import _AuthorityBody

    nonces = {f"{n:064x}": at(701 + n / 1000) for n in range(100)}
    original = authority(consumedNonces=nonces)
    prepared = _AuthorityBody.prepare(original)
    same = prepared.transition(original)
    outgoing = same.document()
    assert outgoing == original.model_dump(mode="json", by_alias=True)
    assert same.wire_size == len(original.model_dump_json(by_alias=True).encode())
    assert same.matches(outgoing)
    outgoing["consumedNonces"].clear()
    assert not same.matches(outgoing)
    assert prepared.document() == same.document() == original.model_dump(mode="json", by_alias=True)

    del nonces[f"{0:064x}"]
    nonces["a" * 64] = at(730)
    renewed = authority(utcHighWater=at(701), consumedNonces=nonces)
    changed = same.transition(renewed)
    assert not same.matches(changed.document())
    assert not changed.matches(same.document())
    assert changed.document() == renewed.model_dump(mode="json", by_alias=True)
    assert changed.wire_size == len(renewed.model_dump_json(by_alias=True).encode())


def closing(reason, started, close_by):
    return {"reason": reason, "startedAt": at(started), "closeBy": at(close_by)}


def attempt(kind, number, **changes):
    document = {
        "number": number,
        "kind": kind,
        "sessionId": "test-slot",
        "attemptId": f"attempt-{kind}",
        "ownerId": "owner-a",
        "ownerEpoch": 1,
        "generation": 1,
        "bindingHash": "d" * 64,
        "provenanceRef": "source-slot",
        "recordedAt": at(5),
    }
    document.update(changes)
    return document


def evidence(kind, **changes):
    document = {
        "kind": kind,
        "sessionId": "test-slot",
        "mode": "speech",
        "ownerId": "owner-a",
        "ownerEpoch": 1,
        "attemptWatermark": 0,
        "observedAt": at(40),
        "disposalRef": "disposal-slot",
    }
    document.update(changes)
    return document


# --- schema version and owners ------------------------------------------------------------


@pytest.mark.quick
def test_authority_reads_1_0_0_and_1_1_0_and_writes_1_1_0():
    old = authority(schemaVersion="1.0.0")
    assert old.schema_version == "1.1.0" and old.owners == {}
    stored = json.loads(old.model_dump_json(by_alias=True))
    assert stored["schemaVersion"] == "1.1.0" and stored["owners"] == {}
    current = authority(owners={"owner-a": at(690)})
    assert current.owners == {"owner-a": START + timedelta(seconds=690)}
    for version in ("0.9.0", "1.2.0", "2.0.0"):
        with pytest.raises(ValidationError):
            authority(schemaVersion=version)


@pytest.mark.quick
def test_a_fenced_slot_of_a_1_0_0_document_gets_the_high_water_mark_as_its_fence_time():
    fenced = slot_document(phase="ending", terminalFence=True)
    old = authority([fenced], schemaVersion="1.0.0")
    assert old.slots[0].fenced_at == START + timedelta(seconds=700)
    with pytest.raises(ValidationError):
        authority([fenced])


@pytest.mark.quick
def test_owners_hold_at_most_sixteen_entries_seen_no_later_than_the_high_water_mark():
    sixteen = {f"owner-{index}": at(600) for index in range(16)}
    assert len(authority(owners=sixteen).owners) == 16
    with pytest.raises(ValidationError):
        authority(owners=sixteen | {"owner-16": at(600)})
    with pytest.raises(ValidationError):
        authority(owners={"owner-a": at(701)})
    with pytest.raises(ValidationError):
        authority(owners={"not an id": at(600)})


# --- closing ------------------------------------------------------------------------------


@pytest.mark.quick
@pytest.mark.parametrize(
    "reason,started,close_by",
    [
        ("inactivity", 120, 135),
        ("inactivity", 121, 130),
        ("time_limit", 575, 599),
        ("other", 500, 599),
    ],
)
def test_closing_accepts_each_reason_within_its_deadline(reason, started, close_by):
    closed = slot(phase="closing", closing=closing(reason, started, close_by))
    assert closed.phase == "closing" and not closed.terminal_fence
    assert closed.closing is not None and closed.closing.reason == reason
    assert closed.closing.close_by <= closed.expires_at


@pytest.mark.quick
@pytest.mark.parametrize(
    "reason,started,close_by,changes",
    [
        # `startedAt < closeBy <= expiresAt`
        ("other", 500, 500, {}),
        ("other", 500, 499, {}),
        ("time_limit", 590, 601, {}),
        # inactivity: `closeBy <= idleExpiresAt + 15 s`
        ("inactivity", 120, 136, {}),
        # time_limit: `closeBy = expiresAt - 1 s`
        ("time_limit", 575, 598, {}),
        ("time_limit", 575, 600, {}),
        # other: `closeBy <= min(expiresAt, authExpiresAt) - 1 s`
        ("other", 500, 600, {}),
        ("other", 300, 400, {"authExpiresAt": at(400)}),
        # `startedAt >= readyAt`
        ("other", 1, 100, {}),
    ],
)
def test_closing_refuses_a_deadline_outside_its_rule(reason, started, close_by, changes):
    with pytest.raises(ValidationError):
        slot(phase="closing", closing=closing(reason, started, close_by), **changes)


@pytest.mark.quick
def test_closing_is_present_exactly_from_the_closing_phase_on():
    with pytest.raises(ValidationError):
        slot(phase="closing")
    for phase in ("starting", "active"):
        with pytest.raises(ValidationError):
            slot(phase=phase, closing=closing("other", 500, 599))
    with pytest.raises(ValidationError):
        slot(phase="closing", closing=closing("idle", 120, 130))
    kept = slot(
        phase="ending",
        terminalFence=True,
        fencedAt=at(130),
        closing=closing("inactivity", 120, 135),
    )
    assert kept.closing is not None and kept.closing.reason == "inactivity"
    assert slot(phase="ending", terminalFence=True, fencedAt=at(50)).closing is None


@pytest.mark.quick
def test_closing_is_not_terminal_and_only_ending_and_cleanup_pending_are():
    with pytest.raises(ValidationError):
        slot(
            phase="closing",
            terminalFence=True,
            fencedAt=at(130),
            closing=closing("other", 500, 599),
        )
    for phase in ("ending", "cleanup_pending"):
        with pytest.raises(ValidationError):
            slot(phase=phase)


# --- fencedAt ----------------------------------------------------------------------------


@pytest.mark.quick
def test_fenced_at_is_required_exactly_when_the_terminal_fence_is_set():
    assert slot(phase="ending", terminalFence=True, fencedAt=at(50)).fenced_at == START + timedelta(
        seconds=50
    )
    with pytest.raises(ValidationError):
        slot(phase="ending", terminalFence=True)
    with pytest.raises(ValidationError):
        slot(fencedAt=at(50))
    with pytest.raises(ValidationError):
        slot(phase="ending", terminalFence=True, fencedAt=at(-1))
    with pytest.raises(ValidationError):
        slot(
            phase="ending",
            terminalFence=True,
            fencedAt=at(119),
            closing=closing("inactivity", 120, 135),
        )


@pytest.mark.quick
def test_fence_and_closing_times_count_as_authority_observations():
    fenced = slot_document(phase="ending", terminalFence=True, fencedAt=at(701))
    with pytest.raises(ValidationError):
        authority([fenced])
    late = slot_document(phase="closing", closing=closing("other", 500, 599))
    with pytest.raises(ValidationError):
        authority([late], utcHighWater=at(499))


# --- released_unconfirmed -----------------------------------------------------------------


@pytest.mark.quick
def test_released_unconfirmed_names_a_nonempty_set_of_live_or_model():
    for unconfirmed in (["live"], ["model"], ["live", "model"]):
        checked = CleanupEvidence.model_validate_json(
            json.dumps(
                evidence(
                    "released_unconfirmed",
                    unconfirmed=unconfirmed,
                    attemptWatermark=1,
                    settlementRef=UNCONFIRMED,
                )
            )
        )
        assert checked.unconfirmed == unconfirmed
    for unconfirmed in ([], ["capability"], ["live", "live"], None):
        with pytest.raises(ValidationError):
            CleanupEvidence.model_validate_json(
                json.dumps(
                    evidence(
                        "released_unconfirmed",
                        unconfirmed=unconfirmed,
                        attemptWatermark=1,
                        settlementRef=UNCONFIRMED,
                    )
                )
            )
    with pytest.raises(ValidationError):
        CleanupEvidence.model_validate_json(
            json.dumps(evidence("no_external_attempt", unconfirmed=["model"]))
        )
    with pytest.raises(ValidationError):
        CleanupEvidence.model_validate_json(
            json.dumps(evidence("released_unconfirmed", unconfirmed=["model"], attemptWatermark=1))
        )


@pytest.mark.quick
def test_released_unconfirmed_has_no_closure_when_live_is_unconfirmed():
    closure = {
        "sessionId": "test-slot",
        "providerSessionId": "provider-slot",
        "ownerId": "owner-a",
        "ownerEpoch": 1,
        "generation": 1,
        "observedAt": at(30),
        "provenanceRef": "source-slot",
        "reason": "close_requested",
        "voiceSeconds": 20.0,
        "authenticated": True,
    }
    with pytest.raises(ValidationError):
        CleanupEvidence.model_validate_json(
            json.dumps(
                evidence(
                    "released_unconfirmed",
                    unconfirmed=["live"],
                    attemptWatermark=1,
                    settlementRef=UNCONFIRMED,
                    closure=closure,
                )
            )
        )
    model_only = CleanupEvidence.model_validate_json(
        json.dumps(
            evidence(
                "released_unconfirmed",
                unconfirmed=["model"],
                attemptWatermark=2,
                settlementRef=UNCONFIRMED,
                closure=closure,
            )
        )
    )
    assert model_only.closure is not None


def unconfirmed_live_slot(**changes):
    document = {
        "phase": "ending",
        "terminalFence": True,
        "fencedAt": at(30),
        "attemptedThrough": 1,
        "settledThrough": 1,
        "liveEverAttempted": True,
        "resources": {
            "model": {},
            "capability": {},
            "live": {
                "attempted": 1,
                "settled": 1,
                "attempt": attempt("live", 1, providerSessionId="provider-slot"),
                "settlementRef": UNCONFIRMED,
            },
        },
    }
    document.update(changes)
    return slot_document(**document)


@pytest.mark.quick
def test_a_fenced_slot_may_settle_live_without_a_receipt_only_as_released_unconfirmed():
    released = TestSlot.model_validate_json(
        json.dumps(
            unconfirmed_live_slot(
                phase="cleanup_pending",
                cleanupEvidence=evidence(
                    "released_unconfirmed",
                    unconfirmed=["live"],
                    attemptWatermark=1,
                    settlementRef=UNCONFIRMED,
                ),
            )
        )
    )
    assert released.cleanup_evidence is not None
    assert released.cleanup_evidence.unconfirmed == ["live"]
    # Settled without a receipt before the evidence is written: still only behind the fence.
    assert TestSlot.model_validate_json(json.dumps(unconfirmed_live_slot())).closure_receipt is None
    with pytest.raises(ValidationError):
        TestSlot.model_validate_json(
            json.dumps(unconfirmed_live_slot(phase="active", terminalFence=False, fencedAt=None))
        )
    ordinary = unconfirmed_live_slot()
    ordinary["resources"]["live"]["settlementRef"] = "live-closed-0001"
    with pytest.raises(ValidationError):
        TestSlot.model_validate_json(json.dumps(ordinary))
    for wrong in (["model"], ["live", "model"]):
        with pytest.raises(ValidationError):
            TestSlot.model_validate_json(
                json.dumps(
                    unconfirmed_live_slot(
                        phase="cleanup_pending",
                        cleanupEvidence=evidence(
                            "released_unconfirmed",
                            unconfirmed=wrong,
                            attemptWatermark=1,
                            settlementRef=UNCONFIRMED,
                        ),
                    )
                )
            )
