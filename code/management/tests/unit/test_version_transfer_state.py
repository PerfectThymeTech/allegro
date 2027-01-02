"""Export on Releases: one click gives one file, and every refusal says why there is none."""

import asyncio
import json

import pytest
import reflex as rx

from management_app.pages.releases import releases_content
from management_app.state.version_transfer import EXPORT_ERRORS, VersionTransferState
from tests.unit.test_draft_review_state import EARLIER, LIVE, Page, drain

EXPORT = "/draft/v1/export?revision=" + LIVE["id"]
FILE = {"name": "allegro-int-r3.json", "file": '{\n  "formatVersion": 1\n}\n'}


@pytest.fixture
def page(monkeypatch):
    found = Page(monkeypatch)
    states = {type(found.releases): found.releases, type(found.state): found.state}

    async def get_state(state, owner):
        return states[owner]

    monkeypatch.setattr(VersionTransferState, "get_state", get_state)
    found.transfer = VersionTransferState(_reflex_internal_init=True)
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
