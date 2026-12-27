# Decisions: Judges library and editor

| Topic | Decision | Rejected |
| --- | --- | --- |
| Data access | The state calls `EvaluationService` in process. It builds the request for the session check itself, about ten lines like `state/overview.py`. | A new API (the issue rules it out). Moving the Overview code to a shared helper (no new helpers). |
| Selected judge | A query parameter. The registry allows only fixed routes, and Reflex loads the page again when the query changes. | A route per judge: changes the registry. Selection without an address: no links. |
| Leaving for another page | React Router's `useBlocker` with a native question, in the page module. The existing guard covers only closing and reloading. | Relying on the page state: the text would be lost without a question when the tab is closed on another page. |
| Count | Last read number plus a second session read when it changes. That read names no page, so it isn't counted as a view. | Reading the store at sign-in: needs startup changes (Q4). |
| Slow answers | Reflex runs one client's events in order, so an older answer can't replace a newer selection. Reads stop after 10 seconds and offer **Retry**. | Background events with a sequence number: more state for the same result. |
| Unclear result of a create | A retry with the same ID that meets a conflict reads the judge. If it exists, it was created. | A new ID per attempt: could add duplicates. |
| Rule-based checks | Scale and input are fixed (pass or fail, trace) and shown as text. Use and channels can change. | Editable scale and input: a rule can't use them. |
| Diagram | None (Q2). The existing diagram in `docs/architecture.md` gets the page's name. | — |

## Checked in the code

- `EvaluationService` doesn't refuse the gate for a judge that asks a model, so the page
  must.
- `Registry.badges()` ignores a failing provider, so sign-in can't break.
- The registry must import state modules only inside functions, as the other pages do.
- The v2 console is off by default (`management_shell`), and Terraform doesn't know the
  evaluation setting.
