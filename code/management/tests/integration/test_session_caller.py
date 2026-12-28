"""A simulated caller from a test: the form that opens with the text, and the way to it."""

from copy import deepcopy

import pytest

from management_app.state.callers import NEW, NEW_CALLER, CallersState
from tests.evaluation_double import CALLER, JUDGE
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_callers_state import (  # noqa: F401  (fixture)
    CARD_ID,
    GATE_ID,
    library,
    run,
)
from tests.unit.test_overview_state import EDITOR, TESTER, connect

VOICE_GATE = f"judge-{4:032x}"
MODEL_WROTE = {key: value for key, value in CALLER.items() if key != "judges"} | {
    "name": "Made-up lost keys",
    "channel": "text",
}


def hand_over(page: CallersState, **changes) -> None:
    """What Test Lab does: the text waits in the state of the page, which then opens."""
    opened = page.take_written(deepcopy(MODEL_WROTE | changes), page._owner)
    assert "/callers?caller=new" in str(opened) and MODEL_WROTE["name"] not in str(opened)


@pytest.mark.parametrize(
    ("channel", "judges"), [("text", [GATE_ID]), ("voice", [GATE_ID, VOICE_GATE])]
)
def test_the_form_opens_filled_and_only_save_stores_it(library, channel, judges):  # noqa: F811
    library.store(VOICE_GATE, JUDGE | {"gate": True, "channels": "voice"})
    page = library.page(EDITOR, link=CARD_ID)
    before = deepcopy(library.control.documents)
    hand_over(page, channel=channel)
    library.visit(page, NEW)
    assert page.draft == MODEL_WROTE | {"channel": channel, "judges": judges}
    assert page.saved == NEW_CALLER | {"judges": judges}
    assert page.written and page.dirty and not page.problems and page.version == 0

    page.score_with(GATE_ID, False)
    page.score_with(GATE_ID, True)
    assert page.draft["judges"] == judges
    assert library.control.documents == before

    library.follow(page, run(page.save()))
    assert library.stored(page.selected, 1) == MODEL_WROTE | {"channel": channel, "judges": judges}
    assert not page.written and not page.dirty and page.version == 1
    # The text is used once.
    library.visit(page, NEW)
    assert page.saved["name"] == "" and not page.written and not page.dirty


def test_without_a_judge_that_fits_the_form_asks_for_one(library):  # noqa: F811
    library.archive(GATE_ID)
    page = library.page(EDITOR)
    hand_over(page)
    library.visit(page, NEW)
    assert page.draft["judges"] == [] and list(page.problems) == ["judges"]


@pytest.mark.parametrize("link", [CARD_ID, NEW])
@pytest.mark.parametrize("answer", ["keep", "discard"])
def test_unsaved_changes_are_asked_about_first(library, link, answer):  # noqa: F811
    page = library.page(EDITOR, link=link)
    page.draft["name"] = "My own words"
    hand_over(page)
    library.visit(page, NEW)
    assert page.question == "select" and page.draft["name"] == "My own words"

    if answer == "discard":
        run(page.discard())
        library.visit(page, NEW)
        assert page.draft["name"] == MODEL_WROTE["name"] and page.written and page.dirty
        return
    library.follow(page, [page.keep()])
    assert page.draft["name"] == "My own words" and not page.written and not page.question
    # Nothing waits for a later moment.
    run(page.discard())
    library.visit(page, NEW)
    assert page.draft == page.saved and not page.written


def test_the_text_waits_while_the_callers_cant_be_read(library):  # noqa: F811
    page = library.page(EDITOR)
    hand_over(page)
    library.control.failing = True
    library.visit(page, NEW)
    assert page.status == "failed" and not page.written
    library.control.failing = False
    run(page.load())
    assert page.written and page.draft["name"] == MODEL_WROTE["name"]


@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize("who", ["another", "tester"])
def test_nobody_else_sees_the_text(library, who, opened):  # noqa: F811
    page = library.page(EDITOR)
    hand_over(page)
    if opened:
        library.visit(page, NEW)
    page._owner = page._writer = page._owner if who == "tester" else "made-up-other-key"
    if who == "tester":
        library.sid, library.token = connect(library.app, TESTER)
    library.visit(page, NEW)
    assert not page.written and MODEL_WROTE["name"] not in str((page.draft, page._written))


def test_leaving_the_form_forgets_the_text(library):  # noqa: F811
    page = library.page(EDITOR)
    hand_over(page)
    library.visit(page, NEW)
    page.leave()
    assert not page.written and not page.dirty
    assert MODEL_WROTE["name"] not in str((page.draft, page.saved, page._written))
