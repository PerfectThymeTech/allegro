# Derived data

Nothing here is stored or sent to the runtime. Rows are derived from the unsaved
changes on each edit.

**Row**: kind, target, entry agent, reason, offered or why not, removable, and the
ID that removing it needs. Order by kind as below, then by name.

| Selected | Row | Source | Removable |
| --- | --- | --- | --- |
| Ordinary | Colleague | Relationships from the agent | Yes |
| Ordinary | Connected community | Connections from its community | Yes, with dialog |
| Ordinary | Routing, with the communities it reaches | Routable communities that are neither its own nor connected | Locked |
| Ordinary | Goodbye | Always | Locked |
| Routing | Routed community | Communities that are routable | Yes, with dialog |
| Routing | Goodbye | Always | Locked |
| Welcome | Routing, automatic | Always; never counted as offered | Locked |
| Goodbye | None | | |

**Not offered**, first match wins:

| Applies to | Reason |
| --- | --- |
| Every row of an ordinary agent | The agent is disabled; its community is disabled |
| Colleague | It is disabled; it is in another community |
| Community | It is disabled; its entry agent is missing, disabled or in another community |
| Routing | It can reach no other community from here |

**Count**: the number of removable rows, offered or not.

**Target to add**: an agent or community that today's rules allow and that has no
row yet, labelled when disabled.

**Removed handover**: the removed item and its position, kept by kind and its two
ends for the browser session. Adding the same pair puts it back if its ID is still
free, and forgets it.

**Example** (tests only): a name, the graph, the selected agent and the expected
offered handovers as path, target agent, community and communities reached.
