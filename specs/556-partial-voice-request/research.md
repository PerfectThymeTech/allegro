# Research: A voice request with missing words is always marked as partial

The numbers about `int` in the spec come from the issue. The results below come from a
scratch copy outside the repository, with the synthetic models of the tests. Nothing was
measured against Azure.

## Trial of the design

| Case | Before | With the planned fix |
| --- | --- | --- |
| Voice endpoint: the voice model speaks before the request | fails: the agent gets the words without the mark | passes |
| Voice endpoint: the voice model speaks during the wait | fails in the same way | passes |
| Last words of several entries, already recorded | fails: no mark | passes, only the last one is marked |
| Last words of several entries, still open | passes | passes |
| The transcript catches up within the wait | passes | passes |
| The next request has no words | passes | passes, the handled request stays unmarked |
| Earlier words that never became a request | not run | marked |
| Words for a later request, recorded before the earlier one was handled | not run | the later request marks them, the earlier one doesn't |

The test paths of T002 ran with the fix: 975 tests passed in about 12 minutes. The type
check of `conversation.py` and the lint of the source passed too.

**Not covered**: the repository check, the other backend tests and the condensed history.
T002 and CI run the first two.

## Decisions

**D1: Set the mark when the wait ends.** Only then is it known whether words are missing.

Rejected: recording the caller's words as partial as soon as the voice model speaks. Most
of these turns are complete, and the mark would have to be taken back.

Rejected: keeping the caller's words open while the voice model speaks. The history would
then merge words from before and after the voice model's sentence, and every reader of the
open words would have to deal with two speakers.

**D2: List the entries that no handled request has taken yet.** The runtime already collects the
words of a request in this way, so the mark and the words can't disagree.

Rejected: marking the newest caller entry before the request. If no word of the new
request has arrived, this would mark an earlier request that was complete.

Rejected: comparing the start times with the previous request. One entry can hold late
words of the previous request and the first words of the new one. It starts before the
previous request and would be left out.

**D3: Mark only the last entry.** The missing words follow it. Marking every entry would
tell the agent that words are missing in places where none are.
