# Derived data

Nothing here is stored or sent to the runtime. It is derived from the unsaved
changes on each edit.

**Warning**, one per kind of problem, in this order:

| Kind | Source | Blocks publishing | Names | Actions |
| --- | --- | --- | --- | --- |
| Pre-defined agent missing | `project` errors | Yes | The default community | None |
| No enabled entry agent | `invalid` | Yes | Enabled communities | Open each community |
| No routing description | Existing description check | Yes | All communities without one | Open each community |
| Unreachable | `unreachable` without `invalid` | No | Enabled communities | Add handover from Routing, Disable |

**Affected communities**: the number of different communities named by any
warning. A missing pre-defined agent counts as its default community.

**Source of the count**: the unsaved changes on the Studio page and wherever
unsaved changes exist; otherwise the configuration read when the page opened.
That is the live revision, or the editor's saved draft when personal drafts are
switched on.

**Add entry**: available, or unavailable with one reason, checked in this order:

| Entry | Needs |
| --- | --- |
| Community | Room for one more community and one more agent |
| Agent | A selected custom community; room for one more agent |
| Handover | A selected agent with a possible target; room for one more link |
| Community connection | A selected custom community with a possible target; room for one more link |
| Routing link | A custom community that Routing doesn't link to |
