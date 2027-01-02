"""The release card: what a check says, and what a publish or an update sends and then shows."""

import asyncio

import httpx
import pytest
import reflex as rx

from management_app.api.configuration import CONFIRMATION_HEADER
from management_app.state.draft_review import STATUS
from tests.unit.test_draft_review_state import (
    CHECK,
    DETAIL,
    LIVE,
    MINE,
    VIEW,
    Page,
    drain,
    opened,
)

ALPHA = {
    "key": "Agent:agents:alpha",
    "kind": "Agent",
    "title": "Billing desk",
    "label": "Agent: Billing desk — Edited prompt",
}
PASSED = [
    "Every community has a routing description",
    "Only reviewed tools are used",
    "Every community can be reached",
]
PUBLISHED = {"id": "revision-4", "number": 4, "live": True}
NEWER = {"id": "revision-5", "number": 5, "live": True}


def checked(**values) -> dict:
    return VIEW | {
        "nextRevision": 4,
        "changes": [ALPHA | {"actor": "Ada Example", "edited_at": "2026-12-26"}],
        "graph": {
            "agents": [{"agentId": "alpha", "name": "Billing desk"}],
            "communities": [{"communityId": "billing", "name": "Billing"}],
        },
        "overlaps": [],
        "overlapUnavailable": False,
        "unreachable": [],
        "updateRequired": False,
        "conflicts": {},
        "blockers": [],
        "confirmations": [],
        **values,
    }


class Card(Page):
    def start(self, **values) -> None:
        """Open the user's draft and check it, as the page does."""
        self.answers[CHECK] = checked(**values)
        self.answers["/v2/revisions"] = {"revisions": self.releases.revisions, "next": None}
        self.open(ALPHA["key"])
        self.check()

    def check(self) -> list:
        return asyncio.run(drain(self.card.check()))

    def checks(self) -> list[str]:
        return [path for _method, path in self.requests if path.startswith("/draft/v1/review")]

    def publish(self) -> list:
        return asyncio.run(drain(self.card.publish()))

    def update(self) -> list:
        return asyncio.run(drain(self.card.update_draft()))

    def published(self, *, number: int | None = 4, newer: bool = False) -> None:
        """From now on, the server knows the draft as published; `newer` is live by now."""
        earlier = [row | {"live": False} for row in self.releases.revisions]
        rows = [NEWER, PUBLISHED | {"live": False}] if newer else [PUBLISHED]
        self.answers |= {
            "/draft/v1/drafts": {"drafts": []},
            DETAIL: {"state": "published"} | ({"revision": number} if number else {}),
            "/v2/revisions": {"revisions": [*rows, *earlier], "next": None},
        }


@pytest.fixture
def card(monkeypatch):
    return Card(monkeypatch)


def test_a_draft_without_findings_passes_with_the_three_named_checks(card):
    card.start()
    assert card.card.result == "Passed" and card.card.passed == PASSED
    assert card.card.problems == card.card.warnings == []
    assert card.card.revision == "R4" and card.card.reason == ""


def test_warnings_name_the_item_and_do_not_stop_publishing(card):
    card.start(unreachable=["billing"], overlaps=[ALPHA["key"]], overlapUnavailable=True)
    unreachable, overlap, unknown = card.card.warnings
    assert "Billing" in unreachable and "Billing desk" in overlap and "check" in unknown
    assert card.card.result == "3 warnings" and card.card.reason == ""
    assert card.card.passed == PASSED[:2]


def test_a_refused_name_is_in_no_warning_of_an_outdated_draft(card):
    refused = "Bearer " + "a" * 40
    graph, changes = checked()["graph"], checked()["changes"]
    graph["agents"][0]["name"] = refused
    card.start(
        updateRequired=True,
        overlaps=[ALPHA["key"]],
        changes=[changes[0] | {"title": refused}],
        graph=graph,
        blockers=[{"path": "agents[0].name", "rule_id": "bearer_token"}],
    )
    (overlap,) = card.card.warnings
    assert overlap.startswith("Agent without a name") and refused not in overlap
    assert card.card.outdated and card.card.problems == []


def test_problems_come_first_in_the_validators_order_and_stop_publishing(card):
    card.start(
        unreachable=["billing"],
        blockers=[
            {"path": "communities[0].description", "rule_id": "community_description_required"},
            {"path": "agents[0].prompt", "rule_id": "enabled_prompt"},
        ],
    )
    assert card.card.result == "2 problems" and len(card.card.warnings) == 1
    community, agent = card.card.problems
    assert "Billing" in community and "Billing desk" in agent
    assert "enabled_prompt" not in agent and "agents[" not in agent
    assert card.card.passed == ["Only reviewed tools are used"]
    assert "problems" in card.card.reason
    card.publish()
    assert card.commands == []


def test_no_check_is_called_passed_when_the_validator_stopped_early(card):
    card.start(blockers=[{"path": "schema", "rule_id": "schema"}])
    assert card.card.result == "1 problem" and card.card.passed == []


def test_a_check_that_cannot_be_read_says_so_and_can_be_repeated(card):
    card.start()
    del card.answers[CHECK]
    card.check()
    assert card.card.error and not card.card.result and card.card.reason
    card.publish()
    assert card.commands == []
    card.answers[CHECK] = checked()
    card.check()
    assert card.card.result == "Passed" and not card.card.error


def test_unsaved_edits_stop_the_check(card):
    card.settings.dirty = True
    card.start()
    assert "unsaved edits" in card.card.reason and not card.card.result
    assert card.checks() == []


def test_an_outdated_draft_is_updated_with_one_choice_per_conflict(card):
    prompt = ALPHA["key"] + "/prompt"
    card.start(updateRequired=True, conflicts={prompt: {"mine": "My text", "live": None}})
    (row,) = card.card.conflicts
    assert row["label"] == "Agent: Billing desk · prompt"
    assert (row["mine"], row["live"]) == ("My text", "Removed")
    assert card.card.outdated and not card.card.result and card.card.reason
    card.publish()
    card.update()
    assert card.commands == []
    card.card.choose(prompt, "other")
    assert card.card.update_reason
    card.card.choose(prompt, "mine")
    card.answers[CHECK] = checked()
    card.put = (200, checked())
    card.update()
    assert card.commands == [VIEW | {"action": "update", "choices": {prompt: "mine"}}]
    assert card.sent[0]["etag"] is None
    assert card.card.status == "Draft updated." and card.card.result == "Passed"


def test_a_choice_shows_characters_that_nobody_can_see_in_text_of_a_server(card):
    from management_app.services.draft_changes import COLLECTIONS

    keys = [f"{COLLECTIONS[name][0]}:{name}:a" for name in ("tools", "mcpConnections")]
    pair = {"mine": "F.", "live": "F.\U000e0061"}
    card.start(updateRequired=True, conflicts=dict.fromkeys([*keys, ALPHA["key"]], pair))
    texts = [(row["mine"], row["live"]) for row in card.card.conflicts]
    assert texts == [("F.", "F.\\u{e0061}")] * 2 + [("F.", "F.\U000e0061")]


@pytest.mark.parametrize(
    "name, item", [({"name": "New first agent"}, 'Agent "New first agent"'), ({}, "An agent")]
)
def test_a_refused_update_names_the_refused_item(card, name, item):
    card.start(updateRequired=True)
    error = {"path": "agents[0].prompt", "rule_id": "enabled_prompt"}
    card.put = (422, {"errors": [error | name]})
    card.update()
    assert item in card.card.refusal and "Billing desk" not in card.card.refusal


def test_a_new_check_clears_the_confirmation(card):
    card.start(confirmations=["voiceInstructions"])
    assert (
        "Voice conversation instructions" in card.card.confirmations
        and "Confirm" in card.card.reason
    )
    card.publish()
    assert card.commands == []
    card.card.confirm(True)
    assert card.card.reason == ""
    card.check()
    assert not card.card.confirmed and card.card.reason
    card.card.confirm(True)
    card.published()
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    assert card.sent[0]["headers"] == {CONFIRMATION_HEADER: "confirmed"}


@pytest.mark.parametrize("audit", ["recorded", "pending"])
def test_a_publish_selects_the_new_live_revision_and_says_who_uses_it(card, audit):
    card.start()
    card.published()
    card.put = (200, {"publishedRevision": 4}, {"X-Audit-Status": audit})
    events = card.publish()
    assert card.commands == [VIEW | {"action": "publish", "draftId": MINE["id"]}]
    assert card.sent == [{"etag": VIEW["liveEtag"], "headers": {}}]
    assert card.state.selected == "" and card.releases.selected == "revision-4"
    assert card.state.published == "revision-4"
    outcome = card.state.outcome
    assert "R4" in outcome and "New conversations use it" in outcome and "keep" in outcome
    assert ("audit" in outcome) is (audit == "pending")
    assert card.drafts.revision == "" and len(events) == 3


def test_a_publish_whose_revision_list_fails_never_selects_an_old_live_revision(card):
    card.start()
    card.published()
    del card.answers["/v2/revisions"]
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    assert card.releases.selected == "" and card.state.ended == "This draft was published."
    # Without the list, nobody knows whether a colleague published after this.
    assert "R4" in card.state.status and "New conversations" not in card.state.status


def test_a_publish_that_is_not_live_any_more_says_what_is(card):
    card.start()
    card.published(newer=True)
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    assert card.releases.selected == card.state.published == "revision-4"
    assert card.state.outcome == "Published R4. R5 is live now."
    assert len(card.commands) == 1


def test_a_publish_reads_a_revision_list_that_the_page_could_not(card):
    card.start()
    card.published()
    card.releases.revisions, card.releases.error = [], "Releases unavailable"
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    assert card.releases.selected == "revision-4" and not card.releases.error
    assert not card.card.busy


def test_a_draft_or_live_that_changed_is_checked_again(card):
    card.start()
    card.answers[CHECK] = checked(
        blockers=[{"path": "agents[0].prompt", "rule_id": "enabled_prompt"}], version="w" * 32
    )
    card.put = (409, {})
    card.publish()
    assert "changed" in card.card.refusal and "Nothing was published" in card.card.refusal
    assert card.card.result == "1 problem" and len(card.commands) == 1


def test_a_refused_draft_says_why_in_plain_words(card):
    card.start()
    card.put = (422, {"errors": [{"path": "agents[0].prompt", "rule_id": "enabled_prompt"}]})
    card.publish()
    assert "Nothing was published" in card.card.refusal and "Billing desk" in card.card.refusal
    assert "enabled_prompt" not in card.card.refusal


@pytest.mark.parametrize("after_write", [False, True])
def test_a_lost_role_is_not_reported_as_nothing_happened(card, after_write):
    card.start()
    card.put = (403, {})
    if after_write:
        card.put = (200, {"publishedRevision": 4})

        def lost(sid, token):
            raise PermissionError

        card.authorize = lost
    card.publish()
    assert "refused" in card.card.refusal and "colleague" in card.card.refusal
    assert "Nothing was published" not in card.card.refusal
    assert card.card.reason and not card.state.published
    card.publish()
    assert len(card.commands) == 1


def write(card, text: str) -> None:
    card.card.write_note(text, card.card.note_edit + 1, card.card.note_reset)


def test_the_note_of_an_imported_file_is_suggested_once(card):
    card.answers["/draft/v1"] = VIEW | {"changes": [{}], "note": "Clearer answers"}
    card.start()
    assert card.card.note == "Clearer answers" and card.commands == []
    write(card, "")
    card.check()
    assert card.card.note == ""


def test_the_note_is_counted_as_it_is_stored_and_sent_only_when_there_is_one(card):
    card.start()
    write(card, " \n\n ")
    assert card.card.note_count == "0 of 1,000 characters"
    write(card, "\U0001f4de" * 1000 + "\n")
    assert card.card.note_count == "1,000 of 1,000 characters" and card.card.reason == ""
    write(card, "n" * 1001)
    assert card.card.note_count == "1,001 of 1,000 characters"
    assert "Shorten the release note" in card.card.reason
    card.publish()
    assert card.commands == []
    write(card, "Clearer answers\r\nThe desk asks first.\n")
    card.published()
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    note = "Clearer answers\nThe desk asks first."
    assert card.commands == [VIEW | {"action": "publish", "draftId": MINE["id"], "note": note}]
    assert card.card.note == ""


def test_a_refused_note_says_why_and_keeps_the_check_and_the_text(card):
    card.start(confirmations=["voiceInstructions"])
    card.card.confirm(True)
    write(card, "Synthetic note")
    card.requests.clear()
    card.put = (422, {"errors": [{"path": "releaseNote", "rule_id": "bearer_token"}]})
    card.publish()
    assert "Nothing was published" in card.card.refusal
    assert "The release note" in card.card.refusal and "access token" in card.card.refusal
    assert "bearer_token" not in card.card.refusal
    assert card.card.note == "Synthetic note" and card.card.confirmed
    assert card.requests == [("PUT", "/draft/v1")] and card.card.reason == ""


@pytest.mark.parametrize("answer", [(409, {}), (422, {"errors": []}), httpx.ReadTimeout("late")])
def test_a_note_stays_until_the_page_is_left_or_the_draft_is_another_one(card, answer):
    card.start()
    write(card, "Synthetic note")
    card.put = answer
    card.publish()
    assert card.card.note == "Synthetic note" and card.card.refusal
    asyncio.run(drain(card.state.load()))
    assert card.card.note == ""
    # A late keystroke from the field that was cleared doesn't bring the text back.
    card.card.write_note("Synthetic note", 9, card.card.note_reset - 1)
    assert card.card.note == ""


def test_a_note_never_moves_to_another_draft(card):
    card.start()
    write(card, "Synthetic note")
    card.state.selected = "b" * 32
    card.check()
    assert card.card.note == ""


def test_the_check_and_the_publish_name_the_shown_draft(card):
    card.start()
    assert card.checks() == [CHECK]
    card.published()
    card.put = (200, {"publishedRevision": 4})
    card.publish()
    assert card.commands == [VIEW | {"action": "publish", "draftId": MINE["id"]}]


@pytest.mark.parametrize("at", ["check", "publish"])
def test_a_shown_draft_that_was_replaced_says_how_it_ended(card, at):
    other = MINE | {"id": "b" * 32}
    view = VIEW | {"version": "w" * 32}
    card.start()
    write(card, "Synthetic note")
    card.requests.clear()
    card.answers |= {
        "/draft/v1/drafts": {"drafts": [other]},
        "/draft/v1": view | {"changes": [{}]},
        DETAIL: {"state": "discarded"},
        CHECK: 409,
    }
    card.put = (409, {})
    events = card.check() if at == "check" else card.publish()
    assert card.checks() == ([CHECK] if at == "check" else [])
    assert card.state.ended == "This draft was discarded." and card.state.live == ""
    assert [row["id"] for row in card.state.rows] == [other["id"]]
    assert not card.card.result and not card.card.error
    assert str(rx.set_focus(STATUS).args) in [str(getattr(event, "args", "")) for event in events]
    sent = [] if at == "check" else [VIEW | {"action": "publish", "draftId": MINE["id"]}]
    assert [{k: v for k, v in c.items() if k != "note"} for c in card.commands] == sent
    # Nothing is left to publish, and the note doesn't move to the new draft.
    card.publish()
    assert len(card.commands) == len(sent)
    checks = f"/draft/v1/review?draftId={other['id']}&version={view['version']}"
    card.answers |= {
        DETAIL.replace(MINE["id"], other["id"]): opened(ALPHA["key"], draft=other),
        checks: checked(**view),
    }
    asyncio.run(drain(card.state.open(other["id"])))
    card.check()
    assert card.card.result == "Passed" and card.card.note == ""
    card.publish()
    assert card.commands[-1] == view | {"action": "publish", "draftId": other["id"]}


def changed(card, answer: dict | int) -> str:
    """From now on, the shown draft has other content; `answer` is for its new version."""
    view = VIEW | {"version": "w" * 32}
    checks = CHECK.replace(VIEW["version"], view["version"])
    card.answers |= {
        "/draft/v1": view | {"changes": [{}]},
        DETAIL: opened("Agent:agents:beta"),
        CHECK: 409,
        checks: answer,
    }
    card.requests.clear()
    return checks


def test_a_shown_draft_that_changed_is_loaded_and_checked_again(card):
    card.start()
    write(card, "Synthetic note")
    checks = changed(card, checked(version="w" * 32))
    card.check()
    assert card.checks() == [CHECK, checks]
    assert card.card.refusal == (
        "Your draft changed, or this page was open for too long. It was loaded again."
    )
    assert [row["key"] for row in card.state.changes] == ["Agent:agents:beta"]
    assert card.card.result == "Passed" and card.card.note == "Synthetic note"
    # The sentence is about that check only.
    card.answers[checks] = checked(version="w" * 32)
    card.check()
    assert card.card.refusal == "" and card.card.result == "Passed"


def test_a_shown_draft_that_changes_twice_is_not_checked_a_third_time(card):
    card.start()
    checks = changed(card, 409)
    card.check()
    assert card.checks() == [CHECK, checks]
    assert card.card.error == "The check isn't available" and not card.card.result
    assert card.card.refusal == ""
    card.publish()
    assert card.commands == []


def test_a_shown_draft_without_its_own_check_is_not_published(card):
    card.start()
    write(card, "Synthetic note")
    card.state.selected = "b" * 32
    card.publish()
    assert card.commands == []


@pytest.mark.parametrize("answer", [httpx.ReadTimeout("late"), (503, {}), (504, {})])
@pytest.mark.parametrize("state", ["published", "open"])
def test_an_unknown_result_is_read_and_never_sent_again(card, answer, state):
    card.start()
    if state == "published":
        card.published()
    card.put = answer
    card.publish()
    assert len(card.commands) == 1
    if state == "published":
        assert card.state.ended == "Your draft was published as R4."
        assert card.state.status == "R4 is live now."
    else:
        assert "isn't known" in card.card.refusal and "R3 is live" in card.card.refusal
        assert card.card.result == "Passed"


@pytest.mark.parametrize(
    ("number", "listed", "text"),
    [
        (4, True, "Your draft was published as R4. R5 is live now."),
        (4, False, "Your draft was published as R4. Reload the page to see what is live."),
        (
            None,
            True,
            "This draft was published. Its revision number couldn't be read. R5 is live now.",
        ),
    ],
)
def test_an_unknown_result_names_the_drafts_own_revision_and_what_is_live(
    card, number, listed, text
):
    card.start()
    card.published(number=number, newer=True)
    if not listed:
        del card.answers["/v2/revisions"]
    card.put = httpx.ReadTimeout("late")
    card.publish()
    assert f"{card.state.ended} {card.state.status}" == text
    card.publish()
    assert len(card.commands) == 1


def test_an_unknown_result_that_cannot_be_read_leaves_nothing_to_publish(card):
    card.start()
    card.put = httpx.ReadTimeout("late")
    card.answers = {}
    card.publish()
    assert "isn't known" in card.card.refusal and card.card.reason
    card.publish()
    assert len(card.commands) == 1


def test_a_late_check_for_another_selection_is_dropped(card):
    card.start()

    def closes(path):
        if path == CHECK:
            card.state.selected = "b" * 32

    card.during = closes
    card.check()
    assert not card.card.result and card.card.problems == [] and not card.card._versions


def test_a_colleagues_draft_is_never_checked(card):
    card.start()
    card.state.own = False
    card.requests.clear()
    card.check()
    assert card.requests == [] and not card.card.result
    card.publish()
    assert card.commands == []


def test_without_the_draft_host_nothing_is_sent(monkeypatch):
    card = Card(monkeypatch, host=False)
    card.state.selected, card.state.own, card.state.live = MINE["id"], True, "R3"
    card.check()
    card.publish()
    card.update()
    card.card.choose("key", "mine")
    card.card.confirm(True)
    assert card.requests == [] and card.commands == []


def test_the_top_bar_opens_the_users_draft_on_releases(card):
    card.start()
    asyncio.run(drain(card.state.load()))
    card.releases.selected = LIVE["id"]
    asyncio.run(card.drafts.open_review("overview"))
    # The earlier list would show the page twice, and the second time closes the draft.
    assert card.releases.revisions == [] and card.releases.loading
    asyncio.run(drain(card.state.load()))
    assert card.state.selected == MINE["id"] and card.releases.selected == ""
    # Only the top bar asks for the draft: opening the page itself keeps live selected.
    asyncio.run(drain(card.state.load()))
    assert card.state.selected == ""


def test_the_top_bar_keeps_unsaved_edits_on_the_page(card):
    card.settings.dirty = True
    assert asyncio.run(card.drafts.open_review("channels")) is None
    assert "unsaved edits" in card.drafts.result and not card.state._wanted


def test_changes_on_the_page_ask_for_a_new_check(card):
    card.answers[DETAIL] = opened(ALPHA["key"])
    check = type(card.card).check
    asyncio.run(drain(card.state.load()))
    assert check in asyncio.run(drain(card.state.open(MINE["id"])))
    assert check in asyncio.run(drain(card.state.refresh()))
    assert check in card.discard(ALPHA["key"])


QUALITY_FAILED = {"state": "failed", "passed": 178, "total": 180}


def test_a_result_that_is_not_required_is_only_a_warning(card):
    card.start(quality=QUALITY_FAILED | {"required": False})
    assert card.card.quality["label"] == "Failed"
    assert card.card.quality["share"] == "178 of 180 conversations"
    assert card.card.warnings == ["The draft fails the gate."]
    assert card.card.reason == ""


def test_a_required_result_is_the_reason_after_the_approval(card):
    card.start(quality=QUALITY_FAILED | {"required": True})
    assert card.card.reason == "The draft fails the gate." and card.card.warnings == []
    card.start(
        quality=QUALITY_FAILED | {"required": True}, approval={"state": "none", "required": True}
    )
    assert card.card.reason == "An approval is needed first."
    card.start(quality={"state": "passed", "passed": 180, "total": 180, "required": True})
    assert card.card.reason == "" and card.card.quality["label"] == "Passed"
    assert card.card.quality["text"] == ""


def test_a_release_says_when_a_blocking_limit_was_not_checked(card):
    card.start(quality={"state": "passed", "required": True, "limitsUnchecked": True})
    assert card.card.quality["label"] == "Passed"
    assert card.card.quality["text"] == "Limits for the time to the answer weren't checked."
    assert card.card.reason == "" and card.card.warnings == []


def test_a_failed_check_leaves_no_number_and_no_result(card):
    card.start(quality=QUALITY_FAILED | {"required": True})
    assert card.card.revision == "R4"
    card.answers[CHECK] = 503
    card.check()
    assert card.card.revision == "" and card.card.quality["state"] == ""
