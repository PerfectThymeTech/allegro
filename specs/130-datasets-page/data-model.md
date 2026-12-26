# Data — #130

Nothing new is stored. The page uses the datasets, versions and limits of
[#119](../119-evaluation-foundation/data-model.md) unchanged.

## Shown

| Field | Source and rule |
| --- | --- |
| `List.rows` | Datasets that aren't archived, newest change first. Each has ID, name, source, number of cases, latest version, use and last change |
| `List.total` | Datasets and cases in the rows shown |
| `List.count` | Number of datasets that aren't archived, as last read by this app instance; absent until then |
| `Details.cases` | Shown with name, source, "Made-up data", use and version. Each case has a name, scenario, channel, number of turns, first turn, all turns, expected outcome and expected agent |
| `Details.readOnly` | True for testers, and for everyone in any version but the latest. The state then refuses changes too |
| `Details.agentNote` | "No longer in the live revision", only if that revision was read and has no agent with the stored name |
| `VersionRow.author` | The author's name, never an account ID. Shown with number, date and number of cases, newest first |

## Changes

`Save.startsFrom` is the version a change is based on. `Save.datasetId` stays the same
between tries.

| Change | Starts from | Content saved |
| --- | --- | --- |
| Create | Version 0 and a new ID | Name, source and use; made-up; no cases |
| Add a case | The version shown | The same content with the case at the end |
| Remove a case | The version shown | The same content without the case at that position |

## Result of a save

| Service answer | Page |
| --- | --- |
| Saved | Shows the new version and names it. If the audit record is pending, adds that the change is saved |
| `conflict` | Nothing saved. Shows the latest version. An open dialog keeps its text and continues from there |
| `unavailable` | Runs the check below. If the version doesn't exist or can't be read, says that it is unclear and keeps the text and `Save.startsFrom` |
| Any refusal right after an unclear save | Runs the check below first, so an earlier try that did arrive counts as saved |
| `invalid` | Shows the reason at each field and keeps the text |
| `limit_reached`, `archived`, `not_found`, `audit_pending`, `forbidden` | Nothing saved. Says why and what to do next |

The check reads the version after `Save.startsFrom`, not the latest one, because someone
else may have saved since. The same content means saved, other content means `conflict`.
