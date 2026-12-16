"""Actions and form controls section of the fixture gallery."""

import reflex as rx

from management_app.components import (
    Choice,
    IconName,
    button,
    byte_counter,
    card,
    chip,
    count_badge,
    field,
    icon_button,
    icon_tile,
    key_hint,
    segmented,
    select_trigger,
    slider,
    status_dot,
    stepper,
    switch,
    tabs,
    text_input,
    textarea,
    tile_group,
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


def _composition(title: str, symbol: IconName, *examples: rx.Component) -> rx.Component:
    return rx.el.div(
        card(
            rx.el.div(
                *examples,
                display="flex",
                flex_wrap="wrap",
                align_items="center",
                gap=var("sp-12"),
            ),
            title=title,
            tile=icon_tile(symbol),
        ),
        role="group",
        aria_label=title,
        margin_top=var("sp-20"),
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
        button("End", variant="danger", icon="i-stop", on_click=activate),
        icon_button("Copy conversation id", "i-copy", on_click=activate),
        icon_button("Mute replies", "i-mic-off", size="sm", on_click=activate),
        button("Dashboard", href="/"),
        rx.el.div(button("Wide", variant="primary", size="wide", on_click=activate), width="100%"),
        button("Disabled", variant="primary", icon="i-lock", disabled=True, on_click=activate),
        button("Disabled link", href="/", disabled=True),
        button("Busy", icon="i-play", busy=True, on_click=activate),
        button("Run checks", icon="i-play", variant="primary", busy=busy.value, on_click=run),
        rx.el.span("Activations: ", count.value, data_testid="activations"),
        button("Preview the full prompt and all handover instructions", on_click=activate),
    )


def _indicators() -> rx.Component:
    return _group(
        "Chips, badges and dots",
        chip("Default"),
        chip("Voice", variant="voice", icon="i-mic"),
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
                Choice("day", "Day", icon="i-clock"),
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
    timeout = rx.client_state((47, 0, 0))
    threshold = rx.client_state(95)
    count = rx.client_state(4)
    return _group(
        "Switch, slider and stepper",
        switch("Quiet update on delegation", quiet.value, show_state=True, on_change=quiet.set),
        switch("Disabled switch", True, disabled=True, on_change=quiet.set),
        slider(
            "Idle timeout",
            timeout.value[0],
            edit_id=timeout.value[1],
            reset_id=timeout.value[2],
            minimum=30,
            maximum=120,
            step=5,
            unit=" s",
            spoken_unit="seconds",
            on_change=lambda value, edit, reset: timeout.set((value, edit, reset)),
        ),
        button(
            "Reset to 47 s",
            on_click=rx.call_function(timeout.set((47, 0, timeout.value[2] + 1))),
        ),
        rx.el.span("Stored seconds: ", rx.el.span(timeout.value[0], data_testid="timeout-owner")),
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
            on_change=lambda value, edit, reset: timeout.set((value, edit, reset)),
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
    prompt = rx.client_state((initial, 0, 0))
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
            text_input("Editor", icon="i-user"),
            chip=chip("Default", size="sm"),
            note="Optional",
            hint="Shown to editors",
            hint_icon="i-help",
        ),
        field(
            "prompt",
            "Prompt addition",
            textarea(
                prompt.value[0],
                edit_id=prompt.value[1],
                reset_id=prompt.value[2],
                max_height=160,
                on_change=lambda value, edit, reset: prompt.set((value, edit, reset)),
            ),
            byte_limit=ADDITION_LIMIT,
            hint="Keep the original instructions intact.",
            error=error.value,
        ),
        button(
            "Simulate rejection", on_click=rx.call_function(error.set("This prompt needs review."))
        ),
        button("Clear rejection", on_click=rx.call_function(error.set(""))),
        button(
            "Reset prompt",
            on_click=rx.call_function(prompt.set((initial, 0, prompt.value[2] + 1))),
        ),
        rx.el.details(
            rx.el.summary("Owner preview"),
            rx.el.pre(
                prompt.value[0],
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


def _delayed_edits() -> rx.Component:
    """Deliver fixture replies on demand, without timers or a real service."""
    initial = (("", 0, 0), (47, 0, 0), (5, 0, 0))
    prompt, timeout, count = (rx.client_state(value) for value in initial)
    pending = (prompt.value, timeout.value, count.value)
    held = rx.client_state(initial)
    reply = rx.client_state(initial)
    generation = rx.client_state(0)
    next_reset = generation.value + 1
    reset = tuple((held.value[i][0], 0, next_reset) for i in range(3))

    def binding(index, owner):
        value = reply.value[index]
        return {
            "value": value[0],
            "edit_id": value[1],
            "reset_id": value[2],
            "on_change": lambda v, edit, generation: owner.set((v, edit, generation)),
        }

    def values(snapshot, test_id):
        return rx.el.span(
            snapshot[0][0],
            " / ",
            snapshot[1][0],
            " / ",
            snapshot[2][0],
            data_testid=test_id,
            data_edit=snapshot[0][1],
            data_reset=snapshot[0][2],
        )

    return rx.el.details(
        rx.el.summary("Delayed owner replies"),
        field(
            "delayed-prompt",
            "Delayed prompt",
            text_input(**binding(0, prompt)),
            byte_limit=1,
        ),
        slider(
            "Delayed timeout",
            minimum=30,
            maximum=120,
            step=5,
            spoken_unit="seconds",
            **binding(1, timeout),
        ),
        stepper(
            "Delayed count",
            minimum=2,
            maximum=6,
            decrease="Decrease delayed count",
            increase="Increase delayed count",
            **binding(2, count),
        ),
        rx.el.p("Pending: ", values(pending, "delayed-pending")),
        rx.el.p("Owner: ", values(reply.value, "delayed-reply")),
        button("Hold first reply", on_click=rx.call_function(held.set(pending))),
        button("Deliver held reply", on_click=rx.call_function(reply.set(held.value))),
        button(
            "Reset to held values",
            on_click=rx.call_function(
                f"() => {{ {reply.set(reset)}(); {generation.set(next_reset)}(); }}"
            ),
        ),
        button("Deliver latest reply", on_click=rx.call_function(reply.set(pending))),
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
    return _composition(
        "Run setup",
        "i-sim",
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
        rx.el.div(
            tile_group(
                "Run estimates",
                "estimate",
                ("Callers", "3"),
                ("Conversations", count.value * 3),
                ("Per caller", count.value),
            ),
            width="100%",
        ),
        button(
            "Start run",
            size="wide",
            variant="primary",
            icon="i-play",
            on_click=rx.call_function(runs.set(runs.value + 1)),
        ),
        rx.el.span("Sample runs started: ", runs.value),
    )


def _conversation_timing() -> rx.Component:
    seconds = rx.client_state(45)
    quiet = rx.client_state(True)
    return _composition(
        "Conversation timing",
        "i-clock",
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
            [Choice("voice", "Voice", icon="i-mic"), Choice("text", "Text", icon="i-chat")],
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
    return _composition(
        "Agent editor",
        "i-bot",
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
        _delayed_edits(),
        _run_setup(),
        _conversation_timing(),
        _agent_editor(),
        aria_labelledby="controls-heading",
        min_width="0",
        color=var("fg"),
        margin_bottom=var("sp-24"),
    )
