# Management visual component contract

Import factories from `management_app.components`. Each returns a Reflex
component; inputs follow the [data rules](../data-model.md). Owners supply
names, values, labels, units and status text. Pass data, not markup, SVG,
styles, URLs, media or event handlers. No endpoint or persistent model.

| Factory | Inputs and observable result |
| --- | --- |
| `sparkline` | Values, tone and trend summary. Only opt into decorative mode when adjacent text gives value and change; otherwise expose the summary as the image name. |
| `stacked_area` and `legend` | Title, subtitle, accessible summary, times, two named series with tones and optional peak index. Use the card header for the labelled legend, matching non-colour keys to the plotted boundaries. Show the combined peak and time on the dashed marker. Expose one named image and a separate keyboard **Show data** disclosure containing the complete named time × series table with totals. |
| `percentage_bars` | Labelled shares with optional warning. Show actual percentages and textual warnings beside proportional tracks. |
| `percentile_meters` | Group name, labelled values, target and unit. Name the list, explain the target marker and show “over target” where applicable. All values stay readable without the graphic. |
| `heatmap` | Table name, rows, columns and counts. Show each count; dashed zero cells include accessible and tooltip text “No cases yet”. |
| `confusion_matrix` | Table name, judge and people outcome labels and counts. Show count and explicit agree/disagree text. |
| `waterfall` | Steps, total label, elapsed time and unit. Ordered list on a shared scale, indented substeps, start and duration text and a separate total. |
| `sequence_bar` | Steps, total label and unit. Proportional divided segments, matching ordered legend with durations, and summed total. |
| `clip_waveform` | Peaks, duration, tone and compact flag. Decorative bars plus visible duration; no playback or peak generation. |
| `live_wave`, `typing_dots` | Activity text plus decorative bars or dots, static under reduced motion. |

All tables use native row and column headers. Keep text readable at 4.5:1
and meaningful graphics at 3:1 in both themes; fills alone never encode a
fact. No sample-specific defaults. Invalid inputs raise `ValueError` without
input content. Never log peaks, including failed validation, store them
independently or put them in labels, diagnostics or test reports. Only
synthetic fixtures may be compiled into the gallery. Future audio owners
must enforce the source audio's access, retention and deletion before use;
real peaks must not be embedded in a public build.
