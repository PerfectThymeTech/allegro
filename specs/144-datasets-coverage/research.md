# Decisions: Console v2 · Datasets: coverage

## One query for the scenarios of all latest versions

- **Decision**: Take the latest versions from the list that the page already read, and get
  the scenarios of exactly those documents with one query that selects only the dataset, the
  version and each case's scenario. It filters the document ids with `IN`.
- **Rationale**: The list has case counts but no scenarios. One query is enough for 1 or 100
  datasets and matches what the table shows. The container keeps Cosmos's default index, and
  `IN` is an [index seek](https://learn.microsoft.com/en-us/azure/cosmos-db/index-overview#index-usage).
- **Alternatives considered**: Reading each version would take 100 reads and load all case
  text. Counts stored with the dataset need a format change, which is excluded. Counting in
  the query can't apply our rule for upper and lower case.

## Count in the application

- **Decision**: Group by scenario without regard to case in the state, for all datasets at
  once, with [these rules](data-model.md#counting).
- **Rationale**: The card and the suggestions need the same names, so one read serves both.
- **Alternatives considered**: A separate read for the suggestions would double the reads.

## Background read in a state mixin

- **Decision**: A mixin module with a background event, like the background reads of the
  overview cards (#148).
- **Rationale**: Normal events of one browser run in order, so a slow read would block the
  table. A throwaway prototype showed that Reflex 0.11 keeps the background event and the
  computed values of a mixin.
- **Alternatives considered**: A separate state needs its own copy of the list and the
  form. More code in `state/datasets.py` conflicts with #145 and #318.

## Extend the shared heatmap

- **Decision**: `heatmap` accepts live rows and counts, as `sparkline` already does. The
  browser finds the largest count for the tint. Gaps stay as they are.
- **Rationale**: Q5. A throwaway prototype rendered live cells with the existing tint formula.
- **Alternatives considered**: Rebuilding the table in the card would duplicate the gap
  marking.

## Native suggestions

- **Decision**: A native text field with a `datalist`, in the card's module, showing up to
  50 matches (Q6).
- **Rationale**: It works with the keyboard and screen readers, accepts new names and needs no
  dependency. The shared text field has no suggestions, and changing it is out of scope.
- **Alternatives considered**: The select component can't accept a new name.
