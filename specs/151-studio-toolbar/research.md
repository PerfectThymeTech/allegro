# Decisions — #151

Baseline: `9f21e7e`; [human decisions](spec.md#clarifications).

| Decision | Reason and trade-off |
| --- | --- |
| Dialogs call today's actions and then check whether the unsaved changes moved on. | The actions report a refusal only as a message, and every accepted edit advances the draft's generation. No shared action changes. |
| A Routing link uses the existing link action from Routing. | It applies the same rule as a line drawn on the canvas, then selects the community. |
| Limits for unavailable entries are read from the configuration model. | The model already defines them, so no number is copied. Handovers and connections share one existing limit, and a community also adds an agent, so both count for it. |
| Entries that can't be used stay focusable and are marked unavailable. | A disabled Radix item is skipped by the keyboard, so its reason would be unreachable. |
| Warnings combine `project`, `invalid`, `unreachable` and the existing check for an empty routing description. | These are the rules that publishing and the canvas already use. |
| A fix rechecks its communities when it is pressed. | The unsaved changes may have moved on since the bar was drawn. |
| The count is a v2-only state, not the session's page badge. | The session badge is computed without the configuration and doesn't follow edits. |
| Other pages read the configuration once when they open. | This costs one existing read per page visit, for editors only. It runs in the background, so a slow or failed read never holds up the page; without a result there is no number. |
| No new diagram. | Clarified; the text in `docs/management-frontend.md` describes the bar. |
