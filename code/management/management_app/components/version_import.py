"""A version as a file, on Releases: its export and its import, in the card of a version."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.datasets_import import _findings, _ImportFile, _labelled
from management_app.components.draft_card import load_button
from management_app.components.states import inline_notice
from management_app.services.version_file import FILE_LIMIT
from management_app.state import version_transfer as transfer
from management_app.state.datasets_import import PIECE_BYTES
from management_app.state.releases import ReleasesState
from management_app.state.version_transfer import NOT_INCLUDED, VersionTransferState
from management_app.theme import var


def _actions(*buttons: rx.Component) -> rx.Component:
    gap = f"{var('v-8')} {var('sp-8')}"
    return cast(rx.Component, rx.el.div(*buttons, display="flex", flex_wrap="wrap", gap=gap))


def version_actions(load: rx.Component) -> rx.Component:
    export = button(
        "Export",
        on_click=cast(Any, VersionTransferState.export),
        size="sm",
        busy=cast(rx.Var[bool], VersionTransferState.exporting),
    )
    return _actions(export, load)


def export_notes() -> rx.Component:
    """What the file doesn't have, and why there is none of the shown version."""
    problem = cast(rx.Var[str], VersionTransferState.export_problem)
    shown = (problem != "") & (VersionTransferState.export_of == ReleasesState.selected)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.div(rx.cond(shown, inline_notice("danger", problem)), role="status"),
            rx.el.p(NOT_INCLUDED, margin=f"{var('v-8')} 0 {var('v-14')}", color=var("fg-subtle")),
        ),
    )


def import_button() -> rx.Component:
    return button(
        "Import version",
        on_click=cast(Any, VersionTransferState.open_import),
        disabled=cast(Any, ReleasesState.revisions).length() == 0,
        element_id=transfer.IMPORT,
    )


def or_import(card: rx.Component, other: rx.Component) -> rx.Component:
    importing = cast(Any, VersionTransferState.importing) & (ReleasesState.selected == "")
    return cast(rx.Component, rx.cond(importing, card, other))


def import_file() -> rx.Component:
    """The file field and the sentence about the chosen file."""
    state = VersionTransferState
    field = _ImportFile.create(
        control_id=transfer.FILE,
        accept=".json",
        auto_focus=True,
        limit=FILE_LIMIT,
        piece_size=PIECE_BYTES,
        on_chosen=rx.Var("(() => {})"),
        on_piece=state.receive_file,
        on_refused=state.refuse_file,
    )
    return cast(
        rx.Component,
        rx.el.div(
            _labelled("File of an exported version (at most 2 MB)", transfer.FILE, field),
            rx.el.div(
                rx.cond(
                    state.phase == "refused",
                    inline_notice("danger", cast(Any, state.sentence)),
                    rx.fragment(state.sentence),
                ),
                id=transfer.RESULT,
                role="status",
                tab_index=-1,
            ),
            rx.cond(state.by_hand, inline_notice("warning", transfer.CHANGED)),
            display="grid",
            gap=f"{var('v-10')} {var('sp-10')}",
            margin_bottom=var("v-14"),
            on_unmount=state.leave_import,
        ),
    )


def import_end() -> rx.Component:
    """What is different in this environment, and the decision."""
    here, usable = cast(Any, VersionTransferState.here), ReleasesState.against != ""
    return cast(
        rx.Component,
        rx.el.div(
            _findings("import-here", "Missing or different in this environment", here, rx.el.li),
            _actions(
                load_button("Use as my draft", "this file", usable, VersionTransferState.use),
                button("Cancel", on_click=cast(Any, VersionTransferState.cancel_import), size="sm"),
            ),
            display="grid",
            gap=f"{var('v-14')} {var('sp-14')}",
            margin_top=var("v-14"),
        ),
    )
