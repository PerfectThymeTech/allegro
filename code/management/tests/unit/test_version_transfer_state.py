"""Export and import on Releases: one file for a version, and one file that becomes a draft."""

import asyncio
import base64
import json

import pytest
import reflex as rx

from management_app.pages.releases import releases_content
from management_app.state import version_transfer as transfer
from management_app.state.version_transfer import EXPORT_ERRORS
from tests.unit.test_draft_review_state import (
    DETAIL,
    EARLIER,
    LIVE,
    MINE,
    VIEW,
    Page,
    change,
    drain,
    opened,
)

EXPORT = "/draft/v1/export?revision=" + LIVE["id"]
FILE = {"name": "allegro-int-r3.json", "file": '{\n  "formatVersion": 1\n}\n'}


@pytest.fixture
def page(monkeypatch):
    found = Page(monkeypatch)
    found.answers[EXPORT] = FILE
    return found


def export(page) -> list:
    """What the browser is asked to do."""
    return [step for step in asyncio.run(drain(page.transfer.export())) if step is not None]


def test_one_click_downloads_the_shown_version_once(page):
    (download,) = export(page)
    sent = str(rx.event.fix_events([download], token="synthetic"))
    assert FILE["name"] in sent and "data:application/json" in sent
    assert page.requests == [("GET", EXPORT)]
    assert not page.transfer.exporting and page.transfer.export_problem == ""


@pytest.mark.parametrize("status", [401, 403, 413, 422, 503, 504])
def test_every_refusal_has_its_sentence_and_gives_no_file(page, status):
    page.answers[EXPORT] = status
    assert export(page) == []
    sentence = page.transfer.export_problem
    assert sentence == EXPORT_ERRORS.get(status, EXPORT_ERRORS[0]) and str(status) not in sentence
    assert page.transfer.export_of == LIVE["id"] and not page.transfer.exporting
    page.answers[EXPORT] = FILE
    assert len(export(page)) == 1 and page.transfer.export_problem == ""


def test_a_role_that_ends_during_the_export_gives_no_file(page):
    def refuse(sid, token):
        raise PermissionError

    page.during = lambda path: setattr(page, "authorize", refuse)
    assert export(page) == [] and page.transfer.export_problem


def test_nothing_is_sent_without_a_shown_version_or_during_an_export(page):
    page.releases.selected = ""
    assert export(page) == []
    page.releases.selected, page.transfer.exporting = EARLIER["id"], True
    assert export(page) == [] and page.requests == []


def test_a_host_without_drafts_has_no_button_and_sends_nothing(monkeypatch, page):
    assert '"Export"' in json.dumps(str(releases_content(personal=True))).replace("\\", "")
    assert "VersionTransferState" not in str(releases_content())
    from management_app.state import drafts

    monkeypatch.setattr(drafts, "personal_drafts", lambda services: False)
    assert export(page) == [] and page.requests == [] and page.transfer.export_problem


CHECKED = VIEW | {
    "environment": "INT",
    "revisionNumber": 28,
    "note": "Clearer answers",
    "changedByHand": False,
    "changes": [change("agents:one")],
    "missing": ['The tool "Orders" isn\'t approved here.'],
    "environmentValues": ["The address differs."],
    "blockers": [],
    "draft": False,
    "result": "r" * 64,
}
SECRET = {"path": "releaseNote", "code": "secret_detected", "rule_id": "bearer_token"}
TEXT = '{"formatVersion": 1}'
CONFIRM = {key: CHECKED[key] for key in ("result", "version", "operation", "liveEtag")}


def piece(page, data: bytes, *, file: int = 1, position: int = 0, last: bool = True) -> list:
    sent = base64.b64encode(data).decode()
    return asyncio.run(drain(page.transfer.receive_file(file, position, last, sent)))


def choose(page, **checked) -> None:
    """Open the import, choose a file and get this result of the check."""
    page.put = (200, CHECKED | checked)
    asyncio.run(page.transfer.open_import())
    piece(page, TEXT.encode())


def use(page) -> list:
    """Press **Use as my draft**, and run what follows without a question."""
    following = asyncio.run(page.transfer.use())
    return page.replace() if following is type(page.state).confirm_load else []


def forgotten(page) -> bool:
    return page.transfer._data == b"" and page.transfer._checked is None


def test_a_checked_file_shows_its_changes_and_what_is_different_here(page):
    choose(page, changedByHand=True)
    # The server knows the voices of this environment only after the status was read.
    assert page.requests[-2:] == [("GET", "/v1/status"), ("PUT", "/draft/v1/import")]
    assert page.commands == [{"file": TEXT}]
    assert page.transfer.phase == "result" and page.transfer.by_hand
    assert page.transfer.sentence == "From INT, R28. 1 change compared with live."
    assert page.transfer.here == [*CHECKED["missing"], *CHECKED["environmentValues"]]
    assert page.releases.note == "Clearer answers" and page.releases.against == "live"
    assert page.releases.lines[0]["text"] == "Line of agents:one"


def test_the_same_content_as_live_says_so_and_can_not_be_used(page):
    choose(page, changes=[], missing=[], environmentValues=[])
    assert page.transfer.sentence == "Nothing would change. The content is the same as live."
    assert page.transfer.phase == "result" and page.releases.against == ""
    assert use(page) == [] and len(page.commands) == 1


@pytest.mark.parametrize(
    ("put", "sentence"),
    [
        ((422, {"errors": [{"path": "file", "code": "file_damaged"}]}), transfer.DAMAGED),
        ((422, {"errors": [{"path": "file", "code": "file_newer"}]}), transfer.NEWER),
        ((422, {"errors": [SECRET]}), "The release note"),
        ((413, {}), transfer.TOO_LARGE),
        ((503, {}), transfer.UNCHECKED),
        ((504, {}), transfer.UNCHECKED),
        ((409, {}), transfer.UNCHECKED),
        (TimeoutError(), transfer.UNCHECKED),
        ((200, CHECKED | {"blockers": ["Agent A needs a prompt.", "Second."]}), "Agent A needs"),
    ],
)
def test_every_refusal_is_one_sentence_and_forgets_the_file(page, put, sentence):
    choose(page)
    page.put = put
    piece(page, TEXT.encode(), file=2)
    assert page.transfer.phase == "refused" and page.transfer.sentence.startswith(sentence)
    assert "Second" not in page.transfer.sentence and forgotten(page)
    # Nothing of the earlier result stays.
    assert page.transfer.here == [] and page.releases.changes == [] and page.releases.note == ""


def test_a_file_that_is_no_text_or_too_large_is_never_sent(page, monkeypatch):
    asyncio.run(page.transfer.open_import())
    piece(page, b"\xff\xfe")
    assert page.transfer.sentence == transfer.DAMAGED
    asyncio.run(page.transfer.refuse_file(True))
    assert page.transfer.sentence == transfer.TOO_LARGE
    monkeypatch.setattr(transfer, "FILE_LIMIT", 3)
    piece(page, b"1234")
    assert page.transfer.sentence == transfer.TOO_LARGE
    assert page.commands == [] and forgotten(page)


def test_only_the_last_chosen_file_counts(page):
    asyncio.run(page.transfer.open_import())
    page.put = (200, CHECKED)
    piece(page, b"early", last=False)
    piece(page, TEXT[:5].encode(), file=2, last=False)
    piece(page, b" rest", position=1)
    assert page.commands == [] and page.transfer.phase == "checking"
    piece(page, TEXT[5:].encode(), file=2, position=1)
    assert page.commands == [{"file": TEXT}]


def test_a_file_becomes_the_draft_without_a_question_if_there_is_none(page):
    choose(page)
    page.answers[DETAIL] = opened("agents:one")
    page.put = (200, {})
    use(page)
    assert page.commands[1:] == [CONFIRM | {"file": TEXT, "replace": False}]
    assert page.state.selected == MINE["id"] and not page.transfer.importing
    assert page.state.status == "INT, R28 loaded into your draft. Live is unchanged."
    # The card leaves the page with this.
    asyncio.run(page.transfer.leave_import())
    assert forgotten(page)


def test_an_existing_draft_is_replaced_only_after_the_question(page):
    choose(page, draft=True)
    page.answers[DETAIL] = opened("agents:one")
    assert use(page) == [] and page.state.asking and len(page.commands) == 1
    page.state.cancel_load(False)
    assert not page.state.asking and page.transfer.phase == "result"
    assert use(page) == [] and page.state.asking
    page.put = (200, {})
    page.replace()
    page.replace()
    assert page.commands[1:] == [CONFIRM | {"file": TEXT, "replace": True}]


@pytest.mark.parametrize("put", [(409, {}), (503, {}), TimeoutError()])
def test_an_unclear_or_refused_answer_sends_nothing_again(page, put):
    choose(page)
    page.put = put
    use(page)
    assert len(page.commands) == 2
    assert page.transfer.phase == "refused" and page.transfer.sentence == page.state.refusal != ""
    assert forgotten(page) and use(page) == [] and len(page.commands) == 2


def test_unsaved_edits_are_named_before_a_file_is_used(page):
    choose(page)
    page.studio.dirty = True
    assert use(page) == [] and len(page.commands) == 1
    assert page.transfer.sentence == transfer.UNSAVED
    page.studio.dirty, page.put = False, (200, {})
    use(page)
    assert len(page.commands) == 2


def test_cancel_forgets_the_file_and_shows_the_newest_version(page):
    choose(page)
    steps = asyncio.run(page.transfer.cancel_import())
    assert forgotten(page) and not page.transfer.importing and page.releases.changes == []
    assert LIVE["id"] in str(rx.event.fix_events(steps[:1], token="synthetic"))


def test_leaving_for_a_version_forgets_the_file_but_keeps_what_is_shown(page):
    choose(page)
    page.releases.select(EARLIER["id"])
    page.releases.note = "Note of the version"
    asyncio.run(page.transfer.leave_import())
    assert forgotten(page) and page.releases.note == "Note of the version"
    piece(page, b"late", position=1)
    assert forgotten(page)


@pytest.mark.parametrize("draft", [False, True])
def test_closing_a_comparison_opened_from_the_import_shows_a_version_or_the_draft(page, draft):
    page.releases.select(EARLIER["id"])
    page.state.selected = MINE["id"] if draft else ""
    choose(page)
    page.releases.compare()
    # The card of the import leaves the page with this.
    asyncio.run(page.transfer.leave_import())
    assert page.releases.comparing and forgotten(page)
    page.releases.close_comparison()
    shown = "" if draft else LIVE["id"]
    assert page.releases.selected == shown
    assert draft or page.releases.revision["id"] == shown


def test_a_role_that_ends_during_the_check_shows_nothing(page):
    def refuse(sid, token):
        raise PermissionError

    def answer():
        page.authorize = refuse
        yield from (200, CHECKED)

    asyncio.run(page.transfer.open_import())
    page.put = answer()
    piece(page, TEXT.encode())
    assert page.commands == [{"file": TEXT}]
    assert page.transfer.phase == "refused" and forgotten(page) and page.releases.note == ""


def test_a_role_that_ends_during_an_upload_keeps_no_content(page):
    asyncio.run(page.transfer.open_import())

    def refuse(sid, token):
        raise PermissionError

    page.authorize = refuse
    piece(page, TEXT.encode(), last=False)
    assert page.transfer.phase == "refused" and forgotten(page) and page.commands == []
