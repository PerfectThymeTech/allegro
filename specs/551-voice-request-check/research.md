# Research: In voice calls, every request with words reaches an agent

The numbers about `int` come from the issue. The others come from a scratch copy
outside the repository, with the synthetic models of the tests. Nothing was
measured against Azure.

## Trial of the design

| Case | Before | With the planned fix |
| --- | --- | --- |
| Vague first request through the voice WebSocket | fails with `assert [None] == [True]`: one model call, the check | passes: one model call, Routing with the caller's words |
| Request of only spaces | no model call, "Please clarify your request." | the same |
| Existing voice, integration and unit tests | pass in CI | 883 of 897 cases passed |

The 14 failing cases belong to five tests, and all of them test the check itself,
read its request or count its time:

- `test_correlated_fragments_need_shared_backend_clarity_before_any_actions` (2 cases)
- `test_and_the_second_one_is_judged_with_the_whole_history` (1)
- `test_voice_turns_show_handovers_and_the_configured_time_limit` (1): 4 used steps
  instead of 5, because the check used one
- `test_a_delegation_takes_the_callers_words_after_the_transcription_wait` (10)

**Not covered**: the trial run ended at its time limit after 897 of 958 cases. The
handover and slot release load tests passed in a run of their own. The other load
tests and the end of the voice endpoint tests are left to T002 and CI.

## Decisions

**D1: Remove the check without a replacement.** The issue decides this. The active
agent already gets the caller's words from the shared history, and it can ask back.
A question it asks is recorded, so the reply is understood. "Please clarify your
request." is not recorded, so the next request started from the same point.

Rejected: a clearer prompt for the check, which would still cost 2.4 to 3.6 seconds
and still judge without being able to ask; a dispatch step, which the issue excludes;
and recording the fixed sentence, because the voice model often doesn't say it.

**D2: No words means no agent.** An agent can't work on a request that has no words.
The voice model is asked to have the caller repeat it, as today.

**D3: Remove the parameters too.** The voice endpoint is the only caller of
`submit_delegation`, and it always asks for the check. A switch that nobody uses would
only invite its return.

**D4: Keep the start condition for structured output.** The runtime only starts if the
deployment was reviewed for it. Removing the condition would change the settings of
every environment, which the issue doesn't ask for.

## Effects

- Every voice request saves the time of the check before its agent starts.
- An agent can use all eight steps. The time limit of a request stays at 30 seconds.
- An agent now also gets words that aren't a real request, such as "hm". It answers or
  asks back, as in a text chat. That is one agent call instead of one call of the check.

## Earlier decision

R2 of [feature 007](../007-shared-conversation-history/research.md) kept the check for a
start and left the decision to later measurements. The issue has them: 6 of 17 voice
requests were stopped. Feature 007 stays unedited; this spec names the sentence of its
FR-012 that no longer applies.
