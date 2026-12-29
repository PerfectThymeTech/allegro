"""Import of text cases: what the file check finds, and what the page's state does with it."""

import asyncio
import base64
import copy
import json
import logging
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused, new_item_id
from management_app.reflex_security import SecureEventNamespace
from management_app.services import evaluation_import as module
from management_app.services.evaluation_import import TEMPLATE, FileRefused, examine, read_lines
from management_app.state import datasets as page_state
from management_app.state import datasets_import as import_state
from tests.evaluation_double import DATASET, PRIVATE
from tests.integration.test_live_composition import (  # noqa: F401  (fixture)
    reflex_environment,
)
from tests.unit.test_datasets_state import COLLEAGUE, Page
from tests.unit.test_overview_state import EDITOR, TESTER

MARK = "Zebra-text"
CASE = {
    "name": "First",
    "scenario": "cards",
    "channel": "text",
    "turns": [f"{MARK} hello."],
    "expectedOutcome": "A greeting",
    "expectedAgent": None,
}
LARGE = ["x" * 4_000] * 45


def line(**values) -> str:
    return json.dumps(CASE | values)


def lines(*values: str, end: str = "\n") -> bytes:
    return end.join(values).encode()


@pytest.fixture
def page(monkeypatch, validator):
    return Page(monkeypatch, validator.detector)


@pytest.fixture
def checked(page):
    """Check a file against a dataset with one case, or with these cases."""

    def run(data: bytes, cases=None) -> module.Result:
        dataset = copy.deepcopy(DATASET)
        if cases is not None:
            dataset["cases"] = cases
        check = partial(
            page.service.check, COLLEAGUE, "dataset", new_item_id("dataset"), expected_version=1
        )
        return examine(read_lines(data), dataset, check, str)

    return run


def found(result: module.Result) -> dict[int, dict[str, str]]:
    return {problem.line: dict(problem.reasons) for problem in result.problems}


@pytest.mark.parametrize("end", ["\n", "\r\n"])
def test_each_bad_line_is_named_and_the_others_stay_ready(checked, end):
    result = checked(
        lines(
            "\ufeff" + line(),
            "",
            '{"name": "' + MARK,
            line().replace("null", "NaN"),
            "[" * 100_000,
            line(name="Long", turns=[MARK * 1_000]),
            line().replace("{", '{"name": "Twice", ', 1),
            line(name="Field", **{MARK: "x"}),
            line(name="Secret", expectedOutcome="AccountKey=" + "a1B2" * 21 + "ab=="),
            line(name="", channel="fax"),
            line(name="Last"),
            line(name="Spoken", channel="voice", clip={"id": MARK}),
            line(name="Variant", variant=True),
            end=end,
        )
    )
    assert found(result) == {
        3: {"": "unreadable"},
        4: {"": "unreadable"},
        5: {"": "unreadable"},
        6: {"turns.0": "too_long"},
        7: {"": "repeated"},
        8: {"": "unknown"},
        9: {"expectedOutcome": "secret"},
        10: {"name": "too_short", "channel": "not_allowed"},
        12: {"": "unknown"},
        13: {"": "unknown"},
    }
    assert [case["name"] for case in result.content["cases"][-2:]] == ["First", "Last"]
    assert MARK not in repr(result)


def test_every_bad_turn_of_a_line_is_named_once(checked):
    secret = "AccountKey=" + "a1B2" * 21 + "ab=="  # pragma: allowlist secret
    result = checked(
        lines(
            line(turns=["Fine.", MARK * 1_000, "Fine.", " "]),
            line(turns=["", "Fine.", "Fine.", secret], channel="fax"),
            line(turns=["Fine.", 7, secret + "x" * 4_096]),
            line(turns=[""] * 51),
        )
    )
    assert found(result) == {
        1: {"turns.1": "too_long", "turns.3": "too_short"},
        2: {"channel": "not_allowed", "turns.0": "too_short", "turns.3": "secret"},
        3: {"turns.1": "invalid", "turns.2": "too_long"},
        4: {"turns": "too_long"},
    }


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"\xff\xfe{", "not_utf8"),
        (b" " * 1_000_001, "too_large"),
        (b"{}\n" * 201, "too_many"),
    ],
)
def test_a_file_that_breaks_a_limit_is_refused(data, code):
    with pytest.raises(FileRefused) as refused:
        read_lines(data)
    assert refused.value.code == code


def test_a_name_is_used_once_in_any_spelling(checked):
    existing = DATASET["cases"][0]["name"]
    result = checked(
        lines(
            line(name=f" {existing.upper()} "),
            line(name="Bad", channel="fax"),
            line(name="BAD"),
            line(name=" bad "),
        )
    )
    assert [(p.line, dict(p.reasons), p.same_as) for p in result.problems] == [
        (1, {"name": "duplicate"}, 0),
        (2, {"channel": "not_allowed"}, 0),
        (4, {"name": "duplicate"}, 3),
    ]
    assert result.ready == 1


@pytest.mark.parametrize(
    ("before", "values", "fitting"),
    [(198, {}, 2), (200, {}, 0), (3, {"turns": LARGE}, 2)],
)
def test_a_dataset_without_room_gets_no_case_and_the_number_that_fits_is_right(
    checked, before, values, fitting
):
    cases = [CASE | values | {"name": f"Old {number}"} for number in range(before)]
    result = checked(lines(*(line(name=f"New {n}", **values) for n in range(4))), cases)
    assert (result.ready, result.fitting, result.content) == (4, fitting, {})


async def send(page, data: bytes, file: int = 1, size: int = import_state.PIECE_BYTES) -> None:
    pieces = [data[at : at + size] for at in range(0, len(data), size)] or [b""]
    for position, piece in enumerate(pieces):
        text, last = base64.b64encode(piece).decode(), position == len(pieces) - 1
        await page.run(page.state.receive_import(file, position, last, text))


async def opened(page, *roles: str):
    state = await page.open(*(roles or (EDITOR,)))
    await page.run(state.open_import())
    return state


def test_one_piece_fits_into_a_message_of_the_connection():
    assert import_state.PIECE_CHARACTERS == len(base64.b64encode(bytes(import_state.PIECE_BYTES)))
    assert import_state.PIECE_CHARACTERS + 10_000 < 1_000_000


def test_only_an_editors_pieces_are_decoded(page, monkeypatch):
    decoded = []
    decode = base64.b64decode

    def watched(piece, **options):
        decoded.append(piece)
        return decode(piece, **options)

    monkeypatch.setattr(import_state.base64, "b64decode", watched)
    piece = base64.b64encode(line().encode()).decode()

    async def scenario():
        await page.store("Saved")
        # A dialog that was never open: the import isn't offered to a tester.
        state = await opened(page, TESTER)
        assert state.dialog == ""
        await page.run(state.receive_import(1, 0, True, piece))

        # The role is lost while the dialog is open.
        state = await opened(page)
        page.visit(TESTER)
        await page.run(state.receive_import(1, 0, True, piece))
        assert state.import_error == page_state.REFUSALS["forbidden"] and not state.can_create

        state = await opened(page)
        page.app.overview_services.guard.disconnect(state.router.session.session_id)
        await page.run(state.receive_import(1, 0, True, piece))
        assert state.dialog == "" and state.error == page_state.NO_ACCESS

        state = await opened(page)
        too_long = "A" * (import_state.PIECE_CHARACTERS + 4)
        await page.run(state.receive_import(1, 0, True, too_long))
        assert state.import_error == import_state.FILES["too_large"]

        service = page.app.evaluation
        del page.app.evaluation
        await page.run(state.receive_import(1, 0, True, piece))
        assert state.import_error == import_state.FILES["unread"]
        page.app.evaluation = service
        assert not decoded

        await page.run(state.receive_import(1, 0, True, piece))
        assert state.import_ready == 1 and decoded == [piece]

    asyncio.run(scenario())


def test_the_pieces_of_a_file_are_put_together_in_order(page):
    data = lines(*(line(name=f"Case {number}") for number in range(9)))

    async def scenario():
        await page.store("Saved")
        state = await opened(page)
        half = base64.b64encode(data[:300]).decode()
        await page.run(state.receive_import(1, 0, False, half))
        # A lost piece, then the same position again, and a piece of another file.
        await page.run(state.receive_import(1, 2, True, half))
        await page.run(state.receive_import(2, 1, True, half))
        assert state.import_checking and not state.import_status
        # The file is chosen again; the rest of the earlier one no longer counts.
        await send(page, data, file=2, size=300)
        await page.run(state.receive_import(1, 1, True, half))
        assert state.import_status == "9 cases are ready." and not state.import_checking

        # More than 1 MB in total stops before the last piece is decoded.
        await send(page, b" " * 1_000_001, file=3)
        assert state.import_error == import_state.FILES["too_large"] and not state.import_ready
        await page.run(state.save(state.import_result))
        assert state.dialog == "import"

    asyncio.run(scenario())


def test_an_empty_file_and_one_without_good_cases_say_so(page):
    async def scenario():
        await page.store("Saved")
        state = await opened(page)
        await send(page, b"")
        assert state.import_status == "This file has no cases."
        await send(page, lines(line(channel="fax", turns=["Hi.", ""])), file=2)
        assert state.import_status == "No case in this file is ready."
        [problem] = state.import_problems
        assert problem["line"] == "Line 1"
        assert "Channel: This value isn't allowed." in problem["text"]
        assert "Turn 2: Fill this in." in problem["text"]
        await send(page, b"\xff", file=3)
        assert state.import_error == import_state.FILES["not_utf8"] and not state.import_problems

    asyncio.run(scenario())


def test_fifty_cases_add_one_version_that_a_message_names(page):
    async def scenario():
        dataset = await page.store("Saved", scenarios=["Lost cards"])
        state = await opened(page)
        names = [f"Case {number}" for number in range(50)]
        await send(page, lines(*(line(name=name, scenario="lost CARDS") for name in names)))
        assert state.import_label == "Import 50 cases" and await page.versions(dataset) == 1
        await page.run(state.save(state.import_result))
        assert state.dialog == "" and state.result == "Version 2 is saved."
        assert await page.versions(dataset) == 2
        assert (await page.saved(dataset))[1:] == names
        assert set(await page.scenarios(dataset)) == {"Lost cards"}

    asyncio.run(scenario())


def test_another_dataset_is_checked_again_in_its_latest_version(page):
    async def scenario():
        chats = await page.store("Chats", "chats")
        await page.colleague_saves(chats)
        synthetic = await page.store("Synthetic", scenarios=["cards", "loans"])
        state = await page.open(EDITOR, linked=synthetic)
        await page.run(state.choose_source("synthetic"))
        await page.run(state.open_case_form())
        await page.fill_case("Second version")
        await page.run(state.save())
        await page.run(state.open_versions())
        await page.run(state.open_version("1"))
        assert state.older

        await page.run(state.open_import())
        assert state.import_dataset == synthetic
        assert {row["id"] for row in state.import_choices} == {chats, synthetic}
        await send(page, lines(line(name="Colleague's case"), line(name="second VERSION")))
        assert [problem["line"] for problem in state.import_problems] == ["Line 2"]
        await page.run(state.choose_import_dataset(chats))
        assert [problem["line"] for problem in state.import_problems] == ["Line 1"]
        await page.run(state.save(state.import_result))
        assert state.selected == chats and state.source == "all"
        assert await page.saved(chats) == ["Colleague's case", "Lost card", "second VERSION"]
        assert await page.versions(synthetic) == 2

    asyncio.run(scenario())


def test_an_unknown_agent_is_a_warning(page):
    data = lines(
        line(), line(name="Known", expectedAgent="Card"), line(name="X", expectedAgent="Y")
    )

    async def scenario():
        await page.store("Saved")
        page.live("Card")
        state = await opened(page)
        await send(page, data)
        assert state.import_ready == 3
        assert state.import_warnings == ["Line 3: the expected agent isn't in the live revision."]

        async def failing():
            raise RuntimeError(PRIVATE)

        page.replace_live(failing)
        await send(page, data, file=2)
        assert state.import_ready == 3
        [warning] = state.import_warnings
        assert "weren't checked" in warning

    asyncio.run(scenario())


def test_a_conflict_saves_nothing_and_checks_the_kept_file_again(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line(), line(name="Colleague's case")))
        assert state.import_ready == 2
        await page.colleague_saves(dataset)
        await page.run(state.save(state.import_result))
        assert state.dialog == "import" and "Nothing was saved" in state.notice
        assert await page.versions(dataset) == 2
        assert state.import_ready == 1 and len(state.import_problems) == 1
        await page.run(state.save(state.import_result))
        assert state.result == "Version 3 is saved."
        assert (await page.saved(dataset))[-1] == "First"

    asyncio.run(scenario())


def test_a_second_click_cant_confirm_the_result_after_a_conflict(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line()))
        drawn = state.import_result
        await page.colleague_saves(dataset)
        await page.run(state.save(drawn))
        assert state.import_ready == 1
        await page.run(state.save(drawn))
        assert state.dialog == "import" and "Nothing was saved" in state.notice
        assert await page.versions(dataset) == 2

    asyncio.run(scenario())


def test_a_click_on_an_earlier_result_cant_confirm_another_file(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line()))
        drawn = state.import_result
        await send(page, lines(line(name="Another")), file=2)
        assert state.import_ready == 1
        await page.run(state.save(drawn))
        assert state.dialog == "import" and await page.versions(dataset) == 1

    asyncio.run(scenario())


def test_a_dataset_that_cant_be_read_is_checked_again_on_request(page):
    async def scenario():
        await page.store("Saved")
        state = await opened(page)
        page.control.failing = True
        await send(page, lines(line()))
        assert state.import_error and state.import_retry and not state.import_checking
        page.control.failing = False
        await page.run(state.check_import_again())
        assert state.import_ready == 1 and not state.import_error

    asyncio.run(scenario())


@pytest.mark.parametrize("arrives", [True, False])
def test_an_unclear_import_can_be_repeated_without_adding_two_versions(page, arrives):
    async def scenario():
        dataset = await page.store("Saved")
        other = await page.store("Other")
        state = await page.open(EDITOR, linked=dataset)
        await page.run(state.open_import())
        await send(page, lines(line()))
        page.lose_answers(arrives=arrives)
        await page.run(state.save(state.import_result))
        assert state.unclear and state.import_label == "Try again"
        # The next try has to send the same cases, or it couldn't be recognized.
        await send(page, lines(line(name="Changed")), file=2)
        await page.run(state.choose_import_dataset(other))
        assert state.import_dataset == dataset
        page.control.failing = False
        await page.run(state.save(state.import_result))
        assert state.dialog == "" and state.result == "Version 2 is saved."
        assert await page.versions(dataset) == 2 and (await page.saved(dataset))[1:] == ["First"]

    asyncio.run(scenario())


def test_an_import_by_someone_who_lost_the_role_saves_nothing(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line()))
        page.visit(TESTER)
        await page.run(state.save(state.import_result))
        assert page_state.REFUSALS["forbidden"] in state.notice and not state.can_create
        assert await page.versions(dataset) == 1

    asyncio.run(scenario())


def test_closing_drops_the_cases(page):
    async def scenario():
        await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line(), "{"))
        await page.run(state.close_dialog())
        await page.run(state.open_import())
        assert state._import_lines is None and not state._import_content
        assert not state.import_problems and not state.import_ready

    asyncio.run(scenario())


def test_no_text_of_a_file_is_logged(page, caplog):
    async def scenario():
        caplog.set_level(logging.DEBUG)
        await page.store("Saved")
        state = await opened(page)
        await send(page, lines(line(), "{" + MARK, line(name=MARK, channel="fax")))
        page.control.failing = True
        await page.run(state.save(state.import_result))
        piece = base64.b64encode(MARK.encode()).decode()
        name = f"{type(state).get_full_name()}.receive_import"
        good = {"file": 1, "position": 0, "last": True, "piece": piece}
        app = SimpleNamespace(_registration_context=RegistrationContext.ensure_context())
        guard = SecureEventNamespace(
            delegate=SimpleNamespace(namespace="/_event", app=app), guard=Mock(), telemetry=Mock()
        )
        assert guard.known_event({"name": name, "payload": good})
        for payload in (good | {"file": piece}, good | {"piece": [piece]}, good | {"more": piece}):
            assert not guard.known_event({"name": name, "payload": payload})
        assert MARK not in caplog.text and piece not in caplog.text

    asyncio.run(scenario())


def test_a_refusal_that_isnt_about_the_case_isnt_a_line_problem(page):
    def forbidden(_content):
        raise EvaluationRefused("forbidden")

    with pytest.raises(EvaluationRefused):
        examine(read_lines(lines(line())), DATASET, forbidden, str)


def test_the_template_is_ready_for_an_empty_dataset(checked):
    data = TEMPLATE.encode()
    assert [len(line.case["turns"]) for line in read_lines(data)] == [1, 2]
    result = checked(data, cases=[])
    assert (result.ready, result.fitting, result.problems) == (2, 2, ())
