# Decisions — #150

Baseline: `3b2b954`; [human decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| Follow the stored change records from the live revision backwards. | [Publication](../../code/management/management_app/services/configuration_publication.py) keeps, for every agent, the revision that last changed it. The record in the revision before that one names the change before, and so on. Each step is one small query, so ten rows need about ten. Scanning pages of all revisions reads far more when an agent rarely changes. |
| Mark the creation when the previous revision doesn't contain the agent. | The existing listing already returns the agents of each revision. No new query. |
| Step one revision at a time where a revision has no record for the agent. | Only revisions older than the change records lack them. This finds the creation without guessing a change. It costs one query for each such revision. A very long run ends at the 10-second limit with **Retry**. |
| Answer 503 when a revision number is missing. | Numbers have no gaps, so a gap means that the history can't be trusted. The [Releases endpoint](../../code/management/management_app/api/releases.py) does the same. |
| Take the last published line from the first history row. | With personal drafts the loaded draft carries no change records. One source also can't disagree with the tab. |
| Compare the item with the loaded graph, and also accept the saved draft's own change list. | Without personal drafts the loaded graph is the published one. With them it is the saved draft, whose [change list](../../code/management/management_app/state/drafts.py) names every agent and community that differs from the published revision. No API change (agent decision Q4). |
| Keep closed tabs mounted, hidden by CSS. | The choices in the add forms and the tool constraints live only in the browser and would be lost. Moving them into server state means rewriting forms that #164 and #165 replace. A tab's content is keyed by agent, so input never carries over to another one. |
| Build the inspector from new modules, not by splitting `agent_row` and `community_row`. | Today's page keeps its form unchanged. The field markup repeats until #163 to #165 replace the tabs. |
