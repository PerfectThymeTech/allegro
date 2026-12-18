"""Data boundaries for shared Console charts, independent of gallery examples."""

import pytest

from management_app.components import Share, legend, percentage_bars, sparkline, stacked_area
from management_app.components.charts import _scale


def _area(lower, upper, peak_index=None):
    return stacked_area(
        ["start", "middle", "end"],
        [("<em>Inbound</em>", "agent", lower), ("Outbound", "text", upper)],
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


@pytest.mark.parametrize("entry", [("", "voice"), ("Untrusted", "url(example)")])
def test_legend_validates_names_and_tones_without_echoing_input(entry):
    with pytest.raises(ValueError) as caught:
        legend([entry, ("Other", "text")])
    assert "Untrusted" not in str(caught.value)
    assert "url(" not in str(caught.value)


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
