# Decisions

**Rows come from one function in its own module.**
`services/handover_rows.py` sits next to `graph_view.py` and reads only the graph.
The tab, the header count and the comparison all call it. Extending `graph_view.py`
was rejected because #397 edits it at the same time.

**Shared examples instead of shared code.**
Both applications load `code/contracts/handover_vectors.py` in tests, like the
recording vectors. The backend test holds `destinations` to the expected
handovers, and the management test holds the offered rows to the same ones, so
neither can change alone. Importing the runtime into the management app would
break the service boundary, and copied expectations could drift apart.

**The tab state wraps today's actions.**
As in the Add menu, an accepted edit is recognized by the draft's generation. This
needs no change to actions that today's page uses. `add_relationship` doesn't
check the limit itself, so the tab refuses at the limit with the existing number
and text, for a request that arrives anyway too.

**Removed handovers are remembered in the session.**
Adding creates a new ID, so a target that was removed and added again would differ
from the draft. The tab keeps each removed handover or connection by its two ends
and puts it back with its ID, fields and position. Restoring from the loaded
revision was rejected: a save replaces it. New stored data was ruled out. Routing
needs nothing, because it is a yes/no setting of the community.

**The communities Routing reaches come from the row function.**
Connected communities are left out even when their entry can't be used, as in the
runtime. The canvas helpers don't make this distinction.

**A popover holds the list of targets.**
It provides Esc, focus return and placement. A select has no filter, and a custom
combobox would need its own keyboard handling. Its focus return must not override
the move to a newly added row, so the tab sets the focus when the panel closes.

**A refusal belongs to the state it was refused in.**
It is kept with the agent and the draft's generation, so it disappears after
another selection or change.
