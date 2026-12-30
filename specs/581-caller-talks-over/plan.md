# Implementation Plan: Simulated callers don't talk over the agent

**Branch**: `copilot/fix-simulated-callers-interruption` | **Date**: 2026-12-30 | **Spec**: [#581](spec.md)

## Summary

Three small changes, one for each fault. The console drops the caller's words when the
agent is heard again first, and tells the runtime. The runtime gives the words to the
caller's voice as text to read exactly. The judge leaves listening sounds out.

Rationale: The console alone knows what is heard and when, so it decides about the drop. The runtime alone knows the caller's conversation and its voice, so it has to be told that words weren't said.

Checks: The regression in quickstart.md fails before the fix and passes after it, one test for each other point passes, the existing tests for interruptions pass unchanged, and the repository check and Project checks pass.

Evidence: {"track":"high-risk","reason":"intentChanged, interface, security","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI) and `code/management` (Reflex), on
Azure Container Apps; pytest and the linters of `ci.py check`. No new dependency,
setting, stored field or log event.

## Design

**1. Drop (FR-001 to FR-003), console.**

- `services/voice_conversation.py` remembers the ID of a turn that isn't on purpose,
  from the moment the caller is asked until its sound starts or it chooses to wait. If
  the agent is heard while this ID is set, the console sends `drop` with it, and the turn is over.
- The choice of a dropped turn decides nothing: no end of the call, no turn for the
  limit, no wish to interrupt. When the agent's part ends, the caller is asked again,
  as after every answer.
- An interruption on purpose never sets the ID, so nothing changes for it.
- `adapters/caller_voice_client.py`: after `drop`, sound and words that still arrive
  are taken and confirmed but not played, until the `turn` with the next ID arrives.

**2. Drop, runtime.** `api/caller_voice.py` takes the new message `drop`
([contract](contracts/caller-drop.md)). Words that weren't given to the voice yet are
never given. Words that were are removed from the caller's conversation, and the next
`turn` waits until the voice has finished them: 1 second after its last sound, and at
least 3 seconds after it got them. This wait is seldom noticed, because the agent speaks
and pauses in the meantime.

A `drop` also empties what the runtime still holds for playback, and later sound of these
words isn't passed on. The next `turn` waits, too, until the console has confirmed
everything that was already sent as played. So nothing old can reach the console after it.
Whether the turn still counts is checked right at the write to the voice.

**3. Exact words (FR-004, FR-005), runtime.**

- Each part goes to the voice with `session.instructions.append`: `Read the following
  exactly, without an introduction or explanation: <say> [text]</say>`. One append takes
  500 bytes, so longer words are split, and each part waits for the confirmation of
  the one before, for at most two seconds. The voice confirms a part only when it has
  reached the end of its text, so a later confirmation is normal for a long part and no
  failure. The parts go over one connection and stay in order.
- Before that, `<say>`, `</say>` and marks such as `<|…|>` are removed from the words,
  and then every `<` and `>` that is left.
- `VOICE_INSTRUCTIONS` in `domain/caller_voice.py` describes these marks, says
  `Do not generate <|SpawnThinking|>`, and says nothing about checking or waiting.

**4. Listening sound (FR-006, FR-007), console.** One function in
`services/turn_taking.py` leaves out the caller's listening sounds, before both the
judge and the slowest answer measure anything. It looks at each stretch of speech: at
most 1 second, one or two words, all in the list, and begun within a part of the agent.
The [data model](data-model.md) has the list.

**Documents (FR-008).** `docs/conversation-endpoints.md`, `docs/architecture.md` and
`docs/management-frontend.md` change with the behavior they describe.

Rejected alternatives are in the [research](research.md).

## Risks and rollout

Impact: Only simulated voice calls and their results change. A caller that can't be dropped cleanly would end its test call with an error; calls of real callers use neither the path nor the voice.

Rollout: Both apps are deployed together from one commit, the runtime first if they are updated one by one, and no evaluation run is started meanwhile. There is no setting.

Success and failure checks: After the deployment to int, a person starts 20 voice calls as in run 20 and checks SC-004. Calls that end with an error or with invalid_control, or callers that stay silent, are a failure.

Recovery: Revert the commits and deploy both apps again. No stored data has to be restored.

**What remains.** The words now reach the caller's voice as an instruction. An independent
[review](https://github.com/PerfectThymeTech/allegro/pull/588#issuecomment-8213164027) of
security and trust accepts this for the use in `int` by one person with made-up data:

- The marks stop the text from closing them. They don't prove that the voice model never
  follows the text.
- An instruction that was sent stays in the session after its words are dropped, so it
  could influence later turns of the same test call and its result.
- At worst, the simulated caller says something else or stays silent. It has no tools, no
  credentials and no access to other calls.
- A result with a simulated caller is therefore no proof against deliberate manipulation.
  The owners' review stays due before anybody else gets access, before real callers and
  before any other environment.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the caller's words are untrusted, because the service influences them. They
  stay between marks that they can't contain. The voice has no tools, and a delegation
  does no work. Nothing more is kept or logged.
- **III**: the three documents change in the same commits.
- **IV, VI**: one more message between two existing apps, with the same limits. The
  wait for old words is bounded by the length of the words and the end of the call.
- **IX**: the regression is committed and seen to fail before the fix, and each other
  point has its own test.
- **X, XI, XIII, XIV**: a person approves before any code. Separate agents review the
  change, and a person merges it.
- **XVI**: no setting, no new module and no new dependency.
- **XVIII**: the instructions of the test caller's voice change, not those of an agent.
  SC-004 is the recorded check in `int`, before any other release.
- The other principles aren't affected.

## Project Structure

```text
code/management/management_app/services/voice_conversation.py   # when to drop
code/management/management_app/adapters/caller_voice_client.py  # send it, play nothing old
code/management/management_app/services/turn_taking.py          # listening sounds
code/backend/src/caller_runtime/api/caller_voice.py             # drop, exact reading
code/backend/src/caller_runtime/api/voice.py                    # empty what waits for playback
code/backend/src/caller_runtime/adapters/gpt_live.py            # check right at the write
code/backend/src/caller_runtime/domain/caller_voice.py          # instructions, marks, forget
code/management/tests/voice_double.py                           # the double takes drop
code/management/tests/unit/test_voice_conversation.py           # regression
code/management/tests/unit/test_turn_taking.py
code/backend/tests/contract/test_caller_voice_endpoint.py
code/backend/tests/unit/test_caller_voice.py
code/e2e/tests/test_live_journey.py                             # a drop through both apps
```
