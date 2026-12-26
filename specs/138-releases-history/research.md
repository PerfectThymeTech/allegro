# Decisions — #138

Baseline: `ad5b2fb`; [human decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| List with one query that returns numbers, dates, authors, publication stamps and agent names, but no prompts. | A revision can hold up to 512 KiB. Reading whole documents for 20 rows would be slow and costly. [The recording adapter](../../code/management/management_app/adapters/recording_audit.py) already queries this way. |
| Page by revision number. | Numbers only grow, so a publication while the page is open neither duplicates nor skips rows. An offset would do both. |
| Build titles from the stored agent stamps. | [Publication](../../code/management/management_app/services/configuration_publication.py) records which agents each revision changed. Comparing every listed pair would read 20 whole revisions. |
| Compare on the server, one change per changed field, with `difflib` and three lines of context. | The issue requires server computation for the selected pair only. The standard library is enough for the size limit, and the work runs outside the event loop. |
| Keep the computed changes in server-side page state and send only the selected change's lines. | Unselected prompt text never reaches the browser. |
| Ignore canvas layout. | Publication always stores an empty layout, so an editor can't publish a position. |
| The pickers offer the loaded revisions. | It reuses the list and needs no search. **Load more** adds older ones. |
| Rely on Reflex running one client's events in order. | A later selection is handled after an earlier one, so its answer is always the last. The page tests check it. |
| Move the configuration API's denial helper to a shared place. | Both APIs then record the same `authorization.check` event without a copy. |
