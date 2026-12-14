# Display data and ownership

These are view inputs, not stored entities or a new wire format. The owner
authorizes, orders, bounds and pages the data. A slot is a Reflex child
supplied by the caller, not a string of markup. Labels and values are text
unless explicitly identified as slots.

| Input | Fields and invariants |
| --- | --- |
| Layout | Page padding mode; regular/compact title, inline items, subtitle, actions; grid column mode, card span (one or two), optional header (tile, title, subtext, right slot) and body. Cap span at available columns. |
| KPI | Label, icon, display value, optional delta (direction, magnitude with unit, better/worse judgement, comparison), optional sparkline slot. Direction does not determine judgement. |
| Icon | Static design name from the spec, size 11/14/18/22, filled flag. Tile adds tone and size 28/30/42. Fallback names are separate, never aliases for missing registry entries. |
| Tile, fact, check | Label + value slot; persona, estimate, key-value or metric variant. Metric adds total and meter. Fact pairs term with value. Check carries warning/done/pending plus text, optionally name and detail. |
| List row | Icon tile, title, detail and optional right slot. Bordered, divided, plain, selectable or new. No interactive descendants of a button. |
| Table | Accessible name, ordered columns (heading, numeric flag), optional wrap, bounded rows with one cell per column, empty message. Selection adds stable unique row keys, optional selected key and owner callback. |
| Meter | Visible actual value or missing label, ordered segments (percent, tone, optional opacity), height 6/7/8 and optional target percent. Missing means empty, not zero. Only finite numbers enter geometry; clamp each width to the remaining 0–100% and keep gaps inside the track. Clamp target to the track including its thickness. Never change the text to match clamping. |
| Event | Timeline: absolute instant or relative label, tone, title, detail. Audit: absolute instant, icon, sentence. Preserve supplied order. Relative labels are not dates. |
| Data area | Loading flag, safe error text, retry event and content; owner supplies empty-state copy and optional action. Notice: info/warning/danger and one sentence. |

## Selection

Selected key is owner state, never a row index. Only the browser owns focus.
Entry uses the selected key if present, otherwise the first row. Navigation
changes only the focus key. Activation reports one key; the reflected owner
value drives selected/pressed styling and accessibility. Reconcile by key
after reorder. Clear selection when the key disappears. Restore a valid
entry stop without stealing focus from outside the grid. An empty table has
no selectable rows. Lists have no shared focus cursor.

## Data-area lifecycle

```mermaid
stateDiagram-v2
  [*] --> Pending: owner starts request
  Pending --> Late: still loading at 1000 ms
  Pending --> Settled: completes before delay
  Late --> Settled: completes
  Settled --> Data: content
  Settled --> Empty: no data
  Settled --> Failed: safe message
  Failed --> Pending: Retry this area
  Data --> Pending: refresh
  Empty --> Pending: refresh
```

Cancel timers on completion or unmount. A retry starts a fresh delay and may
fail again. The wrapper controls indicators, not whether existing content is
kept during refresh. It does not infer emptiness or retry automatically.

## Status projection and time

Preserve `id`, `title`, `state` and ordered `fields` on the three existing
cards. Keep a uniform string map usable by `rx.foreach`: `label`, `value`
(plain text or outcome prefix) and `instant` (empty for plain text). Pass
only allowlisted host, deployment, region, reachability and time fields.
Use `Never` for absent check/last-success history and `No call yet` for an
absent outcome. Preserve `Succeeded at ` / `Failed at ` for a recorded call.
Keep last success conditional on an unreachable runtime.

The shared formatter takes an absolute ISO instant with explicit offset,
plus mode (minute, second, date, short zone or full Status stamp). Invalid
or missing formatter input yields `–`; owner-provided absence labels bypass
the formatter. Compare instant and current calendar years in the same
browser zone. No conversion of absolute instants on the server and no
change to the Status API, authorization, cache or refresh path.
