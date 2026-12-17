# Display data and ownership

These are view inputs, not stored entities or a new wire format. The owner
authorizes, orders, bounds and pages the data. A slot is a Reflex child
supplied by the caller, not a string of markup. Labels and values are text
unless explicitly identified as slots.

| Input | Fields and invariants |
| --- | --- |
| Layout | `Layout.padding` normal/flush; `Layout.heading` regular/compact title, inline items, subtitle, actions; `Layout.grid` four or multi-column; `Card.span` one or two capped at available columns; optional `Card.header` (tile, title, subtext, right slot) and body. |
| KPI | Label, icon, display value, optional `KPI.delta` (direction, magnitude with unit, better/worse judgement, comparison), optional `KPI.sparkline` slot. Direction does not determine judgement. |
| Icon | `Icon.name` from the design set, `Icon.size` 11/14/18/22, filled flag. `IconTile.tone` from US3 scenario 7 and `IconTile.size` 28/30/42. Fallback names are separate, never aliases for missing registry entries. |
| Tile, fact, check | Label + value slot; `Tile.kind` persona, estimate, key-value or metric. Metric adds total and meter. `Fact.value` pairs with a term. `Check.state` warning/done/pending plus text, optionally name and detail. |
| List row | Icon tile, title, detail and optional right slot. `Row.variant` bordered, divided, plain, selectable or new. No interactive descendants of a button. |
| Table | Accessible name, `Table.columns` ordered headings with numeric flags, optional wrap, `Table.rows` bounded with one cell per column, empty message. Selection adds stable unique `Row.key`, optional `Selection.key` and owner callback. |
| Meter | `Meter.value` visible actual value or missing label, `Meter.segments` ordered percentages with tone and optional tested opacity, `Meter.height` 6/7/8 and optional `Meter.target` percent. Missing means empty, not zero. Only finite numbers enter geometry; clamp each width to the remaining 0–100% and keep gaps inside the track. Clamp target to the track including its thickness. Never change the text to match clamping. |
| Event | `Event.time` absolute instant or relative label, `Event.tone` from US4 scenario 3, title, detail. Audit: absolute instant, icon, sentence. Preserve supplied order. Relative labels are not dates. |
| Data area | `Area.loading` flag, `Area.error` safe text, retry event and content; owner supplies empty-state copy and optional action. `Notice.kind` info/warning/danger and one sentence. |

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
cards. Keep a uniform string map usable by `rx.foreach`: `Field.label`, `Field.value`
(plain text or outcome prefix) and `Field.instant` (empty for plain text). Pass
only allowlisted host, deployment, region, reachability and time fields.
Use `Never` for absent check/last-success history and `No call yet` for an
absent outcome. Preserve `Succeeded at ` / `Failed at ` for a recorded call.
Keep last success conditional on an unreachable runtime.

The shared formatter takes `Time.instant`, an absolute ISO instant with explicit
offset, plus `Time.mode` (minute, second, date, short zone or full Status stamp). Invalid
or missing formatter input yields `–`; owner-provided absence labels bypass
the formatter. Compare instant and current calendar years in the same
browser zone. No conversion of absolute instants on the server and no
change to the Status API, authorization, cache or refresh path.
