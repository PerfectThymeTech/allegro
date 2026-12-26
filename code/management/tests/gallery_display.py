"""Synthetic layout and data-display examples for the fixture gallery."""

from typing import get_args

import reflex as rx

from management_app.components import (
    IconName,
    KpiDelta,
    MeterSegment,
    TableColumn,
    TableRow,
    audit_log,
    audit_row,
    button,
    card,
    card_grid,
    check_row,
    chip,
    count_badge,
    data_table,
    empty_state,
    facts,
    fallback_icon,
    icon,
    icon_button,
    icon_tile,
    inline_notice,
    kpi_card,
    large_number,
    list_row,
    meter,
    metric_value,
    new_row,
    page_container,
    page_header,
    row_group,
    section_label,
    selectable_row,
    separator,
    tile_group,
    time_display,
    timeline,
    timeline_event,
)
from management_app.components.frame import page_content
from management_app.components.icons import TileTone
from management_app.components.theme_toggle import theme_toggle
from management_app.theme import var


def display_header() -> rx.Component:
    compact = rx.client_state(False)
    return page_header(
        "Component gallery",
        inline=section_label(rx.cond(compact.value, "Compact", "Regular")),
        subtitle="Preview the shared Console components.",
        actions=[
            theme_toggle(),
            button(
                "Compact header",
                pressed=compact.value,
                on_click=compact.set(~compact.value),
            ),
        ],
        compact=compact.value,
    )


def _metrics() -> rx.Component:
    return rx.el.div(
        card_grid(
            kpi_card(
                "Conversations",
                "1,284",
                "i-conv",
                delta=KpiDelta("up", "8%", "better", "vs. yesterday"),
            ),
            kpi_card(
                "Median response",
                "1.2 s",
                "i-clock",
                delta=KpiDelta("down", "0.2 s", "better", "vs. yesterday"),
            ),
            kpi_card(
                "Handoffs",
                "64",
                "i-handover",
                delta=KpiDelta("up", "3%", "worse", "vs. yesterday"),
            ),
            kpi_card(
                "Resolution rate",
                "91%",
                "i-check",
                delta=KpiDelta("down", "2%", "worse", "vs. yesterday"),
            ),
        ),
        role="group",
        aria_label="KPI cards",
        id="metrics",
    )


def _cards() -> rx.Component:
    return rx.el.div(
        card_grid(
            card(
                rx.text("Sample dataset: GPT-Live samples"),
                title="Sample dataset",
                tile=icon_tile("i-dataset", tone="text"),
                subtext="Updated just now",
                right=button(
                    "View metrics",
                    href="/gallery/#metrics",
                    size="sm",
                    variant="ghost",
                ),
                span=2,
            ),
            card(large_number("12"), title="Live now"),
            card(
                rx.el.div(
                    section_label("Last turn · text · 00:38"),
                    separator(),
                    rx.text("What time does the service desk open?"),
                    display="grid",
                    gap=var("sp-10"),
                ),
                span=2,
            ),
            kpi_card("Active agents", "6", "i-bot"),
            columns=3,
        ),
        role="group",
        aria_label="Card layouts",
    )


def _queue_grid() -> rx.Component:
    samples = [
        {"key": "bill", "name": "Billing", "calls": "124", "group": "Accounts and payments"},
        {"key": "help", "name": "Support", "calls": "58", "group": "Technical support"},
        {"key": "back", "name": "Returns", "calls": "7", "group": "Refunds and exchanges"},
    ]
    queues = rx.client_state(samples)
    selected = rx.client_state("help")
    count = rx.client_state(0)
    remove = queues.set(queues.value.filter(lambda row: row["key"] != selected.value))
    clear = selected.set("")
    return card(
        rx.el.div(
            rx.el.span(f"Queue activations: {count.value}"),
            button(
                "Reset queues",
                on_click=[queues.set(samples), selected.set("help"), count.set(0)],
            ),
            button("Reverse queues", on_click=queues.set(queues.value.reverse())),
            button(
                "Remove selected queue",
                disabled=selected.value == "",
                on_click=rx.call_function(f"() => {{ {remove}(); {clear}(); }}"),
            ),
            display="flex",
            align_items="center",
            flex_wrap="wrap",
            gap=var("sp-8"),
            margin_bottom=var("sp-14"),
        ),
        data_table(
            "Queues",
            [
                TableColumn("Queue"),
                TableColumn("Calls", numeric=True),
                TableColumn("Routing group"),
            ],
            queues.value,
            render_row=lambda row: TableRow(
                row["key"], [rx.el.strong(row["name"]), row["calls"], row["group"]]
            ),
            empty="No queues left",
            selected=selected.value,
            on_select=lambda key: [selected.set(key), count.set(count.value + 1)],
        ),
        title="Queues",
        subtext="Move with ↑ or ↓. Press Enter or Space to select a row.",
    )


def _channel_grid() -> rx.Component:
    selected = rx.client_state("")
    return card(
        data_table(
            "Channels",
            [TableColumn("Channel"), TableColumn("Sessions", numeric=True)],
            [TableRow("voice", ["Voice", 42]), TableRow("text", ["Text", 16])],
            empty="No channels",
            selected=selected.value,
            on_select=selected.set,
        ),
        title="Channels",
        subtext="Independent selection · no initial choice",
    )


def _read_only_tables() -> rx.Component:
    return card_grid(
        card(
            data_table(
                "Queue notes",
                [TableColumn("Queue"), TableColumn("Note")],
                [
                    TableRow(
                        "bill",
                        [
                            "Billing",
                            "Forward international payment questions to the accounts team.",
                        ],
                    )
                ],
                empty="No notes",
                wrap=True,
            ),
            title="Queue notes",
            subtext="Read-only · wrapping cells",
        ),
        card(
            data_table(
                "Archived queues",
                [TableColumn("Queue"), TableColumn("Calls", numeric=True)],
                [],
                empty="No archived queues",
            ),
            title="Archived queues",
            subtext="Read-only · empty",
        ),
        columns=2,
    )


def _tiles() -> rx.Component:
    return card(
        rx.el.div(
            tile_group(
                "Persona",
                "persona",
                ("Role", "International customer support and account services specialist"),
                ("Language", "English"),
                ("Tone", "Friendly"),
            ),
            tile_group(
                "Estimates",
                "estimate",
                ("Duration", "42 min"),
                ("Cases", "128"),
                ("Per case", "20 s"),
            ),
            tile_group(
                "Key values",
                "key-value",
                ("Channel", "Voice"),
                ("Region", "West"),
                ("Team", "Support"),
                ("Version", "R13"),
            ),
            tile_group(
                "Metrics",
                "metric",
                ("Delegation budget", metric_value("0.9 s", "10 s", [MeterSegment(9)])),
                ("Cases reviewed", metric_value("36", "50", [MeterSegment(72, "voice")])),
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-14"),
        ),
        title="Tiles",
        subtext="Persona, estimates, key values and metrics",
    )


def _profiles() -> rx.Component:
    selected = rx.client_state("billing")
    number = rx.client_state(0)

    def profile(key, title, detail):
        return selectable_row(
            "i-user", title, detail, key=key, selected=selected.value, on_select=selected.set
        )

    return card(
        row_group(
            "Profiles",
            profile("billing", "Billing", "Invoices and payments"),
            profile("support", "Support", "Technical questions"),
            rx.cond(number.value > 0, profile("draft", f"New profile {number.value}", "Draft")),
            new_row(
                "Create profile", on_click=[number.set(number.value + 1), selected.set("draft")]
            ),
        ),
        title="Profiles",
        subtext="Select a profile or start a fresh draft.",
    )


def _lists() -> rx.Component:
    return card_grid(
        card(
            row_group(
                "Bordered rows",
                list_row(
                    "i-headset",
                    "International support desk for business accounts",
                    "Available for incoming calls on weekdays",
                    tone="voice",
                    right=chip("Live", variant="ok", size="sm"),
                ),
                list_row("i-chat", "Chat", "Messages only", tone="text"),
                variant="bordered",
            ),
            title="Bordered rows",
        ),
        card(
            row_group(
                "Divided rows",
                list_row("i-dataset", "Test cases", "Recently imported", right=count_badge("50")),
                list_row("i-judge", "Judges", "Ready", tone="agent", right=count_badge("3")),
                variant="divided",
            ),
            title="Divided rows",
        ),
        card(
            row_group(
                "Plain rows",
                list_row("i-warn", "Review needed", "Open warnings", tone="warn"),
                list_row("i-check", "Verified", "All checks passed", tone="ok"),
            ),
            title="Plain rows",
        ),
        _profiles(),
        columns=2,
    )


def _checks_and_facts() -> rx.Component:
    reference = "DEMO-42"
    return card_grid(
        card(
            row_group(
                "Checks",
                check_row("warning", "Review changes"),
                check_row("done", "Saved"),
                check_row("pending", "Waiting for approval"),
            ),
            title="Checks",
        ),
        card(
            row_group(
                "Checklist",
                check_row("warning", "Validation", detail="Two open warnings"),
                check_row("done", "Test run", detail="All cases passed"),
                check_row("pending", "Review", detail="Not started"),
            ),
            title="Checklist",
        ),
        card(
            facts(
                ("Retention", "30 days"),
                ("Access", chip("Private", size="sm")),
                (
                    "Reference",
                    rx.flex(
                        reference,
                        icon_button(
                            "Copy reference",
                            "i-copy",
                            on_click=rx.set_clipboard(reference),
                            size="sm",
                        ),
                        gap=var("sp-6"),
                        align="center",
                        wrap="wrap",
                    ),
                ),
            ),
            title="Facts",
        ),
        columns=3,
    )


def _icon_catalogue() -> rx.Component:
    def samples(name, *symbols):
        return rx.el.li(
            rx.el.span(name, font_size=var("fs-12")),
            *symbols,
            display="grid",
            grid_template_columns=f"minmax(72px, 1fr) repeat({len(symbols)}, auto)",
            align_items="center",
            gap=var("sp-12"),
        )

    def catalogue(name, items):
        return rx.el.ul(
            *items,
            role="list",
            aria_label=name,
            margin="0",
            padding="0",
            display="grid",
            grid_template_columns="repeat(auto-fit, minmax(min(100%, 210px), 1fr))",
            gap="12px 24px",
        )

    return card(
        rx.el.div(
            catalogue(
                "Design symbols",
                [
                    samples(name, *(icon(name, size=size) for size in (11, 14, 18, 22)))
                    for name in get_args(IconName)
                ],
            ),
            separator(),
            rx.flex(
                "Filled symbols",
                icon("i-stop", filled=True),
                icon("i-flag", filled=True),
                role="group",
                aria_label="Filled symbols",
                align="center",
                gap=var("sp-8"),
            ),
            rx.flex("Fallback · coffee", fallback_icon("coffee"), align="center", gap=var("sp-8")),
            separator(),
            section_label("Icon tiles · 28, 30 and 42 px"),
            catalogue(
                "Icon tiles",
                [
                    samples(
                        tone, *(icon_tile("i-clock", tone=tone, size=size) for size in (28, 30, 42))
                    )
                    for tone in get_args(TileTone)
                ],
            ),
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-12"),
            font_size=var("fs-13"),
        ),
        title="Design symbols",
        subtext="11, 14, 18 and 22 px",
    )


def _area_example(*, card_sized: bool) -> rx.Component:
    name = "Runs" if card_sized else "Datasets"
    title = f"{name} · {'card' if card_sized else 'page'} area"
    outcome = rx.client_state("empty")
    retries = rx.client_state(0)
    failure = "RuntimeError: HTTP 503, trace-private, request-private"
    controls = rx.flex(
        button("Load", variant="primary", on_click=outcome.set("pending")),
        button("Complete", on_click=outcome.set("ready")),
        button("Fail", on_click=outcome.set(failure)),
        button("Empty", on_click=outcome.set("empty")),
        rx.el.span(f"Retries: {retries.value}", color=var("fg-muted")),
        align="center",
        wrap="wrap",
        gap=var("sp-8"),
        margin_bottom=var("sp-12"),
    )
    empty = (
        empty_state("i-history", "No runs yet", "Completed runs will appear here.")
        if card_sized
        else empty_state(
            "i-dataset",
            "No datasets yet",
            "Create a dataset to start testing.",
            action=button("Create dataset", variant="primary", on_click=outcome.set("ready")),
        )
    )
    area = page_content(
        loading=outcome.value == "pending",
        error=rx.cond(outcome.value == failure, f"{name} unavailable", ""),
        on_retry=[retries.set(retries.value + 1), outcome.set("pending")],
        content=rx.match(
            outcome.value,
            ("empty", empty),
            ("ready", rx.el.span(f"{name} loaded.")),
            rx.fragment(),
        ),
        card_sized=card_sized,
    )
    return rx.el.section(
        card(controls, area, title=title)
        if card_sized
        else rx.el.div(
            rx.el.h2(
                title,
                font_size=var("fs-14-5"),
                font_weight=var("fw-650"),
                margin_bottom=var("sp-12"),
            ),
            controls,
            area,
        ),
        aria_label=title,
    )


def _data_states() -> rx.Component:
    return rx.el.div(
        section_label("Data areas · Load starts a request, then choose its outcome"),
        card_grid(_area_example(card_sized=False), _area_example(card_sized=True), columns=2),
        inline_notice("info", "These examples use sample data."),
        inline_notice("warning", "The runtime can't be reached. Settings are read-only."),
        inline_notice("danger", "Your changes could not be saved."),
        display="grid",
        gap=var("sp-12"),
    )


def _meters_and_events() -> rx.Component:
    meters = rx.el.div(
        meter("Agent 60% · target 75%", [MeterSegment(60)], target=75),
        meter(
            "Voice 35% · text 25% · tools 20%",
            [MeterSegment(35, "voice"), MeterSegment(25, "text", 0.8), MeterSegment(20, "tool")],
            height=7,
        ),
        meter(
            "Muted 40% · warning 80% · target 100%",
            [MeterSegment(40, "muted"), MeterSegment(80, "warn")],
            height=8,
            target=100,
        ),
        meter("0% · target 0%", [MeterSegment(0)], target=0),
        meter(None, []),
        role="group",
        aria_label="Meters",
        display="grid",
        font_size=var("fs-13"),
        gap=var("sp-14"),
    )
    audit = audit_log(
        audit_row("2026-11-11T22:43:00Z", "i-user", "You changed the voice idle timeout to 45 s."),
        audit_row("2026-11-11T22:41:00Z", "i-quality", "The billing agent passed review."),
    )
    return card_grid(
        card(meters, title="Meters"),
        card(_session_events("Session timeline"), title="Session timeline"),
        card(audit, title="Audit log"),
        columns=3,
    )


def _session_events(name: str) -> rx.Component:
    return timeline(
        timeline_event("2026-11-11T22:41:02Z", "Session started", "Voice · R13", tone="voice"),
        timeline_event(
            "+0:04", "Message received", "Text · invoice question", relative=True, tone="text"
        ),
        timeline_event("+0:05", "Agent replied", "Billing agent", relative=True, tone="agent"),
        timeline_event(
            "+0:06", "Tool finished", "lookup_invoice · 380 ms · ok", relative=True, tone="tool"
        ),
        timeline_event("+0:07", "Waiting", "Caller paused", relative=True),
        timeline_event("+3:12", "Goodbye", "Resolved", relative=True, tone="ok"),
        name=name,
    )


def _datasets() -> rx.Component:
    selected = rx.client_state("live")
    samples = [
        ("help", "Help desk", "Manual", 18, "v2", "Support", "2026-12-04T12:00:00Z"),
        ("live", "GPT-Live samples", "Imported", 50, "v4", "Billing", "2026-12-02T12:00:00Z"),
        ("draft", "<em>Draft</em>", "Manual", 8, "v1", "Unassigned", "2026-11-30T12:00:00Z"),
    ]
    return card(
        data_table(
            "Datasets",
            [
                TableColumn("Dataset"),
                TableColumn("Source"),
                TableColumn("Cases", numeric=True),
                TableColumn("Version"),
                TableColumn("Used by"),
                TableColumn("Updated"),
            ],
            [
                TableRow(
                    key,
                    [
                        rx.el.strong(name),
                        source,
                        cases,
                        chip(version, size="sm"),
                        owner,
                        rx.el.span(time_display(instant, mode="date"), color=var("fg-subtle")),
                    ],
                )
                for key, name, source, cases, version, owner, instant in samples
            ],
            empty="No datasets yet",
            selected=selected.value,
            on_select=selected.set,
        ),
        title="Datasets",
    )


def _service_health() -> rx.Component:
    checked = rx.client_state("2026-12-10T22:43:00Z")

    def status(label, timestamp, state):
        return rx.flex(
            rx.el.span(label, timestamp, color=var("fg-subtle"), font_size=var("fs-12")),
            chip(state, variant="ok" if state == "Healthy" else "warn", size="sm"),
            align="center",
            gap=var("sp-8"),
            style={"@media (max-width: 560px)": {"flex_direction": "column", "align_items": "end"}},
        )

    return rx.el.div(
        card(
            row_group(
                "Services",
                list_row(
                    "i-check",
                    "Conversation service",
                    "Reachable",
                    tone="ok",
                    right=status("checked ", time_display(checked.value), "Healthy"),
                ),
                list_row(
                    "i-check",
                    "Text model",
                    rx.el.span("gpt-6.2-sol · aif-caller-int", font_family=var("mono")),
                    tone="ok",
                    right=status("checked ", time_display(checked.value), "Healthy"),
                ),
                list_row(
                    "i-warn",
                    "Voice model",
                    rx.el.span("gpt-live-1 · aif-caller-int", font_family=var("mono")),
                    tone="warn",
                    right=status(
                        "last call ",
                        time_display("2026-12-07T12:00:00Z", mode="date"),
                        "Idle 3 days",
                    ),
                ),
                variant="divided",
            ),
            title="Service health",
            subtext=rx.el.span(
                "Checked ",
                time_display(checked.value),
                " · times in ",
                time_display(checked.value, mode="zone"),
            ),
            right=button(
                "Refresh",
                icon="i-refresh",
                variant="ghost",
                size="sm",
                on_click=checked.set("2026-12-10T22:44:00Z"),
            ),
        ),
        role="group",
        aria_label="Service health",
    )


def _conversation() -> rx.Component:
    return rx.el.div(
        card(
            rx.el.div(
                tile_group(
                    "Conversation metrics",
                    "key-value",
                    ("p50", "1.2 s"),
                    ("p95", "1.6 s"),
                    ("Interrupts", "1"),
                    ("Tools", "2"),
                ),
                _session_events("Conversation timeline"),
                display="grid",
                gap=var("sp-16"),
            ),
            title=rx.el.span(time_display("2026-11-11T22:41:02Z"), " · 3 min 12 s"),
            right=rx.flex(
                chip("Voice", variant="voice", size="sm"),
                chip("Text", variant="text", size="sm"),
                gap=var("sp-6"),
                wrap="wrap",
            ),
        ),
        role="group",
        aria_label="Conversation example",
    )


def _browser_time() -> rx.Component:
    instant = rx.client_state("2026-12-31T23:00:07Z")
    return card(
        rx.el.div(
            rx.input(
                aria_label="ISO instant",
                default_value=instant.value,
                on_change=instant.set,
                width="100%",
            ),
            facts(
                ("Minute", time_display(instant.value)),
                ("Second", time_display(instant.value, mode="second")),
                ("Date", time_display(instant.value, mode="date")),
                ("Zone", time_display(instant.value, mode="zone")),
                ("Recent", time_display(instant.value, mode="recent")),
                ("Status", time_display(instant.value, mode="stamp")),
            ),
            role="group",
            aria_label="Browser time",
            display="grid",
            grid_template_columns="minmax(0, 1fr)",
            gap=var("sp-12"),
        ),
        title="Browser time",
        subtext="Enter an ISO instant with an offset. Missing or invalid times show –.",
    )


def display_section() -> rx.Component:
    return rx.el.section(
        rx.heading("Layout and data display", as_="h2", id="display-title", size="4"),
        section_label("KPI cards · four to two columns"),
        _metrics(),
        section_label("Card layouts · flush container · three to one column"),
        rx.el.div(page_container(_cards(), flush=True), data_testid="flush-example"),
        section_label("Tables · single selection"),
        _queue_grid(),
        _channel_grid(),
        section_label("Tables · read-only"),
        _read_only_tables(),
        _tiles(),
        _lists(),
        _checks_and_facts(),
        _meters_and_events(),
        _data_states(),
        _browser_time(),
        _icon_catalogue(),
        section_label("Sample compositions"),
        _datasets(),
        card_grid(_service_health(), _conversation(), columns=2),
        aria_labelledby="display-title",
        display="grid",
        grid_template_columns="minmax(0, 1fr)",
        gap=var("sp-14"),
    )
