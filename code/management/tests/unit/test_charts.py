"""Data boundaries for shared Console charts, independent of gallery examples."""

import pytest

from management_app.components import legend, stacked_area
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
