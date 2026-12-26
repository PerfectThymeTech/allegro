# Data — #130

Nothing new is stored. The page uses the datasets, versions and limits of
[#119](../119-evaluation-foundation/data-model.md) unchanged.

## Shown

| Item | Source and rule |
| --- | --- |
| Row | Dataset ID, name, source, number of cases, latest version, use, last change. Archived ones are left out; newest change first |
| Total | Datasets and cases in the rows shown |
| Details | Name, source, "Made-up data", use, version, cases |
| Case | Name, scenario, channel, number of turns, first turn, all turns, expected outcome, expected agent |
| Agent note | "No longer in the live revision", only if that revision was read and has no agent with the stored name |
| Version row | Number, date, author name, number of cases; newest first. Never an account ID |
| Count | Number of datasets that aren't archived, as last read by this app instance |

## Changes

| Change | Starts from | Content saved |
| --- | --- | --- |
| Create | Version 0 and a new ID, kept between tries | Name, source and use; made-up; no cases |
| Add a case | The version shown | The same content with the case at the end |
| Remove a case | The version shown | The same content without the case at that position |

## Result of a save

| Service answer | Page |
| --- | --- |
| Saved | Shows the new version and names it. If the audit record is pending, adds that the change is saved |
| `conflict` | Nothing saved. Shows the latest version. An open dialog keeps its text and continues from there |
| `unavailable` | Reads the latest version. Next version with the same content: saved. Otherwise says that it is unclear and keeps the text |
| `conflict` right after an unclear save | Same check first, so an earlier try that did arrive counts as saved |
| `invalid` | Shows the reason at each field and keeps the text |
| `limit_reached`, `archived`, `not_found`, `audit_pending`, `forbidden` | Nothing saved. Says why and what to do next |

An older version offers no change to anyone, and the state refuses one too.
