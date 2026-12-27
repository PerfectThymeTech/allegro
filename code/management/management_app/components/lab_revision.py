"""Revision choice of the Test Lab header, and what the page says before a test on it."""

from typing import Any, cast

import reflex as rx

from management_app.components.controls import button, chip
from management_app.components.icons import icon
from management_app.components.lab_voice import TRIGGER_STYLE
from management_app.components.states import inline_notice
from management_app.components.time_display import time_display, zone_name
from management_app.state.test_revision import MORE, RevisionRow
from management_app.state.test_session import CHOICE
from management_app.state.test_session import TestSessionState as Session
from management_app.theme import var


def revision_option(row: RevisionRow, chosen: rx.Var[str]) -> rx.Component:
    return cast(
        rx.Component,
        rx.select.item(
            # The spaces keep the parts apart in the option's accessible name.
            row["name"],
            " ",
            rx.el.span(
                rx.cond(row["at"] != "", time_display(row["at"], mode="minute")),
                color=var("fg-muted"),
                margin_inline_start=var("sp-8"),
            ),
            " ",
            rx.cond(
                row["title"] != "",
                rx.el.span(
                    row["title"],
                    margin_inline_start=var("sp-8"),
                    max_width="22rem",
                    overflow="hidden",
                    text_overflow="ellipsis",
                    white_space="nowrap",
                ),
            ),
            " ",
            rx.cond(
                row["live"],
                rx.el.span(chip("Live", size="sm"), margin_inline_start=var("sp-8")),
            ),
            rx.cond(chosen == row["id"], icon("i-check", size=14)),
            value=row["id"],
            text_value=row["name"],
            class_name="allegro-control allegro-option",
            padding_block=var("v-4"),
        ),
    )


def revision_picker() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.select.root(
                rx.select.trigger(
                    rx.el.span("Revision", color=var("fg-muted")),
                    rx.el.span(Session.revision_name),
                    icon("i-chev-d", size=14),
                    id="test-revision-choice",
                    aria_label="Revision: " + Session.revision_name,
                    aria_describedby="test-revision-reason",
                    # The restart question gives the focus back to the choice that asked it.
                    custom_attrs={
                        "data-asked": rx.cond(
                            Session.restart_revision != "", "revision-choice", "voice-choice"
                        )
                    },
                    class_name="allegro-control allegro-select",
                    style=TRIGGER_STYLE,
                ),
                rx.select.content(
                    rx.select.group(
                        rx.select.label("Times in ", zone_name()),
                        rx.foreach(
                            Session.revisions,
                            lambda row: revision_option(row, Session.revision_value),
                        ),
                    ),
                    rx.cond(
                        Session.more_revisions,
                        rx.select.item(
                            "Show more",
                            value=MORE,
                            class_name="allegro-control allegro-option",
                        ),
                    ),
                    position="popper",
                    align="start",
                    class_name="allegro-popup",
                ),
                value=Session.revision_value,
                on_change=Session.pick_revision,
                disabled=Session.revision_disabled != "",
            ),
            rx.el.span(
                Session.revision_disabled,
                id="test-revision-reason",
                color=var("fg-muted"),
                font_size=var("fs-12"),
            ),
            rx.cond(
                Session.unlisted,
                button(
                    "Retry", size="sm", on_click=cast(Any, [rx.set_focus(CHOICE), Session.load])
                ),
            ),
            id=CHOICE,
            role="group",
            aria_label="Revision choice",
            aria_describedby="test-revision-reason",
            tab_index=-1,
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-8')} {var('sp-8')}",
            min_width="0",
        ),
    )


def revision_notes() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.cond(
                Session.revision_problem != "",
                rx.fragment(
                    inline_notice("warning", Session.revision_problem),
                    rx.cond(
                        rx.Var.create(Session.revision_issues).length() > 0,
                        rx.el.ul(rx.foreach(Session.revision_issues, rx.el.li)),
                    ),
                ),
            ),
            rx.cond(Session.draft_gone != "", inline_notice("warning", Session.draft_gone)),
            rx.foreach(Session.revision_notes, lambda note: inline_notice("info", note)),
            rx.cond(Session.limited_tools != "", inline_notice("info", Session.limited_tools)),
            id="test-revision-notes",
            role="status",
        ),
    )
