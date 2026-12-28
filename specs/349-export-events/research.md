# Decisions

- **Send the file over the page's own connection.** `rx.download` with the bytes hands the
  file to the tab that asked, after the role check. Rejected: a download endpoint. It needs a
  stored copy or a second read, its own access check, and the same server for both requests.
- **Build the whole file first.** Only then are the count and "may be missing" known, and
  only then can a failure leave no partial file. Rejected: streaming, which can break halfway.
- **Audit record before the file.** A record without a saved file is harmless; a file without
  a record isn't. Rejected: recording after the download, which the server can't observe.
- **Use the runtime's token for the limit.** It is set only if another conversation matches,
  so ten pages of 100 decide it. Rejected: the number on the page, which can be missing or
  inexact.
- **A separate state for the export.** `state/conversations.py` stays unchanged and only
  provides the filters. Rejected: adding the export to it, which mixes two purposes.
- **Names in one extra field.** The stored fields stay as they are, so a tool that knows
  #118 reads the lines. Rejected: a name next to each id, which repeats names for every
  handover and changes stored structures.
- **No setting for the limits.** 1,000 comes from the issue. 60 seconds and one export per
  server are fixed values.

## Size

The runtime keeps a stored conversation within 32 KiB, so 100 of them fit into the client's
limit of 4 MiB per read, and 1,000 make a file of at most about 33 MB plus the names.

Measured with Reflex 0.11.0 on the machine of the design session, with synthetic data:

| Case | Result |
| --- | --- |
| 42.9 MB, more than 1,000 real conversations can take | 57.2 MB sent to the browser |
| A 51.8 MB file with 1,001 lines in Chrome, from a throwaway app | Saved whole in 5 seconds, every line valid JSON |
| 1,000 conversations with 10 tool calls each | 1.8 MB file |

The management container has 1 GiB of memory, which is why only one export runs at a time.
Its memory use during an export wasn't measured.

The file is one message to the browser, so the tab gets no other answer until it has arrived.
The largest file needs a connection of a few Mbit/s: if it takes longer than about two
minutes, the connection can end and nothing is saved, although the export is recorded. The
files expected in practice, about 2 MB as in the last row, take seconds. The documentation says to narrow the filters then.

## What the tests prove

No, 1, 1,000 and 1,001 matches; an incomplete result; a failed page in the middle; a failed
name lookup; a failed audit write; the timeout; a tester, no role, and a role lost between
two pages; leaving the page; a second click while an export runs; a filter change during the
run, and one that removes the last message; a searched id; records that are off; no content,
tool data or caller in the file; no filter value or conversation id in the audit record or
the log; and existing audit records unchanged.
