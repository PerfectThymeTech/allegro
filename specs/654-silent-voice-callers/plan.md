# Implementation Plan: Simulated voice callers speak in every turn

**Branch**: `copilot/fix-simulated-voice-callers-silent` | **Date**: 2026-12-30 | **Spec**: [#654](spec.md)

## Summary

The first change repairs the calls: the caller's words go to its voice with the event that
asks it to speak. The second notices words without sound, gives them once more, ends the
call after two silent turns, and logs three numbers. The third lets the console name that
ending.

Rationale: Only the runtime knows when the voice got its words and when its first sound came, so it repeats them, counts and decides that a caller is silent. The console only needs a reason that it can store and show.

Checks: The regression in quickstart.md fails before the fix and passes after it, one test for each kind of voice in the issue passes, the existing tests for drops and interruptions keep their expected results, and the repository check and Project checks pass.

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, security, breaking","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI) and `code/management` (Reflex), on
Azure Container Apps, as today; pytest and the linters of `ci.py check`. No new
dependency, module or setting.

## Design

**1. The event of the first attempt (FR-001, FR-002).** In `answer()` of
`api/caller_voice.py`, each part goes out with `append_context` instead of
`append_instructions`. Without a delegation this sends `session.commentary.append`, as the
runtime's greeting does. The text of the part, the marks, the limit of 500 bytes, the wait
for each confirmation, the check for a drop right at the write, and `VOICE_INSTRUCTIONS`
all stay. The stand-in for the voice in `code/e2e` now says such words, and ignores
`session.instructions.append`.

**2. Second attempt, silent turns and log (FR-002 to FR-007), same function.**

- `words_at` is the time when a turn's first part was sent. A turn has sound as soon as
  something audible arrives after that. `hear()` already notes this time.
- After the parts, `answer()` waits until there is sound, the turn is dropped, or 4
  seconds since the attempt began are over (`SOUND_SECONDS`, one constant). While there is
  no sound, parts that are still unsent after the 4 seconds aren't sent. So confirmations
  that never come can't make the wait longer.
- Then the plain words go out once more, in parts of at most 500 bytes, with the same
  sender, the same drop check and the same wait. A drop still pauses from the last part
  that was sent.
- Still no sound: the turn is silent. The second silent turn in a row raises
  `caller_silent`. A turn with sound sets the row to zero, and a dropped one leaves it.
- If the last turn with words had no sound and wasn't dropped, its words leave the
  conversation when the next `turn` is worked on (FR-005). Doing it only then lets late
  sound still count. `drop` takes words back as today, and each turn's words are taken
  back at most once.
- `hear()` measures the time from `words_at` to the first audible sound of each turn and
  keeps the longest. `evaluation.caller_voice` gets `second_attempts`, `silent_turns` and
  `longest_start_seconds`; the last one is left out if there was no sound.
- `api/connection.py` lists `caller_silent` beside `caller_failed`.

**3. Console (FR-006, FR-009, FR-010).**

- `services/voice_conversation.py` keeps the reason `caller_silent` and waits up to 10
  seconds instead of 5 for the last words. Both attempts take 8, so the runtime's failure
  arrives first.
- `models/evaluation_runs.py` allows the new reason for a call. One entry in `RESULTS` of
  `state/caller_try.py` has "Error" and the new sentence. The panel of a try, the list of
  recorded calls and the dialog of a conversation use it for this reason, and every other
  failure keeps its sentence.

Between two turns there are at least 15 quiet seconds, longer than both attempts. So the
next turn never overtakes them. With a quick text model, the failure comes about 25 seconds
after the silence begins, before Allegro asks at 30. With a slower one, Allegro's question
drops the second turn. The caller is then asked again at once, so the failure still comes
before Allegro says goodbye at 60 (SC-003).

**Documents (FR-008).** `docs/conversation-endpoints.md`, `docs/management-frontend.md`
and `docs/runbooks/evaluation.md` change with the behavior they describe.

Rejected alternatives are in the [research](research.md).

## What people see

Flow: The call ends by itself. The panel then shows "Error" and the new sentence, and "Try again" as after every error. In a run, the conversation counts as an error.

Layout: Nothing moves. The label, its color and the place of the sentence stay as for every error.

Reading order: As today: how it ended, the sentence, then the transcript.

Accessible use: The reason is text that a screen reader reads in the same place as today. It doesn't depend on color, and there is no new control.

## Risks and rollout

Impact: Only simulated voice calls and their results change. Calls of real callers use neither the path nor this voice.

Rollout: Both apps are deployed from one commit, the runtime first if they are updated one by one, and no evaluation run is started meanwhile. There is no setting.

Success and failure checks: After the deployment to int, a person starts the 20 callers of run 22 and checks SC-005. The log shows how often a second attempt was needed and the longest start. Silent callers, words that are heard twice, or an introduction before the words are a failure.

Recovery: Revert the commits and deploy both apps again. No data is changed back, but an older console can't read calls that ended with the new reason; docs/runbooks/evaluation.md describes the effect and the way out.

**What remains.** The plain words of the second attempt have no marks around them, as
Q1 decided. The service that is tested influences these words, so the voice could
follow them instead of reading them. At worst, this simulated caller says something else in
its own test call: it has no tools and no credentials, and a delegation does no work. The
limits that #581 accepted for `int` still apply.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the words stay untrusted data. Marks and every `<` and `>` are removed in both
  attempts. The log gets three numbers and no words.
- **III**: the documents change in the same commits.
- **IV, VI**: no new service or message. Each wait ends after 4 seconds, with a drop or
  with the call.
- **VII**: three closed fields in an existing event, without content.
- **IX**: the regression is committed and seen to fail before the fix, and each kind of
  voice has its own test.
- **X, XI, XIII, XIV**: a person approves before any code. Separate agents review the
  change, and a person merges it.
- **XVI**: no new module, setting or dependency; one constant for the time.
- **XVII**: the reason is text in an existing place.
- **XVIII**: SC-005 is the recorded check in `int`. No agent's instructions change.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/api/caller_voice.py              # both attempts, count, log
code/backend/src/caller_runtime/api/connection.py                # the public reason
code/backend/src/caller_runtime/observability.py                 # three fields
code/management/management_app/services/voice_conversation.py    # reason, 10 seconds
code/management/management_app/models/evaluation_runs.py         # the stored reason
code/management/management_app/services/caller_tries.py          # the result of a try
code/management/management_app/state/caller_try.py               # label and sentence
code/management/management_app/state/run_view.py                 # the same in runs
code/management/management_app/components/caller_try.py          # the color of the label
code/backend/tests/contract/test_caller_voice_endpoint.py        # regression, four voices
code/management/tests/unit/test_voice_conversation.py            # reason, goodbye
code/management/tests/unit/test_callers_state.py                 # what the page says
code/e2e/tests/test_live_journey.py                              # the stand-in for the voice
```
