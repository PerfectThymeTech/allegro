"""A version as a file, on Releases: its export, in the card of a version."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button
from management_app.components.states import inline_notice
from management_app.state.releases import ReleasesState
from management_app.state.version_transfer import NOT_INCLUDED, VersionTransferState
from management_app.theme import var


def version_actions(load: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            button(
                "Export",
                on_click=cast(Any, VersionTransferState.export),
                size="sm",
                busy=cast(rx.Var[bool], VersionTransferState.exporting),
            ),
            load,
            display="flex",
            flex_wrap="wrap",
            gap=f"{var('v-8')} {var('sp-8')}",
        ),
    )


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
