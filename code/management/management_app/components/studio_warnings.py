"""The warnings bar of the v2 Agent Studio and the count of affected communities in the navigation.

The bar has one line per kind of problem in the unsaved changes.

`warnings` combines rules that already exist: the errors of `graph_view.project`, `invalid`,
`unreachable` and the empty routing description that publishing refuses. The first three kinds
block publishing. The fixes call the editor actions of the legacy page, so the server-side role
check is the same.
"""

from collections.abc import Mapping
from typing import Any, Final, TypedDict, cast

import reflex as rx
from reflex.event import EventHandler, EventSpec
from reflex.vars.object import ObjectVar
from reflex.vars.sequence import ArrayVar

from management_app.services import graph_view
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import EditorDraft
from management_app.theme import var

WARNINGS_CSS = f"""
.studio-main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; }}
.studio-main > .studio-canvas {{ flex: 1; }}
.studio-warnings {{ flex: none; max-height: 40%; overflow-y: auto; background: {var("surface")};
  border-top: 1px solid {var("warn-line")}; }}
.studio-warnings:empty {{ display: none; }}
.studio-warning {{ display: flex; flex-wrap: wrap; align-items: center; gap: {var("v-8")} 12px;
  padding: {var("v-8")} 16px; font-size: {var("fs-13")}; }}
.studio-warning + .studio-warning {{ border-top: 1px solid {var("line")}; }}
.studio-warning > svg {{ flex: none; color: {var("warn-ink")}; }}
.studio-warning > p {{ flex: 1 1 min(260px, 100% - 28px); min-width: 0; margin: 0;
  overflow-wrap: anywhere; }}
.studio-warning > div {{ display: flex; flex-wrap: wrap; gap: {var("v-8")} 8px; max-width: 100%; }}
.studio-warning .rt-Button {{ height: auto; min-height: 32px; max-width: 100%;
  box-sizing: border-box; margin: 0; padding: {var("v-4")} 12px; white-space: normal;
  overflow-wrap: anywhere; }}
"""
FOCUS_ACTION: Final = 'document.querySelector(".studio-warnings button")?.focus()'
FOCUS_CANVAS: Final = 'document.querySelector(".studio-canvas")?.focus()'


class Warned(TypedDict):
    id: str
    name: str


class Warning(TypedDict):
    kind: str
    title: str
    detail: str
    communities: list[Warned]


def _names(communities: list[Warned], word: str) -> str:
    *first, last = [community["name"] for community in communities]
    return f"{', '.join(first)} {word} {last}" if first else last


def _row(kind: str, communities: list[Warned], problem: tuple[str, str]) -> Warning:
    """A line about custom communities; `problem` is what one and what several of them have."""
    count = len(communities)
    title = f"1 community {problem[0]}." if count == 1 else f"{count} communities {problem[1]}."
    if kind == "unreachable":
        detail = f"No handover leads to {_names(communities, 'or')}."
    else:
        verb = "has" if count == 1 else "have"
        detail = f"Publishing is refused until {_names(communities, 'and')} {verb} one."
    return {"kind": kind, "title": title, "detail": detail, "communities": communities}


def warnings(graph: Mapping[str, Any]) -> list[Warning]:
    """One entry per kind of problem, the ones that block publishing first."""
    view = graph_view.project(graph)
    shown = {community["communityId"] for community in view["communities"]}
    rows: list[Warning] = []
    if view["errors"]:
        rows.append(
            {
                "kind": "missing",
                "title": " ".join(view["errors"]),
                "detail": "This blocks publishing.",
                "communities": [
                    {"id": identifier, "name": name}
                    for identifier, name, _role in graph_view.DEFAULT_COMMUNITIES
                    if identifier not in shown
                ],
            }
        )
    broken = set(graph_view.invalid(graph))
    blank = {
        row["communityId"] for row in graph["communities"] if not row["routingDescription"].strip()
    }
    no_entry = "no enabled entry agent"
    no_description = "no routing description"
    for kind, identifiers, problem in (
        ("entry", broken, ("has " + no_entry, "have " + no_entry)),
        ("description", blank, ("has " + no_description, "have " + no_description)),
        # An unusable entry agent also makes a community unreachable; its own line says so.
        ("unreachable", set(graph_view.unreachable(graph)) - broken, ("can't be reached",) * 2),
    ):
        communities: list[Warned] = [
            {"id": row["communityId"], "name": row["name"].strip() or "Unnamed community"}
            for row in graph["communities"]
            if row["communityId"] in identifiers
        ]
        if communities:
            rows.append(_row(kind, communities, problem))
    return rows


def affected(graph: Mapping[str, Any]) -> int:
    """The number of communities with at least one warning."""
    return len({community["id"] for row in warnings(graph) for community in row["communities"]})


class StudioWarningState(Editor):
    """The warnings of the unsaved changes; the legacy console never imports this module."""

    @rx.var(cache=False)
    def warning_rows(self) -> list[Warning]:
        if not self.authorized or self._draft is None:
            return []
        return warnings(self._draft.graph)

    @rx.event
    def fix(self, action: str, identifiers: list[str]) -> EventSpec | None:
        """Route or disable the named communities that still can't be reached."""
        try:
            graph = self._editing().graph
        except ValueError:
            self.error = "Community change unavailable"
            return None
        for row in warnings(graph):
            if row["kind"] != "unreachable":
                continue
            for community in row["communities"]:
                if community["id"] not in identifiers:
                    continue
                if action == "route":
                    cast(EventHandler, Editor.set_routable).fn(self, community["id"], True)
                elif action == "disable":
                    cast(EventHandler, Editor.set_community_enabled).fn(
                        self, community["id"], False
                    )
        # The used button is gone with its line; keep the keyboard focus on the page.
        remaining = any(row["kind"] != "missing" for row in warnings(graph))
        return rx.call_script(FOCUS_ACTION if remaining else FOCUS_CANVAS)


def _open(community: ObjectVar[dict[str, str]]) -> rx.Component:
    return cast(
        rx.Component,
        rx.button(
            "Open " + community["name"].to(str),
            variant="outline",
            on_click=cast(EventHandler, Editor.open_community)(community["id"]),
        ),
    )


def _line(row: ObjectVar[dict[str, Any]]) -> rx.Component:
    communities = row["communities"].to(list[dict[str, str]])
    names = cast(
        ArrayVar[list[str]], communities.foreach(lambda community: community["name"].to(str))
    ).join(", ")
    identifiers = communities.foreach(lambda community: community["id"].to(str))
    fix = cast(EventHandler, StudioWarningState.fix)
    disable = rx.match(communities.length(), (1, "Disable"), (2, "Disable both"), "Disable all")
    return cast(
        rx.Component,
        rx.el.div(
            rx.icon("triangle-alert", size=16, aria_hidden=True),
            rx.el.p(rx.el.strong(row["title"].to(str)), " ", row["detail"].to(str)),
            rx.match(
                row["kind"],
                ("missing", rx.fragment()),
                (
                    "unreachable",
                    rx.el.div(
                        rx.button(
                            "Add handover from Routing",
                            aria_label="Add handover from Routing to " + names,
                            variant="outline",
                            on_click=fix("route", identifiers),
                        ),
                        rx.button(
                            disable,
                            aria_label=disable.to(str) + ": " + names,
                            variant="ghost",
                            on_click=fix("disable", identifiers),
                        ),
                    ),
                ),
                rx.el.div(rx.foreach(communities, _open)),
            ),
            key=row["kind"].to(str),
            class_name="studio-warning",
        ),
    )


def warnings_bar() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.foreach(StudioWarningState.warning_rows, _line),
            class_name="studio-warnings",
            data_testid="studio-warnings",
        ),
    )


def warnings_announcer() -> rx.Component:
    """The text of the bar for screen readers.

    The empty bar is hidden, and a hidden live region doesn't announce its first text. This one
    is always in the page.
    """
    return cast(
        rx.Component,
        rx.el.div(
            rx.foreach(
                StudioWarningState.warning_rows,
                lambda row: rx.el.p(
                    row["title"].to(str), " ", row["detail"].to(str), key=row["kind"].to(str)
                ),
            ),
            aria_live="polite",
            class_name="allegro-sr-only",
            data_testid="studio-warnings-announcer",
        ),
    )


class StudioCountState(Editor):
    """The count in the navigation: the unsaved changes, or else the live revision."""

    live_count: int = 0
    _read_generation: int = 0

    @rx.var(cache=False)
    def affected_count(self) -> int:
        if self.authorized and self._draft and self.dirty:
            return affected(self._draft.graph)
        return self.live_count

    @rx.event(background=True)
    async def read(self) -> None:
        """Read the live revision in the background; a failure only removes the number."""
        read_generation: int | None = None
        try:
            async with self:
                self._read_generation += 1
                read_generation = self._read_generation
                services = self._services()
                session = self.router.session
                sid, token = session.session_id, session.client_token
            response = await services.request(sid, token, "GET", path="/v2/configuration")
            if response.status_code != 200:
                raise ValueError("configuration_unavailable")
            count = affected(EditorDraft.from_revision(response.json(), "").graph)
        except Exception:
            count = 0
        async with self:
            if self._read_generation == read_generation:
                self.live_count = count


@rx.memo
def studio_count_reader() -> rx.Component:
    """Start the read when the access gate mounts this, not on route load."""
    return cast(rx.Component, rx.fragment(on_mount=StudioCountState.read))


def live_count_reader(page: str) -> rx.Component:
    """Read once per visit; Agent Studio waits for its load and reads each new revision."""
    if page != "studio":
        return cast(rx.Component, studio_count_reader())
    revision = cast(rx.Var[int], StudioCountState.loaded_revision)
    loaded = (StudioCountState.loaded_revision > 0) | (StudioCountState.error != "")
    return cast(rx.Component, rx.cond(loaded, studio_count_reader(key=revision.to(str))))
