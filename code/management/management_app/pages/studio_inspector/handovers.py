"""The Handovers tab: where the selected agent can hand over to, and why.

`services/handover_rows.py` decides the rows. Changes run the actions of the configuration editor,
so the rules, their messages and the server-side role check are those of the legacy page.
"""

import copy
from typing import Any, Final, cast

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import chip
from management_app.components.display import list_row, row_group
from management_app.components.icons import icon_tile
from management_app.components.states import inline_notice
from management_app.components.studio_menu import MAX_LINKS
from management_app.services.handover_rows import handover_rows
from management_app.state.configuration_editor import ConfigurationEditorState as Editor
from management_app.state.editor_draft import Document
from management_app.theme import var

# For each kind of row that is an edge of the graph: its list, its ID and its two ends.
_EDGES: Final = {
    "peer": ("relationships", "relationshipId", "sourceAgentId", "targetAgentId"),
    "direct": (
        "communityConnections",
        "connectionId",
        "sourceCommunityId",
        "targetCommunityId",
    ),
}

_ACTION: Final = {
    "width": "100%",
    "min_height": "32px",
    "padding": f"{var('v-8')} {var('sp-8')}",
    "border_radius": var("r-10"),
    "background": "none",
    "color": var("fg"),
    "cursor": "pointer",
    "font_size": var("fs-13"),
    "text_align": "start",
    "overflow_wrap": "anywhere",
    "&:hover": {"background": var("hover")},
}

# Moves the focus to the row at `place` whenever `moves` counts a change on.
HANDOVERS_CODE = """
function CallerHandovers({source, moves, place, onSource, children}) {
    const root = useRef(null), before = useRef(moves);
    useEffect(() => { onSource(); }, [source]);
    useEffect(() => {
        const row = moves !== before.current && root.current.querySelectorAll("li")[place];
        before.current = moves;
        if (row) { row.tabIndex = -1; row.focus(); }
    }, [moves]);
    return createElement("div", {ref: root}, children);
}
"""


class _Handovers(rx.Component):
    tag = "CallerHandovers"
    source: rx.Var[str]
    moves: rx.Var[int]
    place: rx.Var[int]
    on_source: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag=symbol) for symbol in ("createElement", "useEffect", "useRef")]
        }

    def add_custom_code(self) -> list[str]:
        return [HANDOVERS_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_source": lambda: []}


def _detail(row: Document) -> str:
    entry = " · entry agent " + row["entry"] if row["entry"] else ""
    return str(row["reason"]) + entry + ("" if row["removable"] else " · can't be removed")


class HandoversState(Editor):
    """The rows of the selected agent; the legacy console never imports this module."""

    adding: bool = False
    needle: str = ""
    # Count of accepted changes, the row that takes the focus after the last one, and its text.
    moves: int = 0
    place: int = 0
    said: str = ""
    _refused: tuple[str, int, str] = ("", 0, "")
    # Removed edges by kind and ends, and the order all known edges had, so that adding a target
    # again leads back to the same draft.
    _removed: dict[tuple[str, str, str], Document] = {}
    _order: dict[str, list[str]] = {}

    def _rows(self) -> list[Document]:
        if not self.authorized or self._draft is None:
            return []
        return handover_rows(self._draft.graph, self.selected_agent_id)

    @rx.var(cache=False)
    def handovers(self) -> list[Document]:
        return [
            {
                "key": row["kind"] + (row["itemId"] or row["agentId"]),
                "kind": row["kind"],
                "id": row["itemId"],
                "name": row["name"],
                "symbol": "agent"
                if row["kind"] == "peer"
                else ("community" if row["removable"] else "fixed"),
                "detail": _detail(row),
                "blocked": row["blocked"][:1].lower() + row["blocked"][1:],
                "warning": self._warning(row),
            }
            for row in self._rows()
        ]

    def _source(self) -> Document:
        """The selected agent, or nothing for an agent whose handovers are all fixed."""
        if not self.authorized or self._draft is None:
            return {}
        return next(
            (
                agent
                for agent in self._draft.graph["agents"]
                if agent["agentId"] == self.selected_agent_id
                and agent["role"] in ("ordinary", "routing")
            ),
            {},
        )

    def _warning(self, row: Document) -> str:
        """What removing a row takes away beyond the selected agent; then a dialog asks first."""
        if row["kind"] == "peer" or not row["removable"] or self._draft is None:
            return ""
        if row["kind"] == "routing":
            return f"Routing no longer leads callers of any agent to {row['name']}."
        own = self._source()["communityId"]
        names = {item["communityId"]: item["name"] for item in self._draft.graph["communities"]}
        return f"Every agent of {names[own] or own} loses this handover."

    def _offer(self, targets: list[Document]) -> list[dict[str, str]]:
        needle = self.needle.strip().casefold()
        return sorted(
            (
                {
                    "id": target["id"],
                    "name": target["name"],
                    "note": "" if target["enabled"] else "Disabled, not offered to callers",
                }
                for target in targets
                if needle in target["name"].casefold()
            ),
            key=lambda row: (row["name"].casefold(), row["id"]),
        )

    @rx.var(cache=False)
    def can_add(self) -> bool:
        return bool(self._source())

    @rx.var(cache=False)
    def colleagues(self) -> list[dict[str, str]]:
        """Agents of the same community without a handover from the selected agent."""
        if self._source().get("role") != "ordinary" or self._draft is None:
            return []
        enabled = {agent["agentId"]: agent["enabled"] for agent in self._draft.graph["agents"]}
        return self._offer(
            [row | {"enabled": enabled[row["id"]]} for row in self.relationship_destinations]
        )

    @rx.var(cache=False)
    def other_communities(self) -> list[dict[str, str]]:
        """Custom communities that the agent's community, or Routing, doesn't lead to yet."""
        source = self._source()
        if not source or self._draft is None:
            return []
        known = {row["communityId"] for row in self._rows() if row["kind"] != "peer"}
        return self._offer(
            [
                {
                    "id": item["communityId"],
                    "name": item["name"] or item["communityId"],
                    "enabled": item["enabled"],
                }
                for item in self._draft.graph["communities"]
                if item["communityId"] not in known | {source["communityId"]}
            ]
        )

    @rx.var(cache=False)
    def reach(self) -> str:
        """What Routing's list doesn't show, or an empty text for every other agent."""
        if self._source().get("role") != "routing":
            return ""
        return (
            "Routing can hand over to any enabled agent of these communities, even without a link. "
            "If no other agent fits better, the entry agent gets the request."
        )

    @rx.var(cache=False)
    def communities_note(self) -> str:
        if self._source().get("role") == "routing":
            return "Routing can lead callers of every agent to it."
        return "The connection applies to every agent of this agent's community."

    @rx.var(cache=False)
    def unmatched(self) -> str:
        """Why the list offers nothing, or an empty text."""
        if self.colleagues or self.other_communities:
            return ""
        return "No target matches this filter." if self.needle.strip() else "No target is left."

    @rx.var(cache=False)
    def limit(self) -> str:
        """Why no handover can be added, or an empty text. Routing's communities don't count."""
        if self._source().get("role") != "ordinary" or self._draft is None:
            return ""
        graph = self._draft.graph
        if len(graph["relationships"]) + len(graph["communityConnections"]) < MAX_LINKS:
            return ""
        return f"The limit of {MAX_LINKS} handovers and connections is reached."

    @rx.var(cache=False)
    def refusal(self) -> str:
        """The message of a refused change, until another selection or change."""
        agent, generation, message = self._refused
        current = agent == self.selected_agent_id and generation == self.generation
        return message if current else ""

    def _refuse_change(self, message: str) -> None:
        self._refused = (self.selected_agent_id, self.generation, message)
        self.adding = False

    def _attempt(self, action: Any, *arguments: Any) -> bool:
        """Run an action of the editor; an accepted one moves the generation of the draft on."""
        generation, shown = self.generation, self.error
        self.error = ""
        try:
            cast(EventHandler, action).fn(self, *arguments)
            message = self.error
        finally:
            if self.generation == generation:
                self.error = shown
        if self.generation == generation:
            self._refuse_change(message)
            return False
        return True

    def _moved(self, place: int, said: str) -> None:
        self.adding, self.said = False, said
        self.place, self.moves = place, self.moves + 1

    def _restore(self, kind: str, source: str, target: str) -> None:
        """Put a removed edge back in its place, instead of the new one that was just added."""
        removed = self._removed.get((kind, source, target))
        if removed is None or self._draft is None:
            return
        collection, key = _EDGES[kind][:2]
        edges = self._draft.graph[collection]
        if any(edge[key] == removed[key] for edge in edges):
            return
        edges.pop()
        order = self._order[collection]
        later = set(order[order.index(removed[key]) + 1 :])
        place = next((at for at, edge in enumerate(edges) if edge[key] in later), len(edges))
        edges.insert(place, copy.deepcopy(removed))

    @rx.event
    def reset_messages(self) -> None:
        self.adding, self.needle, self.said, self._refused = False, "", "", ("", 0, "")

    @rx.event
    def set_open(self, value: bool) -> None:
        self.adding, self.needle = value and self.can_add and not self.limit, ""
        self.said = ""

    @rx.event
    def search(self, value: str) -> None:
        self.needle = value[:128]

    @rx.event
    def add(self, kind: str, identifier: str) -> None:
        if self.limit:
            self._refuse_change(self.limit)
            return
        if kind == "peer":
            source, end = self.selected_agent_id, "agentId"
            accepted = self._attempt(Editor.add_relationship, {"target": identifier})
        else:
            # The community of the agent, whichever community is selected.
            agent, end = self._source(), "communityId"
            kind, source = "direct", agent.get("communityId") or ""
            if agent.get("role") == "routing":
                kind, source = "routing", "default-routing"
                self._editing()
                # The editor writes this setting again, but refuses a second edge itself.
                if any(row["communityId"] == identifier for row in self._rows()):
                    self._refuse_change("This handover is already in the draft.")
                    return
            accepted = self._attempt(Editor.link, "c-" + source, "c-" + identifier)
        if not accepted:
            return
        self._restore(kind, source, identifier)
        rows = self._rows()
        place = next(
            at for at, row in enumerate(rows) if (row["kind"], row[end]) == (kind, identifier)
        )
        self._moved(place, "Added a handover to " + rows[place]["name"] + ".")

    @rx.event
    def remove(self, kind: str, identifier: str) -> None:
        rows = self._rows()
        # A handover to a colleague and a connection to a community can have the same ID.
        place = next(
            (
                at
                for at, row in enumerate(rows)
                if (row["kind"], row["itemId"]) == (kind, identifier)
            ),
            None,
        )
        if not identifier or place is None or self._draft is None:
            self._refuse_change("This handover is no longer in the draft.")
            return
        row, said = rows[place], "Removed the handover to " + rows[place]["name"] + "."
        if row["kind"] == "routing":
            if self._attempt(Editor.set_routable, identifier, False):
                self._moved(place, said)
            return
        collection, key, source, target = _EDGES[row["kind"]]
        edges = self._draft.graph[collection]
        edge = copy.deepcopy(next(edge for edge in edges if edge[key] == identifier))
        known = self._order.get(collection, [])
        order = known + [edge[key] for edge in edges if edge[key] not in known]
        peer = row["kind"] == "peer"
        if not self._attempt(
            Editor.delete_relationship if peer else Editor.delete_community_connection, identifier
        ):
            return
        self._removed = self._removed | {(row["kind"], edge[source], edge[target]): edge}
        self._order = self._order | {collection: order}
        self._moved(place, said)

    @rx.var(cache=False)
    def closed(self) -> str:
        """Why callers are offered none of the rows; only then not even Goodbye is offered."""
        rows = self._rows()
        if not rows or rows[-1]["kind"] != "lifecycle" or not rows[-1]["blocked"]:
            return ""
        return f"None of these handovers is offered to callers. {rows[-1]['blocked']}."


def _remove_button(row: ObjectVar[dict[str, Any]]) -> rx.Component:
    """The bin of a row, with a dialog first when more than this agent loses the handover."""
    label = "Remove handover to " + row["name"].to(str)
    remove = cast(EventHandler, HandoversState.remove)(row["kind"].to(str), row["id"].to(str))

    def bin_button(**options: Any) -> rx.Component:
        return cast(
            rx.Component,
            rx.icon_button(
                rx.icon("trash-2", size=16),
                aria_label=label,
                title=label,
                variant="ghost",
                color_scheme="red",
                **options,
            ),
        )

    return cast(
        rx.Component,
        rx.cond(
            row["warning"].to(str) != "",
            rx.alert_dialog.root(
                rx.alert_dialog.trigger(bin_button()),
                rx.alert_dialog.content(
                    rx.alert_dialog.title(label + "?"),
                    rx.alert_dialog.description(row["warning"].to(str)),
                    rx.flex(
                        rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                        rx.alert_dialog.action(
                            rx.button("Remove handover", color_scheme="red", on_click=remove)
                        ),
                        justify="end",
                        gap=f"{var('v-10')} 10px",
                        margin_top=var("v-20"),
                    ),
                ),
            ),
            bin_button(on_click=remove),
        ),
    )


def _row(row: ObjectVar[dict[str, Any]]) -> rx.Component:
    name, blocked = row["name"].to(str), row["blocked"].to(str)
    # Wraps, so that the narrow panel never cuts off a reason.
    detail = cast(
        rx.Component,
        rx.el.span(
            row["detail"].to(str),
            rx.cond(
                blocked != "",
                rx.el.span(
                    "Not offered to callers: " + blocked, display="block", color=var("warn-ink")
                ),
            ),
            white_space="normal",
            overflow_wrap="anywhere",
        ),
    )
    locked = chip("Locked", size="sm", icon="i-lock")
    # The entry agent of the own community has the symbol of an agent and no ID to remove.
    right = rx.cond(row["id"].to(str) != "", _remove_button(row), locked)
    return cast(
        rx.Component,
        rx.fragment(
            rx.match(
                row["symbol"].to(str),
                ("agent", list_row("i-bot", name, detail, tone="agent", right=right)),
                ("community", list_row("i-layers", name, detail, right=_remove_button(row))),
                list_row("i-handover", name, detail, right=locked),
            ),
            key=row["key"].to(str),
        ),
    )


def _target(kind: str, row: ObjectVar[dict[str, str]]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.li(
            rx.el.button(
                row["name"].to(str),
                rx.cond(
                    row["note"].to(str) != "",
                    rx.el.span(row["note"].to(str), color=var("fg-muted"), font_size=var("fs-12")),
                ),
                type="button",
                style={**_ACTION, "display": "grid"},
                on_click=cast(EventHandler, HandoversState.add)(kind, row["id"].to(str)),
            ),
            key=row["id"].to(str),
        ),
    )


def _group(kind: str, title: str, targets: Any, note: Any = "") -> rx.Component:
    identifier = "handover-targets-" + kind
    return cast(
        rx.Component,
        rx.cond(
            targets.length() > 0,
            rx.el.div(
                rx.el.strong(title, id=identifier, font_size=var("fs-13")),
                rx.el.p(note, margin="0", color=var("fg-muted"), font_size=var("fs-12")),
                rx.el.ul(
                    rx.foreach(targets, lambda row: _target(kind, row)),
                    list_style="none",
                    margin="0",
                    padding="0",
                ),
                role="group",
                aria_labelledby=identifier,
            ),
        ),
    )


def _add_control() -> rx.Component:
    state = HandoversState
    return cast(
        rx.Component,
        rx.box(
            rx.popover.root(
                rx.popover.trigger(
                    rx.el.button(
                        icon_tile("i-plus"),
                        "Add a handover target",
                        type="button",
                        style={
                            **_ACTION,
                            "display": "flex",
                            "align_items": "center",
                            "gap": f"{var('v-8')} {var('sp-8')}",
                            "border": f"1px dashed {var('line-strong')}",
                            "&[aria-disabled=true]": {
                                "color": var("fg-muted"),
                                "cursor": "not-allowed",
                            },
                        },
                        aria_disabled=state.limit != "",
                        aria_describedby="handover-limit",
                    )
                ),
                rx.popover.content(
                    rx.el.input(
                        type="search",
                        placeholder="Filter by name",
                        aria_label="Filter handover targets",
                        width="100%",
                        min_height="32px",
                        padding=f"{var('v-8')} {var('sp-8')}",
                        font_size=var("fs-13"),
                        border=f"1px solid {var('line-strong')}",
                        border_radius=var("r-10"),
                        background=var("surface"),
                        color=var("fg"),
                        on_change=cast(EventHandler, state.search),
                    ),
                    _group("peer", "Same community", cast(Any, state.colleagues)),
                    _group(
                        "direct",
                        "Other communities",
                        cast(Any, state.other_communities),
                        state.communities_note,
                    ),
                    rx.el.p(state.unmatched, role="status", margin="0", color=var("fg-muted")),
                    aria_label="Add a handover target",
                    width="320px",
                    max_width="calc(100vw - 32px)",
                    max_height="min(400px, var(--radix-popover-content-available-height))",
                    overflow_y="auto",
                    align="start",
                    # After an addition the new row takes the focus, otherwise the button.
                    on_close_auto_focus=rx.cond(state.said != "", rx.prevent_default, rx.noop()),
                ),
                open=state.adding,
                on_open_change=cast(EventHandler, state.set_open),
            ),
            rx.el.p(
                state.limit,
                id="handover-limit",
                margin="0",
                color=var("fg-muted"),
                font_size=var("fs-13"),
            ),
        ),
    )


def handovers_tab() -> rx.Component:
    state = HandoversState
    rows, closed, refusal = cast(Any, state.handovers), state.closed, state.refusal
    return cast(
        rx.Component,
        _Handovers.create(
            rx.vstack(
                rx.cond(closed != "", inline_notice("warning", closed)),
                rx.cond(state.reach != "", rx.text(state.reach, color=var("fg-muted"))),
                rx.cond(
                    rows.length() > 0,
                    row_group("Handovers", rx.foreach(rows, _row), variant="bordered"),
                    rx.text("Goodbye hands over to no one.", color=var("fg-muted")),
                ),
                rx.el.div(
                    rx.cond(refusal != "", inline_notice("danger", refusal)),
                    role="alert",
                ),
                rx.cond(state.can_add, _add_control()),
                rx.el.div(state.said, role="status", class_name="allegro-sr-only"),
                align="stretch",
                gap=f"{var('v-12')} {var('sp-12')}",
            ),
            source=Editor.selected_agent_id,
            moves=state.moves,
            place=state.place,
            on_source=cast(EventHandler, state.reset_messages),
        ),
    )
