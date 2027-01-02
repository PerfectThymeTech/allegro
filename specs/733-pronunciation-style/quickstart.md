# Quickstart: Check the pronunciation list and the speaking style

## Automatic checks

From the repository root, once in a new environment:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
```

Then the commands in [tasks.md](tasks.md). They need no Azure and no real voice.

| Done when | Shown by |
| --- | --- |
| Without both settings, the instructions are the same byte by byte (FR-010, SC-002) | T002 |
| A German call gets only German entries and those without a language (FR-003) | T002 |
| A full list, a full style and a full list of the agents fit together (FR-012, SC-003) | T002 and T003 |
| One entry too many, a text that is too long and a secret are refused with one sentence (FR-011, FR-013) | T003, T004 and T005 |
| The list of changes names each entry, and an earlier version brings its list back (FR-014) | T006 |
| Both cards work by keyboard, at 320 px and in both themes (FR-016) | T004 and T005 |

## Recordings in `int` (FR-018, SC-001)

A maintainer with access records the calls and links them in the pull request or the release record.
"Before" can be recorded now, "after" once the merge is deployed.

1. Choose two made-up names that the voice says wrong today, for example "Querzola" and "Nuviaq". Let an agent
   mention both, and the greeting one of them.
2. **Before**: record one call in English and one in German.
3. On Channels, write both names into **Pronunciation**, one of them only for German. Choose an example under
   **Speaking style**. Publish.
4. **After**: record the same two calls.
5. Interrupt the voice once in each call, and let an agent hand over to another.

The change passes if all of this is true. Otherwise the release waits, or both settings stay empty.

- Both names are said as written, in the greeting, in an answer and after the handover. In the English call, the
  name that is only for German isn't expected to change.
- The style can be heard.
- The voice still stops when it is interrupted, and still says that it is an AI.
