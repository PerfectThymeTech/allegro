# Data: Console v2 · Datasets: import text cases

Nothing new is stored. An import saves an ordinary version in the format of
[#119](../119-evaluation-foundation/spec.md#key-entities).

## Reading

The server keeps the pieces of one file at a time:

| Rule | Otherwise |
| --- | --- |
| Editor, evaluation setting present, import dialog open, nothing being saved or unclear | Refused; the bytes are dropped |
| The first piece starts a new read; later pieces belong to it and arrive in order | Ignored |
| At most 320,000 characters per piece and 1,000,000 bytes in total, checked before decoding | The file is refused with the limit |

After the last piece the bytes become lines, and the bytes are dropped:

1. Refuse the file if it isn't UTF-8 or has more than 200 lines that aren't empty.
2. Each such line becomes a case or a list of problems, with its line number in the file.

## Result for one dataset version

The page reads the latest version of the chosen dataset and compares the kept lines with it:
after reading a file, after choosing another dataset and after a conflict.

- **Duplicate**: names are compared without outer spaces and without regard to case, with the
  dataset's cases and the earlier *good* lines.
- **Ready**: every line without a problem, in the order of the file. Its scenario gets the
  known spelling (FR-010). Two new spellings within one file stay as they are; the Coverage
  card counts them together.
- **Room**: the dataset's cases plus the ready ones must pass `check()`. If they are too many
  or too large, find the largest number from the top that passes, and refuse the import.
- **Warnings**: ready cases whose agent isn't in the live revision. If the revision can't be
  read, one note says that the agents weren't checked.

The content that passed `check()` is kept and saved unchanged, against the version it was
checked with.

## Problems and messages

One entry per line, in the order of the file. It has the line number, and each field with its
reason once. It never contains text from the file.

| Reason | Message |
| --- | --- |
| Not a JSON object, or not readable | This line isn't a case in the expected format. |
| Repeated field | A field appears twice. |
| Unknown field | This line has a field that the format doesn't have. |
| Missing, empty, too long, not allowed, looks like a secret | The field, and the wording that **Add case** uses |
| Duplicate | Name: the dataset already has this name. / Name: line 3 already has this name. |

## Dialog states

| State | Shows | **Import** |
| --- | --- | --- |
| No file | Dataset, file, template | Off |
| Checking | "Checking the file…"; the file can be chosen again, which starts over | Off |
| Refused | The limit or reason | Off |
| Checked | Ready cases, or that the file has none; problems, warnings | "Import 48 cases" if at least one is ready |
| No room | "Only 12 of 48 cases still fit. A dataset holds at most 200 cases and 1 MB." | Off |
| Dataset can't be read | The reason and **Check again** | Off |
| Conflict | "Nothing was saved, because someone else changed this dataset." and the new result | As in the new result |
| Unclear | The existing message; dataset and file can't be changed | "Try again" |

Closing the dialog drops the lines and the result in every state.
