# Visual input rules

These are transient component inputs, not stored records. Use plain ordered
lists with explicit fields. Treat owner labels as literal, nonblank text;
restrict tones to supported token names. Require finite numbers (not booleans)
and finite calculated coordinates. Never mutate the inputs.

Shared fields: `Visual.label` covers names, summaries, units and other
owner text. `Visual.tone` selects from the component's supported tokens
(voice, text, agent, tool, muted or warn), never an arbitrary style.

| Input | Invariants and derived values |
| --- | --- |
| `Sparkline.values` | Ordered values scaled between min and max. Centre a constant series; show a single observation as a point. |
| `Traffic.times`, `Traffic.series`, `Traffic.peak_index` | Two named series, aligned by position to at least two time labels. Counts are nonnegative integers. `total[i] = lower[i] + upper[i]`. Use the first maximum unless the owner identifies another tied maximum. Reject an inconsistent peak index. Derive the peak label from that total and time. |
| `Traffic.ceiling` | Start at zero. Choose a positive rounded step near one quarter of the maximum; use the next whole step strictly above it as the ceiling. A zero-only series still has a positive ceiling. Tick selection never drops observations. |
| `Share.percent` | Label, percentage in 0–100 inclusive and optional tone or warning text. Rows are independent; never renormalise. |
| `Percentile.values`, `Percentile.target` | Ordered percentile labels, nonnegative values and a common positive target in the same unit. Scale fills and marker by the same maximum of target and values. Compare before formatting; only `value > target` is over. |
| `Coverage.counts` | Scenario labels × named source columns with tones; rectangular nonnegative integer counts. Scale tint by count relative to the maximum. Zero is a gap even in an all-zero table. |
| `Agreement.counts` | Two judge rows and two human columns in the same outcome order. Each cell is a nonnegative integer count; equal indices agree, irrespective of count. |
| `Waterfall.start`, `Waterfall.duration`, `Waterfall.elapsed` | Ordered labelled steps with nonnegative start offset, duration, tone and nesting indication. Show supplied starts in text. Scale both offset and width by the positive elapsed total; intervals must fit. Retain zero steps and overlaps. Elapsed time is not the sum of nested work. |
| `Sequence.durations` | Ordered names, nonnegative durations and tones; total is the positive sum. Divide each duration by that sum and keep zero steps in the legend. |
| `Clip.peaks`, `Clip.duration` | Duration text, optional compact size and at most 120 finite normalised peaks in [0, 1]. Preserve order and count including zero. An empty list shows duration only. |
| `Activity.status` | Visible owner status paired with a voice or typing indicator. No stream or inferred state. |

Reject malformed inputs, missing required rows, invalid dimensions and
out-of-range values before drawing, with a value-free validation error.
No padding, truncation or fabricated samples. The only user-controlled
state is the local chart disclosure (closed → open → closed); resizing and
theme changes preserve its state.
