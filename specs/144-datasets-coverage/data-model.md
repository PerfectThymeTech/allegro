# Data: Console v2 · Datasets: coverage

Nothing new is stored, and no stored format changes. All values below live in the page's state.

## Read

`CaseScenarios`, one per latest version that has cases:

| Field | Meaning |
| --- | --- |
| `item_id` | Dataset |
| `version` | Latest version, as the list shows it |
| `scenarios` | The scenario of each case, in order; no other case data |

The query filters the document ids with `IN`. The answer must contain exactly the requested
versions. Otherwise the read counts as failed.

## Counting

- Two scenarios are the same if they are equal without regard to upper and lower case.
- **Shown spelling**: the most common one, or the first alphabetically if tied, across all
  datasets that aren't archived, also those for judges. Suggestions use the same names.
- **Rows**: scenarios with at least one case in a dataset that isn't for judges, in
  alphabetical order. Each has three counts: Synthetic, Simulated callers, Chats.
- **Gap**: a count of 0. The number of gaps and the sentence cover all rows.
- **More than 50 rows**: show the 50 with the most gaps, chosen alphabetically if tied, in
  alphabetical order, and say how many more there are.

## Sentence

- Per source with gaps, in column order: up to three scenarios alphabetically, then "and N more".
  Example: "No synthetic cases for Card lost; no chats for Billing dispute, Card lost, Moving and
  4 more."
- Without gaps: "Every scenario has cases from every source."

## Card states

| State | When | Shows |
| --- | --- | --- |
| Loading | A read is running | Loading, never old numbers |
| Empty | No row | That there are no cases to count yet |
| Error | The read failed or took too long | What failed, and **Retry** |
| Ready | At least one row | Number of gaps, grid, sentence |

There is no card while the list of datasets is loading, after it failed, or when it is empty. The
page's own message is enough, and the card never claims that there are no cases.

A newer read, a new page load or a lost role discards the answer of an older read. A read is
skipped if the shown numbers already belong to the listed versions.

## Scenario field

- **Suggestions**: up to 50 known names that contain the typed text, without regard to
  case, alphabetically.
- Spaces around the typed text are removed first, as saving already does.
- **Saved name**: the shown spelling if the typed name is known, otherwise the typed name.
  Trying an unclear save again sends the same content as before.
- During a reload after a change, the names from before stay in use. Until the first read is
  done, or after a failed one, there are no suggestions and the typed name is saved (Q7).
