# Browser data: #162

Nothing here is sent to the server. No server record, draft or contract changes.

## RememberedView

One JSON record in `localStorage` for each address and user, under its own key
next to the card positions.

| Field | Value | If missing or invalid |
| --- | --- | --- |
| `lens` | `structure`, `voice` or `text` | Structure |
| `zoom` | Number from 0.2 to 2 | Ignore zoom and position, fit the screen |
| `x`, `y` | Finite numbers | Ignore zoom and position, fit the screen |

- `lens` is saved when the editor changes the view. `zoom`, `x` and `y` are saved
  together when a move by the editor ends. A fit by the canvas itself is never
  saved.
- A position that shows no item any more is ignored, and the canvas fits.
- Without a user, nothing is read or saved. If the browser refuses storage, the
  page works without it and shows no error.

Integrity: every value is checked when it is read. The record contains no name,
text or identifier of an item.

Transition: none. Card positions keep their record and limit. A browser without
the new record behaves like a first visit.

## State while the page is open

| State | Starts as | Changes |
| --- | --- | --- |
| View | Remembered view | View control |
| Outline open | Closed | Toolbar button, Esc in the outline |
| Fitting | On, unless zoom and position were restored | Off with the editor's first zoom, move or fit |

**Announcement**: the number of agents with the addition and the number of all
agents, including agents in collapsed communities.

**Minimap marks**: a community is plain, unreachable (dashed), invalid (dotted)
or selected (solid ring), as on the canvas, so color is never the only sign.
