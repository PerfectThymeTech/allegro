"""Data boundaries for shared Console charts, independent of gallery examples."""

import subprocess

import pytest
import reflex as rx

from management_app.components import (
    Share,
    WaterfallStep,
    area_plot,
    confusion_matrix,
    heatmap,
    legend,
    percentage_bars,
    percentile_meters,
    sequence_bar,
    sparkline,
    stacked_area,
    waterfall,
)
from management_app.components.charts import _PlotFrame
from management_app.services.area_points import Area, area
from management_app.services.area_points import scale as _scale


def _area(lower, upper, peak_index=None, *, names=("<em>Inbound</em>", "Outbound")):
    return stacked_area(
        ["start", "middle", "end"],
        [(names[0], "agent", lower), (names[1], "text", upper)],
        title="Requests",
        subtitle="Per interval",
        summary="Requests by direction",
        peak_index=peak_index,
    )


@pytest.mark.parametrize("maximum", [0, 1, 4, 17, 100, 101, 2387])
def test_scale_has_headroom_and_equal_steps(maximum):
    ticks = _scale(maximum)
    assert ticks[0] == 0 and ticks[-1] > maximum >= ticks[-2]
    assert ticks[1] > 0
    assert ticks == list(range(0, ticks[-1] + 1, ticks[1]))


@pytest.mark.parametrize(
    ("lower", "upper", "index", "expected"),
    [
        ([0, 0, 0], [0, 0, 0], None, "peak 0 at start"),
        ([5, 1, 3], [1, 4, 3], None, "peak 6 at start"),
        ([5, 1, 3], [1, 4, 3], 2, "peak 6 at end"),
        ([7, 6, 1], [0, 4, 8], None, "peak 10 at middle"),
    ],
)
def test_combined_peak_and_owner_labels(lower, upper, index, expected):
    rendered = str(_area(lower, upper, index).render())
    assert expected in rendered
    assert "<em>Inbound</em>" in rendered and '"em"' not in rendered
    assert "Voice" not in rendered and "16:00" not in rendered
    assert "NaN" not in rendered and "Infinity" not in rendered


@pytest.mark.parametrize(
    ("values", "index"),
    [
        ([1, 2], None),
        ([1, 2, 3, 4], None),
        ([1, -1, 3], None),
        ([1, True, 3], None),
        ([1, 1.5, 3], None),
        ([1, float("inf"), 3], None),
        ([1, 2, 3], 0),
        ([1, 2, 3], -1),
        ([1, 2, 3], 3),
    ],
)
def test_bad_counts_or_inconsistent_peak_are_rejected(values, index):
    with pytest.raises(ValueError):
        _area(values, [0, 0, 0], index)


@pytest.mark.parametrize(
    ("times", "series"),
    [
        ("AB", [("A", "voice", [1, 2]), ("B", "text", [3, 4])]),
        (None, []),
        (["A", "B"], None),
        (["A", "B"], [None, ("B", "text", [3, 4])]),
        (["A", "B"], [("private", "voice"), ("B", "text", [3, 4])]),
        (["A", "B"], [("private", "voice", None), ("B", "text", [3, 4])]),
        (["A", "B"], [("A", "voice", b"12"), ("B", "text", [3, 4])]),
    ],
)
def test_area_rejects_malformed_axes_and_series(times, series):
    with pytest.raises(ValueError, match="^Expected") as error:
        stacked_area(times, series, title="Traffic", subtitle="Daily", summary="Traffic trend")
    assert "private" not in str(error.value)


@pytest.mark.parametrize(
    "render",
    [
        lambda: legend(None),
        lambda: legend([None, ("B", "text")]),
        lambda: legend([("private",), ("B", "text")]),
        lambda: sparkline(b"12", tone="voice", summary="Trend"),
        lambda: sparkline([1], tone="voice", decorative="false"),
        lambda: sparkline([1], tone="voice", decorative=0, summary="Trend"),
        lambda: percentage_bars([None], name="Routing"),
        lambda: percentage_bars([("private", 10)], name="Routing"),
        lambda: percentile_meters([None], name="Timing", target=1, unit="s"),
        lambda: percentile_meters([("private",)], name="Timing", target=1, unit="s"),
        lambda: waterfall(1, total_label="Time", elapsed=1, unit="s"),
        lambda: waterfall([None], total_label="Time", elapsed=1, unit="s"),
        lambda: sequence_bar(None, total_label="Time", unit="s"),
        lambda: sequence_bar([None], total_label="Time", unit="s"),
        lambda: sequence_bar([("private", 1)], total_label="Time", unit="s"),
    ],
)
def test_malformed_chart_inputs_raise_value_free_validation_errors(render):
    with pytest.raises(ValueError, match="^Expected") as error:
        render()
    assert "private" not in str(error.value)


@pytest.mark.parametrize("entry", [("", "voice"), ("Untrusted", "url(example)")])
def test_legend_validates_names_and_tones_without_echoing_input(entry):
    with pytest.raises(ValueError) as caught:
        legend([entry, ("Other", "text")])
    assert "Untrusted" not in str(caught.value)
    assert "url(" not in str(caught.value)


@pytest.mark.parametrize("names", [("Voice", "Voice"), (" Voice", "Voice ")])
@pytest.mark.parametrize(
    "render",
    [
        lambda names: legend([(names[0], "agent"), (names[1], "text")]),
        lambda names: _area([1, 2, 3], [4, 5, 6], names=names),
    ],
    ids=["legend", "stacked_area"],
)
def test_duplicate_series_names_are_rejected_without_echoing_input(render, names):
    with pytest.raises(ValueError) as caught:
        render(names)
    assert "Voice" not in str(caught.value)


def test_distinct_series_names_keep_original_text_in_legend_and_table():
    names = (" Inbound ", " Outbound ")
    rendered = str(_area([1, 2, 3], [4, 5, 6], names=names).render())
    for name in names:
        assert rendered.count(name) == 2


@pytest.mark.parametrize(
    ("values", "path"),
    [
        ([0, 0, 0], "M0,50 50,50 100,50"),
        ([42, 42], "M0,50 100,50"),
        ([-5, 15, 0], "M0,100 50,0 100,75"),
        ([11, 10, 12], "M0,50 50,100 100,0"),
    ],
)
def test_sparkline_fits_the_range_and_exposes_the_owner_summary(values, path):
    rendered = str(sparkline(values, tone="agent", summary="New trend").render())
    assert path in rendered and "fillOpacity" in rendered
    assert 'role:"img"' in rendered and "New trend" in rendered


def test_single_decorative_observation_is_a_point_without_an_accessible_name():
    rendered = str(sparkline([13], tone="text", decorative=True).render())
    assert "circle" in rendered and "aria-hidden" in rendered
    assert "aria-label" not in rendered and 'role:"img"' not in rendered


def test_a_line_from_the_server_keeps_its_points_and_text_at_full_width():
    rendered = str(
        sparkline(rx.Var("state.line"), tone="agent", summary=rx.Var("state.text")).render()
    )
    assert "state.line" in rendered and 'role:"img"' in rendered
    assert '"aria-label":state.text' in rendered and 'width:"100%"' in rendered
    # A closing segment without length lets the round cap draw a single point as a dot.
    assert "l0,0" in rendered and 'strokeLinecap:"round"' in rendered


def test_a_line_from_the_server_needs_text_unless_it_is_decorative():
    with pytest.raises(ValueError):
        sparkline(rx.Var("state.line"), tone="agent")
    assert "aria-label" not in str(
        sparkline(rx.Var("state.line"), tone="agent", decorative=True).render()
    )


@pytest.mark.parametrize(
    ("lower", "upper", "peak", "at", "height"),
    [
        ([3, 1, 0], [1, 1, 1], "peak 4 at 00:00", "0%", "80%"),
        ([0, 1, 0], [0, 1, 1500], "peak 1,500 at 02:00", "100%", "75%"),
    ],
)
def test_area_points_mark_a_peak_at_either_end(lower, upper, peak, at, height):
    drawn = area(["00:00", "01:00", "02:00"], lower, upper)
    assert drawn["peak"]["instant"] == ""
    assert (drawn["peak"]["text"], drawn["peak_at"], drawn["peak_height"]) == (peak, at, height)
    assert [mark["at"] for mark in drawn["times"]] == ["0%", "50%", "100%"]


def test_a_series_at_zero_throughout_leaves_its_line_on_the_axis_or_on_the_other():
    voice_only = area(["a", "b"], [3, 1], [0, 0])
    assert voice_only["lower"] == voice_only["upper"]
    text_only = area(["a", "b"], [0, 0], [3, 1])
    assert text_only["lower"] == "0,100 100,100" != text_only["upper"]
    assert [(row["lower"], row["total"]) for row in text_only["rows"]] == [("0", "3"), ("0", "1")]


def test_the_area_from_page_state_draws_the_same_chart_and_table():
    plot = area_plot(
        rx.Var("state.area").to(dict),
        [("Voice", "voice"), ("Text", "text")],
        title="Voice and text",
        summary=rx.Var("state.summary").to(dict),
    )
    rendered = str(plot.render())
    assert 'state.summary?.["text"]' in rendered and 'role:"img"' in rendered
    for name in Area.__annotations__:
        assert f'state.area?.["{name}"]' in rendered
    for text in ("Show data", "Voice and text data", "Time", "Total"):
        assert text in rendered


def test_plot_refits_ticks_when_labels_grow_and_shrink_at_the_same_plot_width():
    check = """
        import assert from "node:assert/strict";

        const ticks = Array.from({length: 3}, () => ({offsetWidth: 24, style: {}}));
        const plot = {clientWidth: 180, querySelectorAll: () => ticks};
        const useRef = () => ({current: plot});
        const useLayoutEffect = effect => effect();
        const createElement = () => null;
        let notify, scheduled;
        const clearTimeout = () => { scheduled = undefined; };
        const setTimeout = callback => { scheduled = callback; };
        const observed = new Set();
        class ResizeObserver {
            constructor(callback) { notify = callback; }
            observe(element) { observed.add(element); }
        }

        AllegroPlotFrame({children: []});
        const middle = ticks[1];
        assert.equal(middle.style.visibility, "visible");
        for (const [width, visibility] of [[36, "hidden"], [24, "visible"]]) {
            middle.offsetWidth = width;
            if (observed.has(middle)) notify([{target: middle}]);
            scheduled?.();
            assert.equal(middle.style.visibility, visibility);
        }
    """
    script = "\n".join([*_PlotFrame.create().add_custom_code(), check])
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stderr


def test_shares_from_page_state_name_every_row():
    rendered = str(percentage_bars(rx.Var("state.rows").to(list), name="Routing").render())
    assert "state.rows" in rendered and '"aria-label":"Routing"' in rendered
    assert "var(--agent)" in rendered and "var(--fg-muted)" in rendered
    with pytest.raises(ValueError):
        percentage_bars(rx.Var("state.rows").to(list), name=" ")


@pytest.mark.parametrize("values", [[], [True], ["1"], [float("nan")], [1, float("-inf")]])
def test_invalid_sparkline_observations(values):
    with pytest.raises(ValueError):
        sparkline(values, tone="voice", summary="Trend")


@pytest.mark.parametrize("summary", [None, "", "   "])
def test_informative_sparkline_requires_text(summary):
    with pytest.raises(ValueError):
        sparkline([1], tone="voice", summary=summary)


def test_shares_keep_independent_percentages_and_visible_warning():
    bars = percentage_bars(
        [
            Share("New channel", 0),
            Share("Second", 100, tone="tool"),
            Share("Changed", 12.75, tone="warn", warning="Above budget"),
        ],
        name="Channels",
    )
    rendered = str(bars.render())
    for text in ("New channel 0%", "Second 100%", "Changed 12.75%", "Above budget"):
        assert text in rendered
    tracks = [item.children[0].children[1].children[0] for item in bars.children]
    assert not tracks[0].children
    assert [str(track.children[0].style["width"]) for track in tracks[1:]] == ['"100%"', '"12.75%"']
    assert "var(--surface-3)" in rendered


@pytest.mark.parametrize("percent", [-1, 100.1, True, "20", float("nan"), float("inf")])
def test_invalid_shares_are_not_silently_clamped(percent):
    with pytest.raises(ValueError):
        percentage_bars([Share("Channel", percent)], name="Channels")


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [Share(" ", 1)],
        [Share("Channel", 1, tone="url(example)")],
        [Share("Channel", 1, warning=" ")],
        [Share("Channel", 1, tone="warn")],
    ],
)
def test_percentage_bars_require_named_rows_and_explicit_warnings(rows):
    with pytest.raises(ValueError):
        percentage_bars(rows, name="Channels")


def test_percentiles_use_one_scale_and_only_flag_values_above_target():
    result = percentile_meters(
        [("First", 0), ("Median", 2), ("High", 2.00001), ("Last", 4)],
        target=2,
        unit="ms",
        name="Service times",
    )
    rows = result.children[0].children
    assert "Marker shows the 2 ms target" in str(result.children[1].render())
    assert ["above target" in str(row.render()) for row in rows] == [False, False, True, True]
    assert "High 2.00001 ms" in str(rows[2].render())
    for row in rows:
        assert "50% - 1px" in str(row.render())
    assert "var(--voice)" in str(rows[1].render())
    assert "var(--warn)" in str(rows[2].render())
    below = percentile_meters([("First", 2)], name="Fast", target=8, unit="s")
    assert "25%" in str(below.render()) and "100% - 1px" in str(below.render())


def test_percentiles_from_page_state_mark_rows_above_target_and_keep_one_without_a_value():
    result = percentile_meters(
        rx.Var("state.percentiles"),
        marker=rx.Var("state.marker"),
        name="Waiting times",
        target=2.0,
        unit="s",
    )
    drawn = str(result.children[0].render())
    assert "state.percentiles" in drawn and "state.marker" in drawn
    assert """["above"]""" in drawn and "var(--warn)" in drawn and "var(--voice)" in drawn
    # The row itself says what is missing, so its words never depend on a bar.
    assert """["text"]""" in drawn and """["percent"]""" in drawn
    assert "Marker shows the 2.0 s target" in str(result.children[1].render())
    with pytest.raises(ValueError):
        percentile_meters(rx.Var("state.percentiles"), name="Waiting times", target=2.0, unit="s")


def test_waterfall_accepts_decimal_boundaries_and_keeps_elapsed_separate():
    result = waterfall(
        [
            WaterfallStep("First", 0, 0.3),
            WaterfallStep("Nested", 0.1, 0.2, nested=True),
            WaterfallStep("End", 0.3, 0),
        ],
        elapsed=0.3,
        total_label="Elapsed",
        unit="s",
    )
    rendered = str(result.render())
    assert rendered.index("First") < rendered.index("Nested") < rendered.index("End")
    nested = str(result.children[0].children[1].render())
    assert "Substep: Nested 0.2 s" in nested and "start 0.1 s" in nested
    assert "Elapsed 0.3 s" in rendered


def test_sequence_sums_decimal_durations_and_keeps_zero_in_legend_only():
    result = sequence_bar(
        [("A", 0.1, "voice"), ("Instant", 0, "agent"), ("B", 0.2, "voice")],
        total_label="Total",
        unit="s",
    )
    assert "Total 0.3 s" in str(result.render())
    assert "Instant 0 s" in str(result.render())
    assert len(result.children[1].children) == 2


@pytest.mark.parametrize("bad", [-1, True, float("nan"), float("inf"), "private"])
def test_invalid_timings_are_rejected_without_echoing_values(bad):
    for render in (
        lambda: percentile_meters([("A", bad)], name="Group", target=1, unit="s"),
        lambda: percentile_meters([("A", 1)], name="Group", target=bad, unit="s"),
        lambda: waterfall([WaterfallStep("A", bad, 0)], total_label="Total", elapsed=1, unit="s"),
        lambda: waterfall([WaterfallStep("A", 0, bad)], total_label="Total", elapsed=1, unit="s"),
        lambda: waterfall([WaterfallStep("A", 0, 0)], total_label="Total", elapsed=bad, unit="s"),
        lambda: sequence_bar([("A", bad, "text")], total_label="Total", unit="s"),
    ):
        with pytest.raises(ValueError) as caught:
            render()
        assert "private" not in str(caught.value)


@pytest.mark.parametrize(
    "render",
    [
        lambda: percentile_meters([], name="Group", target=1, unit="s"),
        lambda: percentile_meters([("A", 1)], name="Group", target=0, unit="s"),
        lambda: percentile_meters([(" ", 1)], name="Group", target=1, unit="s"),
        lambda: waterfall([], total_label="Total", elapsed=1, unit="s"),
        lambda: waterfall([WaterfallStep("A", 0, 0)], total_label="Total", elapsed=0, unit="s"),
        lambda: waterfall([WaterfallStep("A", 2, 3)], total_label="Total", elapsed=4, unit="s"),
        lambda: waterfall([WaterfallStep("A", 5, 0)], total_label="Total", elapsed=4, unit="s"),
        lambda: waterfall(
            [WaterfallStep("A", 0, 1, "bad")], total_label="Total", elapsed=4, unit="s"
        ),
        lambda: sequence_bar([], total_label="Total", unit="s"),
        lambda: sequence_bar([("A", 0, "voice")], total_label="Total", unit="s"),
        lambda: sequence_bar([("A", 1, "url(example)")], total_label="Total", unit="s"),
        lambda: sequence_bar([("A", 1, "text")], total_label="Total", unit=" "),
        lambda: sequence_bar(
            [("A", 1e308, "agent"), ("B", 1e308, "agent")], total_label="Total", unit="s"
        ),
    ],
)
def test_latency_rejects_invalid_groups_scales_and_intervals(render):
    with pytest.raises(ValueError):
        render()


def _coverage(counts):
    return heatmap(
        ["Renewals", "Returns"],
        [("Written", "text"), ("Spoken", "voice")],
        counts,
        name="Channel coverage",
    )


def _agreement(counts):
    return confusion_matrix(
        ["Model: yes", "Model: no"],
        ["Reviewer: yes", "Reviewer: no"],
        counts,
        name="Decision comparison",
    )


def test_all_zero_coverage_has_only_untinted_gaps():
    rendered = str(_coverage([[0, 0], [0, 0]]).render())
    assert rendered.count('title:"No cases yet"') == 4
    assert rendered.count("dashed") == 4
    assert "opacity" not in rendered


def test_coverage_tint_scales_relative_to_the_largest_count_across_sources():
    def backgrounds(counts):
        table = _coverage(counts).children[0]
        return [
            cell.children[0].style
            for row in table.children[1].children
            for cell in row.children[1:]
        ]

    original = backgrounds([[3, 1], [6, 12]])
    scaled = backgrounds([[6, 2], [12, 24]])
    opacities = [float(str(layer["opacity"])) for layer in original]
    assert opacities == [float(str(layer["opacity"])) for layer in scaled]
    assert 0 < opacities[1] < opacities[0] < opacities[2] < opacities[3] < 1
    assert "var(--text)" in str(original[0]["background"])
    assert "var(--voice)" in str(original[1]["background"])


def test_live_coverage_keeps_the_gap_marking_and_the_tint():
    rows = rx.Var("live.rows").to(list[str])
    counts = rx.Var("live.counts").to(list[list[int]])
    rendered = str(
        heatmap(rows, [("Written", "text"), ("Spoken", "voice")], counts, name="Live").render()
    )
    # Each source has one cell that is either a gap or tinted relative to the largest count.
    assert rendered.count('title:"No cases yet"') == rendered.count("dashed") == 2
    assert rendered.count("Math.max") == rendered.count('["opacity"]') == 2
    assert "var(--text)" in rendered and "var(--voice)" in rendered
    with pytest.raises(ValueError):
        heatmap(rows, [], counts, name="Live")


def test_agreement_depends_on_position_not_value_or_owner_text():
    table = _agreement([[0, 9], [9, 0]]).children[0]
    assert "Model: yes" in str(table.render()) and "Reviewer: no" in str(table.render())
    cells = [cell for row in table.children[1].children for cell in row.children[1:]]
    assert ["disagree" in str(cell.render()) for cell in cells] == [False, True, True, False]
    assert all("agree" in str(cell.render()) for cell in cells)
    assert "No cases yet" not in str(table.render())


@pytest.mark.parametrize("factory", [_coverage, _agreement])
@pytest.mark.parametrize(
    "counts",
    [
        None,
        [],
        [[1, 2]],
        [[1, 2], [3]],
        [[1, 2], [3, 4, 5]],
        [[1, 2], [3, -1]],
        [[1, False], [3, 4]],
        [[1.5, 2], [3, 4]],
        [[1, 2], [3, "private"]],
        [[1, 2], None],
    ],
)
def test_count_tables_reject_malformed_counts_without_echoing_values(factory, counts):
    with pytest.raises(ValueError) as error:
        factory(counts)
    assert "private" not in str(error.value)


@pytest.mark.parametrize(
    "render",
    [
        lambda: heatmap([], [("A", "voice")], [], name="Coverage"),
        lambda: heatmap(["A"], [], [[]], name="Coverage"),
        lambda: heatmap(["A"], [("B", "url(example)")], [[3]], name="Coverage"),
        lambda: heatmap(["A"], [None], [[3]], name="Coverage"),
        lambda: heatmap(["A"], [("B",)], [[3]], name="Coverage"),
        lambda: heatmap("A", [("B", "agent")], [[3]], name="Coverage"),
        lambda: heatmap([" "], [("B", "agent")], [[3]], name="Coverage"),
        lambda: heatmap(["A"], [("", "agent")], [[3]], name="Coverage"),
        lambda: confusion_matrix(["A"], ["B", "C"], [[2, 1]], name="Agreement"),
        lambda: confusion_matrix(["A", "B"], ["C"], [[2], [1]], name="Agreement"),
        lambda: confusion_matrix(["A", "B"], "CD", [[1, 2], [3, 4]], name="Agreement"),
        lambda: confusion_matrix(["A", "B"], ["C", "D"], [[1, 2], [3, 4]], name=" "),
    ],
)
def test_count_tables_require_named_axes_valid_tones_and_two_outcomes(render):
    with pytest.raises(ValueError):
        render()
