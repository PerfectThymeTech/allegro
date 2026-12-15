"""Actions and form controls section of the fixture gallery."""

import reflex as rx

from management_app.components import (
    Choice,
    button,
    byte_counter,
    chip,
    count_badge,
    field,
    icon_button,
    key_hint,
    segmented,
    select_trigger,
    shared_control_styles,
    slider,
    status_dot,
    stepper,
    switch,
    tabs,
    text_input,
    textarea,
    toast_region,
)
from management_app.services.default_prompts import ADDITION_LIMIT, TEXT_LIMITS
from management_app.theme import var


def _group(title: str, *examples: rx.Component) -> rx.Component:
    return rx.el.div(
        rx.el.h3(title, width="100%", font_size=var("fs-15"), font_weight=var("fw-600")),
        *examples,
        role="group",
        aria_label=title,
        display="flex",
        flex_wrap="wrap",
        align_items="center",
        gap=var("sp-12"),
        margin_top=var("sp-20"),
        padding=var("sp-16"),
        border_radius=var("r-10"),
        background=var("surface"),
    )


def _buttons() -> rx.Component:
    count = rx.client_state(0)
    busy = rx.client_state(False)
    increment = count.set(count.value + 1)
    activate = rx.call_function(increment)
    run = rx.call_function(
        f"() => {{ {increment}(); {busy.set(True)}(); setTimeout({busy.set(False)}, 1500); }}"
    )
    return _group(
        "Buttons",
        button("Default", on_click=activate),
        rx.el.span(button("Hover", on_click=activate), data_preview="hover"),
        rx.el.span(button("Focus", on_click=activate), data_preview="focus"),
        button("Primary", variant="primary", on_click=activate),
        button("Ghost", variant="ghost", on_click=activate),
        button("Small", size="sm", on_click=activate),
        button("End", variant="danger", icon="square", on_click=activate),
        icon_button("Copy conversation id", "copy", on_click=activate),
        icon_button("Mute replies", "volume-x", size="sm", on_click=activate),
        button("Dashboard", href="/"),
        rx.el.div(button("Wide", variant="primary", size="wide", on_click=activate), width="100%"),
        button("Disabled", variant="primary", icon="save", disabled=True, on_click=activate),
        button("Disabled link", href="/", disabled=True),
        button("Busy", icon="play", busy=True, on_click=activate),
        button("Run checks", icon="play", variant="primary", busy=busy.value, on_click=run),
        rx.el.span("Activations: ", count.value, data_testid="activations"),
        button("Preview the full prompt and all handover instructions", on_click=activate),
    )


def _indicators() -> rx.Component:
    return _group(
        "Chips, badges and dots",
        chip("Default"),
        chip("Voice", variant="voice", icon="mic"),
        chip("Text", variant="text"),
        chip("Agent", variant="agent"),
        chip("Warn", variant="warn"),
        chip("Danger", variant="danger"),
        chip("Ok", variant="ok"),
        chip("Tool", variant="tool"),
        chip("Draft", variant="draft"),
        chip("Gating", variant="gating"),
        chip("Small chip", size="sm"),
        chip("Changed in draft", variant="text", dot=True),
        chip("Waiting for confirmation from the delegated agent", variant="warn"),
        count_badge("8"),
        count_badge("3 live", variant="live"),
        count_badge("2 warnings", variant="warn"),
        count_badge("5 passed", variant="ok"),
        count_badge("1 draft", variant="draft"),
        status_dot("Idle"),
        status_dot("Live", variant="live"),
    )


def _choices() -> rx.Component:
    period = rx.client_state("day")
    panel = rx.client_state("instructions")
    choices = [
        Choice("instructions", "Instructions"),
        Choice("handovers", "Handovers", disabled=True),
        Choice("tools", "Tools"),
        Choice("history", "History"),
    ]
    return _group(
        "Segmented control and tabs",
        segmented(
            "Time range",
            [
                Choice("day", "Day", icon="calendar"),
                Choice("month", "Month", disabled=True),
                Choice("week", "Week"),
                Choice("all", "All conversations since the previous release"),
            ],
            period.value,
            on_change=period.set,
        ),
        rx.el.span("Time range: ", rx.el.span(period.value, data_testid="range-owner")),
        tabs(
            "Agent settings",
            choices,
            panel.value,
            panels={c.key: rx.el.p(f"{c.label} for the sample agent") for c in choices},
            on_change=panel.set,
        ),
        tabs(
            "Single panel",
            [Choice("summary", "Conversation history and handover instructions")],
            "summary",
            panels={"summary": rx.el.p("No handovers yet.")},
            on_change=rx.client_state("summary").set,
        ),
    )


def _settings() -> rx.Component:
    quiet = rx.client_state(False)
    timeout = rx.client_state(47)
    threshold = rx.client_state(95)
    count = rx.client_state(4)
    return _group(
        "Switch, slider and stepper",
        switch("Quiet update on delegation", quiet.value, show_state=True, on_change=quiet.set),
        switch("Disabled switch", True, disabled=True, on_change=quiet.set),
        slider(
            "Idle timeout",
            timeout.value,
            minimum=30,
            maximum=120,
            step=5,
            unit=" s",
            spoken_unit="seconds",
            on_change=timeout.set,
        ),
        button("Reset to 47 s", on_click=rx.call_function(timeout.set(47))),
        rx.el.span("Stored seconds: ", rx.el.span(timeout.value, data_testid="timeout-owner")),
        slider(
            "Pass threshold",
            threshold.value,
            minimum=82,
            maximum=100,
            step=5,
            fill="ok",
            unit="%",
            spoken_unit="percent",
            on_change=threshold.set,
        ),
        slider(
            "Disabled slider",
            45,
            minimum=30,
            maximum=120,
            step=5,
            disabled=True,
            unit=" s",
            spoken_unit="seconds",
            on_change=timeout.set,
        ),
        rx.el.span("Conversations per caller"),
        stepper(
            "Conversations per caller",
            count.value,
            minimum=2,
            maximum=5,
            decrease="Fewer conversations",
            increase="More conversations",
            on_change=count.set,
        ),
        rx.el.span("Disabled stepper"),
        stepper(
            "Disabled stepper",
            4,
            minimum=2,
            maximum=5,
            decrease="Decrease disabled count",
            increase="Increase disabled count",
            disabled=True,
            on_change=count.set,
        ),
    )


def _fields() -> rx.Component:
    initial = "é中😀\n"
    prompt = rx.client_state(initial)
    error = rx.client_state("")
    target = rx.client_state("draft")
    releases = [
        Choice("draft", "Draft R14", chip_variant="draft"),
        Choice("archived", "Archived", disabled=True),
        Choice("live", "Live R13"),
    ]
    return _group(
        "Fields, inputs, select trigger and textareas",
        rx.el.span("Target"),
        select_trigger("Target", releases, target.value, on_change=target.set),
        rx.el.span("Disabled target"),
        select_trigger("Disabled target", releases, "live", on_change=target.set, disabled=True),
        field(
            "alias",
            "Display name",
            text_input("Editor", icon="user"),
            chip=chip("Default", size="sm"),
            note="Optional",
            hint="Shown to editors",
            hint_icon="info",
        ),
        field(
            "prompt",
            "Prompt addition",
            textarea(prompt.value, max_height=160, on_change=prompt.set),
            byte_limit=ADDITION_LIMIT,
            hint="Keep the original instructions intact.",
            error=error.value,
        ),
        button(
            "Simulate rejection", on_click=rx.call_function(error.set("This prompt needs review."))
        ),
        button("Clear rejection", on_click=rx.call_function(error.set(""))),
        button("Reset prompt", on_click=rx.call_function(prompt.set(initial))),
        rx.el.details(
            rx.el.summary("Owner preview"),
            rx.el.pre(
                prompt.value,
                data_testid="owner-preview",
                white_space="pre-wrap",
                overflow_wrap="anywhere",
            ),
            width="100%",
        ),
        field("description", "Description", textarea(mode="prose", max_height=160)),
        field("published", "Published prompt", textarea("First line\nSecond line", read_only=True)),
        field("inactive-name", "Disabled input", text_input("Unavailable", disabled=True)),
        field("inactive-body", "Disabled textarea", textarea("Unavailable", disabled=True)),
        field("invalid", "Invalid input", text_input("Reserved"), error="Choose another name."),
        field("excess", "Over limit", text_input("é中😀"), byte_limit=8),
        rx.el.h4("Voice instructions"),
        byte_counter("a" * 1760, TEXT_LIMITS["voiceInstructions"][1]),
    )


def _confirmations() -> rx.Component:
    result = rx.client_state((0, ""))
    error = rx.client_state("")
    sequence, message = result.value[0], result.value[1]
    checked = result.set((sequence + 1, "Checks run again. All services answered."))
    saved = "Sample preferences saved."
    save = result.set((sequence + 1, saved))
    save_after_checks = result.set((sequence + 2, saved))
    clear = error.set("")
    return _group(
        "Key hints and toast",
        *(key_hint(key) for key in ("Ctrl K", "Enter", "Esc", "↑")),
        button("Run checks again", on_click=rx.call_function(checked)),
        button("Save preferences", on_click=rx.call_function(f"() => {{ {clear}(); {save}(); }}")),
        button(
            "Complete two actions",
            on_click=rx.call_function(
                f"() => {{ {clear}(); {checked}(); {save_after_checks}(); }}"
            ),
        ),
        button(
            "Simulate failure",
            on_click=rx.call_function(error.set("Could not save preferences. Try again.")),
        ),
        rx.el.span(error.value, class_name="allegro-error"),
        rx.el.p(
            "Latest successful result: ",
            rx.el.span(message, data_testid="latest-result"),
            width="100%",
        ),
        toast_region(sequence, message),
    )


def _run_setup() -> rx.Component:
    target = rx.client_state("draft")
    count = rx.client_state(4)
    vary = rx.client_state(True)
    runs = rx.client_state(0)
    return _group(
        "Run setup",
        rx.el.span("Target"),
        select_trigger(
            "Target",
            [Choice("draft", "Draft R14", chip_variant="draft"), Choice("live", "Live R13")],
            target.value,
            on_change=target.set,
        ),
        rx.el.span("Conversations per caller"),
        stepper(
            "Conversations per caller",
            count.value,
            minimum=1,
            maximum=10,
            decrease="Fewer conversations",
            increase="More conversations",
            on_change=count.set,
        ),
        switch("Vary voice, accent and noise", vary.value, on_change=vary.set),
        button(
            "Start run",
            size="wide",
            variant="primary",
            icon="play",
            on_click=rx.call_function(runs.set(runs.value + 1)),
        ),
        rx.el.span("Sample runs started: ", runs.value),
    )


def _conversation_timing() -> rx.Component:
    seconds = rx.client_state(45)
    quiet = rx.client_state(True)
    return _group(
        "Conversation timing",
        chip("30 s → 45 s", variant="draft", size="sm"),
        slider(
            "Idle timeout",
            seconds.value,
            minimum=30,
            maximum=120,
            step=5,
            unit=" s",
            spoken_unit="seconds",
            described_by="timing-hint",
            on_change=seconds.set,
        ),
        rx.el.p(
            "The conversation ends after 30 to 120 seconds without the caller speaking or writing.",
            id="timing-hint",
            class_name="allegro-hint",
            width="100%",
        ),
        switch("Quiet update on delegation", quiet.value, show_state=True, on_change=quiet.set),
    )


def _agent_editor() -> rx.Component:
    enabled = rx.client_state(True)
    panel = rx.client_state("instructions")
    stack = rx.client_state("voice")
    result = rx.client_state("")
    instructions = rx.el.div(
        segmented(
            "Show the stack for",
            [Choice("voice", "Voice", icon="mic"), Choice("text", "Text", icon="message-square")],
            stack.value,
            on_change=stack.set,
        ),
        field(
            "agent-routing",
            "Routing description",
            textarea("Help callers reschedule or cancel existing appointments", mode="prose"),
            hint="Routing reads this to choose where to hand over",
            byte_limit=1024,
        ),
        button(
            "Preview full prompt",
            size="sm",
            on_click=rx.call_function(result.set("Sample prompt: Help callers manage bookings.")),
        ),
        button(
            "Try in Test Lab",
            size="sm",
            on_click=rx.call_function(result.set("Sample Test Lab ready.")),
        ),
        rx.el.span(result.value),
        display="flex",
        flex_wrap="wrap",
        gap=var("sp-12"),
        padding_top=var("sp-12"),
    )
    return _group(
        "Agent editor",
        chip("Changed in draft", variant="text", dot=True),
        chip("2 tools", variant="tool"),
        chip("2 handovers", variant="agent"),
        switch("Agent enabled", enabled.value, on_change=enabled.set),
        tabs(
            "Sample agent",
            [
                Choice("instructions", "Instructions"),
                Choice("handovers", "Handovers"),
                Choice("tools", "Tools"),
                Choice("history", "History"),
            ],
            panel.value,
            on_change=panel.set,
            panels={
                "instructions": instructions,
                "handovers": rx.el.p("Reception and billing"),
                "tools": rx.el.p("Find and cancel bookings"),
                "history": rx.el.p("Draft R14"),
            },
        ),
    )


def controls_section() -> rx.Component:
    return rx.el.section(
        shared_control_styles(),
        rx.el.h2(
            "Actions and form controls",
            id="controls-heading",
            font_size=var("fs-18"),
            font_weight=var("fw-600"),
        ),
        _buttons(),
        _indicators(),
        _choices(),
        _settings(),
        _fields(),
        _confirmations(),
        _run_setup(),
        _conversation_timing(),
        _agent_editor(),
        aria_labelledby="controls-heading",
        min_width="0",
    )
