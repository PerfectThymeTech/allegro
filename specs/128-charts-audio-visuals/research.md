# Design decisions for #128

| Decision | Evidence and rationale | Alternative rejected |
| --- | --- | --- |
| Use Reflex SVG for series and normal document text for axes, legend and peak. | `components/icons.py` demonstrates `rx.el.svg`; `components/display.py` already has `card(right=…)` and `kpi_card(sparkline=…)`. [Q1](https://github.com/PerfectThymeTech/allegro/pull/283#issuecomment-7849929610) places the legend in the header and the combined peak on the plot. | A chart package would still need custom labels, patterns, table and motion handling. Scaling text inside a stretched drawing would distort it. |
| Measure only the plot container. | `components/controls.py` shows initial measurement and observer cleanup in a Reflex component. Scale paths in the browser; debounce expensive label layout locally. | Window-only events miss parent resizes; server events would send unnecessary traffic and lose responsiveness. |
| Compose existing meters; use native tables for two-axis data. | `components/display.py` supports 7/8 px tracks, actual text and a target. `components/table.py` supplies column headers but the three new tables need row headers too. | Duplicating the target logic risks inconsistent clamping. An interactive selection grid would add irrelevant keyboard behavior. |
| Use existing theme tokens and static-first indicators. | `management_app/theme.py` provides reduced-motion rules and tested contrast pairs. Test actual blends as in `tests/unit/test_theme.py`; nominal colours alone do not establish contrast. | Prototype opacity alone cannot identify segments or guarantee contrast. Continuous motion would need additional pause controls. |
| Extend the existing gallery and owned browser host. | `tests/gallery.py`, `tests/browser/test_display.py` and `tests/unit/test_display.py` already cover the shared switch, local identity and export boundary. | Another route, production page or host would increase setup and duplicate coverage. |

Paths above are under `code/management/` (`components/` is in `management_app/`).
Only synthetic amplitudes are appropriate here. Generating them in the renderer
would hide input errors; processing audio or retaining peaks would change the
privacy boundary and belongs to the audio owners.
