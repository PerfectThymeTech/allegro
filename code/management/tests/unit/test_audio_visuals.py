"""Clip geometry, activity labels and privacy at the component boundary."""

import logging
import weakref

import pytest

from management_app.components import clip_waveform, live_wave, typing_dots


@pytest.mark.parametrize(("count", "compact"), [(32, True), (66, False), (120, False)])
def test_clip_preserves_order_and_count(count, compact):
    peaks = ([0, 0.5, 1, 0.25] * 30)[:count]
    clip = clip_waveform(peaks, "2:34", compact=compact)
    bars = clip.children[0]
    assert len(bars.children) == count
    assert str(bars.style["height"]) == ('"16px"' if compact else '"22px"')
    assert [str(bar.style["height"]) for bar in bars.children] == (
        ['"0%"', '"50%"', '"100%"', '"25%"'] * 30
    )[:count]
    assert clip.render() == clip_waveform(peaks, "2:34", compact=compact).render()
    assert str(clip.render()).count("2:34") == 1


def test_empty_clip_only_shows_duration():
    clip = clip_waveform([], "No recording")
    assert len(clip.children) == 1
    assert "No recording" in str(clip.render())


@pytest.mark.parametrize(
    "invalid",
    [[0] * 121, [float("nan")], [float("inf")], [-0.01], [1.01], [True], ["0"], [None], None],
    ids=["long", "nan", "infinite", "negative", "above-one", "boolean", "text", "null", "absent"],
)
def test_invalid_peaks_are_rejected_without_values(invalid):
    with pytest.raises(ValueError, match="^Invalid clip peaks$"):
        clip_waveform(invalid, "Duration")


@pytest.mark.parametrize("reject", [False, True])
def test_peaks_are_not_logged_stored_or_retained(reject, caplog, capsys, tmp_path, monkeypatch):
    class Peaks(list):
        pass

    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    peaks = Peaks([0.123456789])
    reference = weakref.ref(peaks)
    if reject:
        peaks.append(-1)
        with pytest.raises(ValueError, match="^Invalid clip peaks$"):
            clip_waveform(peaks, "Duration")
    else:
        clip = clip_waveform(peaks, "Duration")
        assert "0.123456789" not in str(clip.render())
    del peaks
    assert reference() is None
    assert not any(tmp_path.iterdir())
    out, err = capsys.readouterr()
    assert "0.123456789" not in caplog.text + out + err


@pytest.mark.parametrize("label", [" ", None])
def test_duration_and_activity_require_owner_text(label):
    with pytest.raises(ValueError):
        clip_waveform([], label)
    for indicator in (live_wave, typing_dots):
        with pytest.raises(ValueError):
            indicator(label)
        assert str(indicator("Preparing response").render()).count("Preparing response") == 1


def test_clip_tone_is_not_free_form_css():
    with pytest.raises(ValueError):
        clip_waveform([1], "Duration", tone="url(external)")
