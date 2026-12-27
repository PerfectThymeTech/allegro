"""Shared display primitives and the fixture-only component gallery."""

import asyncio
import json
from math import inf, nan
from typing import get_args
from unittest.mock import AsyncMock, Mock

import pytest
import reflex as rx

from management_app import components
from management_app.components import (
    IconName,
    KpiDelta,
    MeterSegment,
    TableColumn,
    TableRow,
    card,
    check_row,
    data_table,
    facts,
    fallback_icon,
    icon,
    icon_tile,
    kpi_card,
    list_row,
    meter,
    new_row,
    page_container,
    page_header,
    row_group,
    selectable_row,
)
from management_app.components.frame import page_content
from management_app.components.icons import ICONS
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.overview import OverviewState
from management_app.state.settings import SettingsState
from management_app.state.status import StatusState
from tests.icon_reference import DESIGN_NAMES, assert_design_drawings


def test_gallery_is_fixture_only(editor_test_app):
    from management_app.management_app import export_app

    assert export_app().router("/gallery") is None
    assert editor_test_app.app.router("/gallery") == "gallery"
    assert not editor_test_app.app.get_load_events("/gallery")


def _elements(node, tag):
    if node.get("name") == f'"{tag}"':
        yield node
    for child in node.get("children", []):
        yield from _elements(child, tag)


@pytest.mark.parametrize(
    ("owner", "message"),
    [
        (ConfigurationEditorState, "Configuration unavailable"),
        (SettingsState, "Settings unavailable"),
        (StatusState, "Status unavailable"),
    ],
)
def test_page_content_preserves_owner_content_safe_copy_and_retry(monkeypatch, owner, message):
    service = Mock(side_effect=RuntimeError("HTTP 503, trace-private, request-private"))
    monkeypatch.setattr(owner, "_services", service)
    if owner is StatusState:  # It reads in the background and tells the Overview.
        monkeypatch.setattr(owner, "__aenter__", AsyncMock(), raising=False)
        monkeypatch.setattr(owner, "__aexit__", AsyncMock(return_value=None), raising=False)
        monkeypatch.setattr(
            owner, "get_state", AsyncMock(return_value=OverviewState(_reflex_internal_init=True))
        )
    state = owner(_reflex_internal_init=True)

    async def load():
        async for _ in owner.load.fn(state):
            assert state.loading and not state.error

    asyncio.run(load())
    service.assert_called_once()
    assert not state.loading and state.error == message
    content = rx.el.input(default_value="Retained edit")
    area = page_content(
        loading=owner.loading,
        error=rx.Var.create(state.error),
        on_retry=owner.load,
        content=content,
    )
    assert area.children[-1] is content
    rendered = str(area)
    assert message in rendered and "private" not in rendered and "503" not in rendered
    assert '"data-testid":"page-loading"' in rendered and 'role:"status"' in rendered
    assert '"data-testid":"page-error"' in rendered and 'role:"alert"' in rendered
    assert rendered.count('aria-label":"Retry"') == 1
    assert "allegro-button-default allegro-size-sm" in rendered
    assert rendered.count(f'"{owner.get_full_name()}.load"') == 1


def test_card_loading_uses_the_same_delay_with_a_decorative_spinner():
    area = page_content(
        loading=StatusState.loading,
        error=StatusState.error,
        on_retry=StatusState.load,
        content=rx.el.div(),
        card_sized=True,
    )
    delayed = area.children[0]
    assert "delay:1000" in delayed.render()["props"]
    assert '"aria-hidden":"true"' in str(delayed)
    assert '"Loading"' in str(delayed)


@pytest.mark.parametrize("state", ["warning", "done", "pending"])
def test_check_state_is_text_even_when_the_symbol_is_hidden(state):
    for detail in (None, rx.Var.create("Last run")):
        row = check_row(state, "Validation", detail=detail).render()
        (symbol,) = _elements(row, "svg")
        assert '"aria-hidden":"true"' in symbol["props"]
        assert state.title() in str(row) and "Validation" in str(row)
        assert ("Last run" in str(row)) == (detail is not None)


def test_facts_preserve_order_and_accept_text_and_control_slots():
    root = facts(
        ("Retention", rx.Var.create("30 days")),
        ("Access", rx.el.span("Private")),
        ("Reference", rx.el.button("Copy")),
    ).render()
    (definition_list,) = _elements(root, "dl")
    terms = list(_elements(definition_list, "dt"))
    values = list(_elements(definition_list, "dd"))
    assert len(terms) == len(values) == 3
    for term, value, name, text in zip(
        terms,
        values,
        ["Retention", "Access", "Reference"],
        ["30 days", "Private", "Copy"],
        strict=True,
    ):
        assert name in str(term) and text in str(value)
    assert len(list(_elements(values[-1], "button"))) == 1


def test_row_controls_are_siblings_not_nested_actions():
    owner = rx.client_state("a")
    root = row_group(
        "Profiles",
        list_row("i-user", "Owner", "Active", right=rx.el.button("Edit")),
        selectable_row("i-user", "Ada", "Agent", key="a", selected="a", on_select=owner.set),
        new_row("New profile", on_click=owner.set("new")),
    ).render()
    (group,) = _elements(root, "ul")
    items = list(_elements(group, "li"))
    assert len(items) == 3
    for item, name in zip(items, ["Edit", "Ada", "New profile"], strict=True):
        (button,) = _elements(item, "button")
        assert name in str(button)
        assert not list(_elements(button, "a"))
    assert "aria-pressed" not in str(items[0]) + str(items[2])
    assert '"aria-pressed":true' in str(items[1])


def test_read_only_table_pairs_scoped_headers_and_cells_in_order():
    root = data_table(
        "Summary",
        [TableColumn("Queue"), TableColumn("Calls", numeric=True)],
        [TableRow("billing", [rx.el.strong("Billing"), rx.Var.create("42")])],
        empty="No queues",
    ).render()
    (table,) = _elements(root, "table")
    assert '"aria-label":"Summary"' in table["props"]
    headers = list(_elements(table, "th"))
    assert all('scope:"col"' in th["props"] for th in headers)
    cells = list(_elements(table, "td"))
    assert len(headers) == len(cells) == 2
    assert "Queue" in str(headers[0]) and "Billing" in str(cells[0])
    assert "Calls" in str(headers[1]) and "42" in str(cells[1])
    assert "aria-selected" not in str(table) and "tabIndex" not in str(table)
    assert "No queues" not in str(table)


def test_table_rejects_missing_columns_and_mismatched_cells():
    with pytest.raises(ValueError, match="column"):
        data_table("Queues", [], [], empty="No queues")
    for cells in ([], ["Billing", "42"]):
        with pytest.raises(ValueError, match="cell"):
            data_table("Queues", [TableColumn("Queue")], [TableRow("a", cells)], empty="None")


@pytest.mark.parametrize("selectable", [False, True])
def test_empty_table_has_one_spanning_message_and_no_selectable_row(selectable):
    options = {"on_select": rx.client_state("").set} if selectable else {}
    root = data_table(
        "Queues",
        [TableColumn("Queue"), TableColumn("Calls")],
        [],
        empty="No queues yet",
        **options,
    ).render()
    (cell,) = _elements(root, "td")
    assert "colSpan:2" in cell["props"] and "No queues yet" in str(cell)
    (body,) = _elements(root, "tbody")
    assert "aria-selected" not in str(body) and "tabIndex" not in str(body)
    assert "onClick" not in str(body)


def test_grid_reflects_stable_keys_across_reorder_and_removal():
    first, second = TableRow("a", ["Billing"]), TableRow("b", ["Support"])
    owner = rx.client_state("")

    def grid(rows, selected=None):
        return data_table(
            "Queues",
            [TableColumn("Queue")],
            rows,
            empty="No queues",
            selected=selected,
            on_select=owner.set,
        ).render()

    for rows, selected in (([first, second], None), ([second, first], "b"), ([first], "b")):
        (body,) = _elements(grid(rows, selected), "tbody")
        for row, rendered in zip(rows, _elements(body, "tr"), strict=True):
            assert f'key:"{row.key}"' in rendered["props"]
            assert f'"aria-selected":{json.dumps(row.key == selected)}' in rendered["props"]
    with pytest.raises(ValueError, match="unique"):
        grid([first, first])


def test_page_header_keeps_inline_items_and_actions_outside_the_heading():
    header = page_header(
        rx.Var.create("Overview"),
        inline=rx.el.span("Preview"),
        subtitle="Today",
        actions=[rx.el.button("Edit"), rx.el.button("Save")],
    )
    root = page_container(header).render()
    (heading,) = _elements(root, "h1")
    assert "Overview" in str(heading) and "Preview" not in str(heading)
    page = str(root)
    assert page.index("Overview") < page.index("Preview") < page.index("Today")
    assert page.index("Today") < page.index("Edit") < page.index("Save")
    assert '"button"' not in str(page_header("Overview").render())


def test_page_container_inset_shrinks_only_vertically_in_compact():
    assert "var(--v-18) 24px var(--v-20)" in str(page_container().render())


def test_card_slots_and_optional_header():
    body = rx.el.p("Details")
    plain = card(body)
    assert len(plain.children) == 1
    assert '"h2"' not in str(plain.render())
    assert "Details" in str(plain.render())

    full = card(
        body,
        title="Health",
        tile=icon_tile("i-check", tone="ok"),
        subtext=rx.Var.create("Checked just now"),
        right=rx.el.button("Refresh"),
    )
    header, content = full.children
    rendered = str(header.render())
    assert rendered.count('"h2"') == 1
    assert rendered.index('"svg"') < rendered.index("Health") < rendered.index("Checked just now")
    assert "Refresh" in rendered and "Details" not in rendered
    assert "Details" in str(content.render())
    assert '"h2"' in str(card(body, title="Health").render())


@pytest.mark.parametrize("direction,arrow", [("up", "▲"), ("down", "▼")])
@pytest.mark.parametrize("judgement,ink", [("better", "ok"), ("worse", "danger")])
def test_kpi_judgement_is_independent_of_direction(direction, arrow, judgement, ink):
    result = kpi_card(
        "Latency",
        "1.2 s",
        "i-clock",
        delta=KpiDelta(direction, "0.2 s", judgement, "vs. yesterday"),
        sparkline=rx.el.span("Trend"),
    )
    rendered = str(result.render())
    assert f"var(--{ink}-ink)" in rendered
    assert f"{direction} 0.2 s, {judgement}" in rendered
    assert "vs. yesterday" in rendered and "Trend" in rendered
    assert any(
        '"aria-hidden":"true"' in span["props"]
        and {"contents": json.dumps(f"{arrow} 0.2 s, {judgement}")} in span["children"]
        for span in _elements(result.render(), "span")
    )


@pytest.mark.parametrize("direction,arrow", [("up", "▲ "), ("down", "▼ ")])
def test_a_neutral_change_has_a_direction_but_no_judgement(direction, arrow):
    result = kpi_card(
        "Conversations",
        "12",
        "i-conv",
        delta=KpiDelta(direction, "8%", "neutral", "vs. yesterday"),
        line=rx.el.span("Trend"),
    ).render()
    rendered = str(result)
    assert any(
        {"contents": json.dumps(f"{arrow}8%")} in span["children"]
        for span in _elements(result, "span")
    )
    assert f"{direction} 8%" in rendered
    assert not any(word in rendered for word in ("better", "worse", "ok-ink", "danger-ink"))
    assert rendered.index("vs. yesterday") < rendered.index("Trend")


def test_no_change_is_plain_text():
    delta = KpiDelta("", "No change", "neutral", "vs. yesterday")
    rendered = str(kpi_card("Conversations", "12", "i-conv", delta=delta).render())
    assert "No change" in rendered and "vs. yesterday" in rendered
    assert not any(sign in rendered for sign in ("▲", "▼", r"\u25b2", r"\u25bc", "better"))


def test_a_change_known_only_at_run_time_covers_every_case():
    words = {name: rx.Var(name) for name in ("direction", "amount", "judgement", "comparison")}
    rendered = str(kpi_card("Conversations", "12", "i-conv", delta=KpiDelta(**words)).render())
    for expected in ("better", "worse", "ok-ink", "danger-ink", "up ", "down ", "amount"):
        assert expected in rendered


def test_kpi_without_delta_has_no_implied_trend():
    rendered = str(kpi_card("Live now", rx.Var.create("12"), "i-status").render())
    assert "Live now" in rendered and "12" in rendered
    assert not any(word in rendered for word in ("better", "worse", r"\u25b2", r"\u25bc"))


def test_registry_matches_every_original_drawing():
    assert set(get_args(IconName)) == set(ICONS) == set(DESIGN_NAMES)
    drawings = {}
    for name in DESIGN_NAMES:
        shapes = []
        for child in icon(name).render()["children"]:
            attrs = dict(prop.split(":", 1) for prop in child["props"])
            shapes.append((json.loads(child["name"]), {k: json.loads(v) for k, v in attrs.items()}))
        drawings[name] = shapes
    assert_design_drawings(drawings)


@pytest.mark.parametrize("size,stroke", [(11, 2.2), (14, 1.75), (18, 1.75), (22, 1.75)])
def test_design_and_fallback_icon_sizes_and_paint(size, stroke):
    for name in DESIGN_NAMES:
        svg = icon(name, size=size).render()
        assert svg["name"] == '"svg"'
        assert {
            'viewBox:"0 0 24 24"',
            f"height:{size}",
            f"width:{size}",
            'stroke:"currentColor"',
            f"strokeWidth:{stroke}",
            'strokeLinecap:"round"',
            'strokeLinejoin:"round"',
            'fill:"none"',
            '"aria-hidden":"true"',
        } <= set(svg["props"])
    fallback = fallback_icon("coffee", size=size).render()
    assert fallback["name"] == "LucideCoffee"
    assert {f"size:{size}", f"strokeWidth:{stroke}", '"aria-hidden":"true"'} <= set(
        fallback["props"]
    )


def test_icon_defaults_and_explicit_fallback_only():
    assert {"width:18", 'fill:"currentColor"'} <= set(icon("i-stop", filled=True).render()["props"])
    for name in ("coffee", "i-missing", "<svg onload=alert(1)>", "https://example.invalid/"):
        assert icon(name).render() == {"name": "Fragment", "props": [], "children": []}
    for name in (*DESIGN_NAMES, "phone", "i-missing", "not-an-icon", "<svg>"):
        with pytest.raises(ValueError):
            fallback_icon(name)
    with pytest.raises(ValueError):
        icon("i-user", size=13)


@pytest.mark.parametrize("size,radius,inner", [(28, 8, 14), (30, 9, 14), (42, 12, 22)])
def test_icon_tile_uses_tone_and_size_tokens(size, radius, inner):
    for tone in ("ok", "warn", "voice", "danger", "agent", "text", "tool", "neutral"):
        tile = icon_tile("i-clock", tone=tone, size=size)
        ink, fill = ("fg-2", "surface-3") if tone == "neutral" else (f"{tone}-ink", f"{tone}-soft")
        style = str(tile.render()["props"])
        for value in (f"{size}px", f"var(--r-{radius})", f"var(--{ink})", f"var(--{fill})"):
            assert value in style
        assert f"width:{inner}" in tile.children[0].render()["props"]


def test_timeline_keeps_owner_order_and_formats_only_absolute_times():
    instant = rx.Var.create("2026-11-11T22:41:02Z")
    root = components.timeline(
        components.timeline_event(instant, "Session started", "Voice · R13", tone="voice"),
        components.timeline_event(
            rx.Var.create("+0:04"),
            "Tool finished",
            "lookup_invoice · 380 ms · ok",
            relative=True,
            tone="tool",
        ),
    ).render()
    (ordered,) = _elements(root, "ol")
    start, tool = _elements(ordered, "li")
    for row, clock, title, detail in (
        (start, "2026-11-11T22:41:02Z", "Session started", "Voice · R13"),
        (tool, "+0:04", "Tool finished", "lookup_invoice · 380 ms · ok"),
    ):
        stamp, dot, event = row["children"]
        assert clock in str(stamp)
        assert '"aria-hidden":"true"' in dot["props"]
        assert not dot["children"]
        assert [part["children"] for part in event["children"]] == [
            [{"contents": json.dumps(title)}],
            [{"contents": json.dumps(detail)}],
        ]
    assert "CallerTime" in str(start) and 'mode:"second"' in str(start)
    assert "CallerTime" not in str(tool)


def test_audit_log_keeps_sentences_and_times_in_supplied_order_with_decorative_icons():
    root = components.audit_log(
        components.audit_row("2026-11-11T22:43:00Z", "i-user", "You changed the timeout."),
        components.audit_row("2026-11-11T22:41:00Z", "i-quality", rx.Var.create("Review passed.")),
    ).render()
    (audit,) = _elements(root, "ul")
    assert '"aria-label":"Audit log"' in audit["props"]
    rows = list(_elements(audit, "li"))
    for row, clock, sentence in zip(
        rows,
        ["22:43:00Z", "22:41:00Z"],
        ["You changed the timeout.", "Review passed."],
        strict=True,
    ):
        assert str(row).index(clock) < str(row).index(sentence)
        assert "CallerTime" in str(row) and 'mode:"minute"' in str(row)
        (symbol,) = _elements(row, "svg")
        assert '"aria-hidden":"true"' in symbol["props"]


def test_meter_clamps_segments_in_order_and_preserves_the_actual_value():
    segments = [MeterSegment(p) for p in (-5, nan, 40, inf, 90, 10)]
    result = meter("140%", segments)
    assert "140%" in str(result.render())
    drawing = result.children[1]
    assert drawing.custom_attrs["aria-hidden"] == "true"
    track = drawing.children[0]
    assert [str(child.style["width"]) for child in track.children] == ['"40%"', '"60%"']
    assert "var(--agent)" in str(track.render())
    assert "var(--surface-3)" in str(track.render())


def test_meter_handles_absence_zero_nonfinite_targets_and_low_contrast_opacity():
    segments = [MeterSegment(50, "warn", 0.5), MeterSegment(20, "text", 0.8)]
    missing = meter(None, segments, target=10)
    assert "No value" in str(missing.render())
    assert len(missing.children[1].children) == 1
    assert not missing.children[1].children[0].children
    assert "0%" in str(meter("0%", []).render())
    for target in (None, nan, inf, -inf):
        drawing = meter("70%", segments, target=target).children[1]
        assert len(drawing.children) == 1
        warn, text = drawing.children[0].children
        assert float(str(warn.style["opacity"])) == 1
        assert float(str(text.style["opacity"])) == 0.8


def test_reactive_meter_keeps_nonfinite_literals_out_of_styles():
    result = meter(
        rx.Var.create("45%"),
        [MeterSegment(rx.Var.create(25)), MeterSegment(inf), MeterSegment(20, "muted", nan)],
        target=rx.Var.create(80),
    )
    rendered = str(result.render())
    assert "Infinity" not in rendered and "NaN" not in rendered
    assert "45%" in rendered and "No value" in rendered
    assert "var(--fg-muted)" in rendered
    assert len(result.children[1].children[0].children) == 2


@pytest.mark.parametrize("target,percent", [(-5, 0), (0, 0), (37.5, 37.5), (100, 100), (130, 100)])
def test_meter_target_stays_inside_the_track(target, percent):
    for height in (6, 7, 8):
        drawing = meter("50%", [MeterSegment(50)], height=height, target=target).children[1]
        assert str(drawing.style["height"]) == f'"{height}px"'
        marker = drawing.children[1]
        assert str(marker.style["left"]) == f'"clamp(0px, {percent}% - 1px, 100% - 2px)"'
        assert str(marker.style["width"]) == '"2px"'
        assert str(marker.style["top"]) == str(marker.style["bottom"]) == '"-3px"'
