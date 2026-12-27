# Decisions

- **Decision: share the form of the Datasets page.** Rationale: one set of fields, limits and
  messages. Alternative: a form of its own, which would drift from the first one.
- **Decision: a fixed item ID for "Test Lab saves".** Rationale: storage refuses a second item with
  the same ID, so two first saves meet in one dataset. Alternatives: finding it by name, which can
  create two; a new setting or marker, which the issue rules out.
- **Decision: add the case again on a conflict.** Rationale: adding a case at the end never
  contradicts another change. Alternative: asking the editor to try again, as the Datasets page does;
  there the editor looks at the dataset, here not.
- **Decision: three attempts.** Rationale: each one needs another person's save within the same
  moment. Alternative: no limit, which could go on for as long as others save.
- **Decision: recognize an unclear save by an identical case.** Rationale: names are unique in a
  dataset, so an identical case is the editor's own. This also covers a conflict that the page's own
  earlier write caused. Alternative: looking only at the next version, as the Datasets page does;
  here someone else's version can come first.
- **Decision: read the turns from the page.** Decided in the issue. Alternative: the stored text
  history, which the management app doesn't read.
- **Decision: background events.** Rationale: Reflex holds the lock of the page state during a normal
  event, so a slow store would delay **Mute** or **End** of a running session. Alternative: normal
  events, as on the Datasets page, which has no live session.
- **Decision: hosting and storage stay.** Rationale: the existing app and container hold datasets
  already. Alternative: a store for drafts of cases, which would keep unconfirmed text.
- **Known limit:** the page connection takes about 1 MB per event, roughly five times the largest
  case. A longer session can't be opened in the dialog.
