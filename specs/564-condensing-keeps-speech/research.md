# Research: Words spoken while a long call is condensed stay in the history

The results come from a scratch copy outside the repository that contains #558, with the
synthetic models of the tests and smaller limits for condensing. Nothing was measured
against Azure.

## Trial of the design

| Case | Before | With the planned fix |
| --- | --- | --- |
| The caller and the voice assistant speak while the account is written | fails: `Please change my` is missing from the agent's input | passes, all words arrive in order |
| The next request ends before its last words arrive | not run | passes, only `Please change my` gets the mark |
| Nothing is recorded in the meantime | passes | passes, with the same result |
| Late words that began before entries that stay | fails | passes, placed by their start time |
| A late entry with the same text and time as a condensed one | not run | stays |
| Late words take the new history over 256 KiB | not run | ends with `conversation_context_limit` |
| Late words fill the history to 2,048 entries | not run | condensing succeeds |

The existing tests in `test_voice_delegation_context.py`, `test_condensing.py`,
`test_shared_history.py` and `tests/unit/test_conversation.py` passed with the fix.

**Not covered**: the voice endpoint, the other backend tests, the repository check, the type
check and the lint. T002 and CI run them.

## Decisions

**D1: Build the new history from the current one.** What the account replaces is known, and
everything else stays. That holds for every entry, whoever recorded it.

Rejected: adding the entries that came in after the choice to the choice, as the issue
suggests. It gives the same result but needs a second copy of the history to find them.

Rejected: making `accept_transcript` wait until condensing ends. The transcripts and
everything that depends on them would stand still for the seconds of the model call.

**D2: Compare the entries by identity.** The history accepts two entries with the same text
and time. By content, the second one would be dropped with the first.

**D3: Don't condense again right away.** The new words can take the history over the lower
limit of 128 KiB again. The next model step checks the size anyway, and a second model call
would make the caller wait longer.
