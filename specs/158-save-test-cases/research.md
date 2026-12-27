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
- **Decision: recognize an own save with `wrote`, as the caller and judge pages do.** The Datasets
  page compares the same version itself. Rationale: a version never changes, so its author and content say for certain whether the attempt arrived. If someone
  else's version is there, the attempt can't arrive any more. Alternative: an identical case in the
  latest version; it takes someone else's case for the own one and adds a case again that someone
  removed.
- **Decision: read the turns from the page.** Decided in the issue. Alternative: the stored text
  history, which the management app doesn't read.
- **Decision: exact types for the event that brings the turns.** Rationale: Reflex logs an event it
  can't run together with its values. The guard of `management_app/reflex_security.py` refuses such
  an event first, by the types of its handler ([#145](../145-import-text-cases/research.md)).
  Alternative: checking the values in the handler, which is too late.
- **Decision: background events.** Rationale: Reflex holds the lock of the page state during a normal
  event, so a slow store would delay **Mute** or **End** of a running session. Alternative: normal
  events, as on the Datasets page, which has no live session.
- **Decision: hosting and storage stay.** Rationale: the existing app and container hold datasets
  already. Alternative: a store for drafts of cases, which would keep unconfirmed text.
- **Known limit:** the page connection takes about 1 MB per event, roughly five times the largest
  case. A longer session can't be opened in the dialog.
