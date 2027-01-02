"""The Releases page's state: which revision a link selects."""

import asyncio

import pytest
import reflex as rx
from reflex.istate.data import ReflexURL, RouterData

from management_app.pages import releases
from management_app.state.releases import ReleasesState

PAGE = 20


class Releases:
    """The state over a made-up history whose highest number is live unless told otherwise."""

    def __init__(self, monkeypatch, *, total: int = 45, live: int | None = None) -> None:
        self.total, self.live = total, live or total
        self.refused: set[str] = set()
        self.origins: dict[int, str] = {}
        self.paths: list[str] = []
        self.state = ReleasesState(_reflex_internal_init=True)

        async def get(state, path):
            self.paths.append(path)
            if path in self.refused:
                raise ValueError("releases_unavailable")
            before = int(path.partition("before=")[2] or self.total + 1)
            numbers = [n for n in range(before - 1, 0, -1) if n != self.live]
            first = [] if "before" in path else [self.live]
            return {
                "revisions": [
                    {"id": f"revision-{n}", "number": n, "live": n == self.live}
                    | ({"origin": self.origins[n]} if n in self.origins else {})
                    for n in [*first, *numbers[:PAGE]]
                ],
                "next": numbers[PAGE - 1] if len(numbers) > PAGE else None,
            }

        monkeypatch.setattr(ReleasesState, "_get", get)

    def visit(self, link: str = "") -> list:
        query = f"?revision={link}" if link else ""
        self.paths.clear()
        self.state.router = RouterData(
            url=ReflexURL(f"https://console.example.invalid/releases{query}")
        )

        async def events() -> list:
            return [event async for event in self.state.load() if event is not None]

        return asyncio.run(events())


def test_without_a_link_the_live_revision_is_selected(monkeypatch):
    page = Releases(monkeypatch)
    events = page.visit()
    assert (page.state.selected, page.state.missing, len(page.paths)) == ("revision-45", "", 1)
    assert len(events) == 1


def test_the_details_say_where_an_imported_version_came_from(monkeypatch):
    page = Releases(monkeypatch)
    page.origins = {45: "From INT, R28", 44: "From INT, R28, changed"}
    page.visit()
    for number, origin in ((45, "From INT, R28"), (44, "From INT, R28, changed"), (43, None)):
        page.state.select(f"revision-{number}")
        assert page.state.revision.get("origin") == origin
    shown = str(releases._detail()) + str(releases._row(rx.Var("row").to(dict)))
    assert shown.count('["origin"]') == 4


@pytest.mark.parametrize("number, pages", [(40, 1), (13, 2)])
def test_a_link_selects_its_revision_also_on_a_later_page(monkeypatch, number, pages):
    page = Releases(monkeypatch)
    events = page.visit(str(number))
    assert page.state.selected == f"revision-{number}"
    assert page.state.revision["number"] == number
    assert (page.state.missing, len(page.paths)) == ("", pages)
    # The focus belongs to the page that opened, not to the first row of a further page.
    assert page.state.first_loaded == ""
    assert len(events) == 2, "the parameter leaves the address"


def test_a_link_to_a_revision_that_is_no_longer_live_selects_it(monkeypatch):
    page = Releases(monkeypatch, live=30)
    page.visit("44")
    assert (page.state.selected, page.state.revision["live"]) == ("revision-44", False)


@pytest.mark.parametrize(
    "link, pages, message",
    [
        ("999", 1, "R999 isn't in the list. The live revision is selected."),
        ("3", 10, "R3 isn't in the list. The live revision is selected."),
        ("0", 1, "The linked revision isn't in the list. The live revision is selected."),
        ("%3Cb%3E", 1, "The linked revision isn't in the list. The live revision is selected."),
    ],
)
def test_a_link_that_leads_nowhere_says_so_and_selects_live(monkeypatch, link, pages, message):
    page = Releases(monkeypatch, total=300)
    events = page.visit(link)
    assert (page.state.selected, page.state.missing) == ("revision-300", message)
    assert (len(page.paths), len(events), page.state.error) == (pages, 2, "")


def test_retry_after_a_failed_page_follows_the_link_again(monkeypatch):
    page = Releases(monkeypatch)
    page.refused = {"/v2/revisions?before=25"}
    assert page.visit("13") == [], "the parameter stays for the retry"
    assert (page.state.error, page.state.selected) == ("Releases unavailable", "")
    page.refused = set()
    page.visit("13")
    assert (page.state.error, page.state.selected) == ("", "revision-13")


def test_a_second_link_while_releases_is_open_replaces_the_first(monkeypatch):
    page = Releases(monkeypatch)
    page.visit("99")
    page.visit("44")
    assert (page.state.selected, page.state.missing) == ("revision-44", "")


def test_a_person_without_access_gets_no_list(monkeypatch):
    page = Releases(monkeypatch)
    page.refused = {"/v2/revisions"}
    page.visit("13")
    assert (page.state.revisions, page.state.selected) == ([], "")
    assert page.state.error == "Releases unavailable"
