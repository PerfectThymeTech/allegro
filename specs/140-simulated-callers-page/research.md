# Decisions: Simulated callers library and editor

| Topic | Decision | Rejected |
| --- | --- | --- |
| Shared code | Move the helpers of Judges that name no judge into one state module and one component module (Q5). | A second copy: two places to fix. A common base page: rebuilds Judges. |
| Texts | Each page keeps its own words for refusals and states. | Shared texts with placeholders: harder to read, and the fields differ. |
| Datasets | Keeps its own older helpers. | Moving them too: another page to test for no gain here. |
| Where the server checks | In `EvaluationService`, inside the lock that already protects a save. | In the page state: another user of the service, such as #160, would bypass it. In the `Caller` model: stored callers would become unreadable. |
| New caller | Its own link value, `?caller=new`, and no dialog, as the issue says "an empty caller opens". | A dialog as on Judges: a judge needs a type first, a caller doesn't. |
| Traits | Text field with a native list of suggestions, as in the dataset coverage editor (Q1). | A custom combobox: more code and more keyboard rules. |
| Judge that stops fitting | Stays visible and marked until the editor removes it (Q3). | Removing it silently: the editor wouldn't notice. |
| Live revision | Read in a background event after the page has loaded, with the call that Overview uses. | Reading it first: a slow answer would hold up the callers. |
| Route | `/callers`, titled "Simulated callers". | `/simulated-callers`: longer, no gain. |
| Diagram | No new one. The diagram in `docs/architecture.md` shows the storage and gets the name of the page. | — |

## Suggestions

| Trait | Default | More suggestions |
| --- | --- | --- |
| Language and accent | English, neutral | English, Scottish · English, Indian · German, neutral |
| Background | Quiet | Train, light noise · Street · Busy office |
| Mood | Neutral | Impatient · Worried · Friendly |
| Interruptions | None | Once, during amounts · Often |

## Checked in the code

- `EvaluationService` refuses unknown and archived judges, but neither the channel `both`
  nor a judge that doesn't fit.
- The stored summary of a judge has its use and channels, so the check needs no more reads.
- Short texts are stored without spaces around them. `wrote` compares exactly, so the page
  must send and compare the content as `parse` returns it, not as typed.
- The count probe must stay out of memoized modules, or the navigation wouldn't notice a
  changed count.
- #418 also uses `judges._app_state`, `judges._actor` and `judges.SECONDS`, so Judges keeps
  these names.
- The registry must import state modules only inside functions, as the other pages do.
