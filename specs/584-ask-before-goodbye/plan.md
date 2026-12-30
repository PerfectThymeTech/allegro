# Implementation Plan: Allegro asks whether the caller is still there before it hangs up

**Branch**: `copilot/bug-fix-call-hang-up-issue` | **Date**: 2026-12-30 | **Spec**: [#584](spec.md)

## Summary

When the idle limit of a voice call is reached, the runtime sends a fixed question to the
voice model and starts the idle limit again. Only the next one in a row leads to the
goodbye. If Allegro's last words contain a phrase such as "take your time", the question
waits until the caller has been silent for 60 seconds. See [decisions](research.md),
[data](data-model.md) and [how to verify](quickstart.md).

Rationale: Everything needed is there: the idle limit and its renewal, fixed cues that the voice model says in the caller's language, the words of both sides, and the closed list of log events. So one small module decides between question, waiting and goodbye, and no setting, route, stored field, model call or dependency is added.

Checks: The test for the missing question fails without the change and passes with it. Each task adds its tests first. `ci.py check` runs the linters, type checks and repository checks, and Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Flow: A person opens Channels or Settings, reads at the idle timeout what the value means for text and for voice, and sets it as today.

Layout: No change. The help text stays where it is, below the name of the setting, and may take one more line.

Reading order: The allowed range, then what a text conversation does, then what a voice call does.

Accessible use: No new control. The text stays connected with its field in the same way as today, and wraps at 320 px like the other help texts.

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

## Technical Context

Python and FastAPI in `code/backend`, Reflex in `code/management`, with asyncio and pytest;
ruff and mypy through `ci.py check`. Both run where they run today, and storage doesn't
change. No new language, framework or dependency. The runtime sees the words of both sides
as text up to about three seconds late.

## Design

The paths of steps 1 to 4 are below `code/backend/src/caller_runtime/`.

1. **Question or goodbye (FR-001 to FR-006)**, new `services/idle_question.py`, modelled on
   `wait_feedback.py`. It holds the fixed question, the list of phrases, the 60 seconds and
   one small object per call. The object knows whether the question was asked, Allegro's
   words since the caller last spoke, and since when it is quiet. At each look it returns
   one of four results:

   | Situation | Result |
   | --- | --- |
   | The idle limit isn't reached | nothing |
   | Reached, not asked yet, no listed phrase | ask |
   | Reached, not asked yet, a listed phrase | wait until 60 seconds of quiet have passed, then ask |
   | Reached again after the question | goodbye |

   Words of the caller that count reset "asked". They also clear Allegro's words, but only
   if they ended after Allegro began to speak, because "One moment" can arrive after
   "Take your time". The times are compared only within one connection of the voice model:
   a new connection starts its clock at zero, so the caller's words there always clear them.
2. **Use in the call**, `api/voice.py`: the loop that starts the goodbye (`ender`) asks this
   object only when the reason is inactivity. The time limit, the sign-in and the size limit
   go straight to the goodbye as today (FR-006). After the question, and while it waits, the
   loop renews the idle limit with the existing `renew`. When the question has been spoken,
   the existing renewal after speech starts the limit again, so it counts from the end of
   the question (FR-003). `observed_speech` and its use stay as they are.
3. **Words and sending (FR-005, FR-007)**, `services/conversation.py`: `accept_transcript`
   passes the words to the object. The question goes to the voice model like a remark, with
   at most one second for sending, so the turn times and the check for heard answers don't
   take it for an answer. If sending fails, the call goes on and ends after another idle
   limit.
4. **Log event (FR-008)**, `observability.py`: `test.idle.question`, `success` with the
   reason `asked` or `failure` with `unavailable`, and `moment` as yes or no. No words.
5. **Help text (FR-010)**, `code/management/management_app`: one constant in
   `state/settings.py`, used by `pages/channels.py` and `pages/settings.py` after the range:
   "A text conversation ends after this long without the caller writing. In a voice call,
   Allegro asks whether the caller is still there, and ends the call after the same time
   again."
6. **Documentation**: "Idle time" and "Server-side end" with its diagram in
   `docs/conversation-endpoints.md`, the state diagrams and texts in `docs/architecture.md`
   and `docs/runbooks/scaling.md`, the renewals in `docs/capacity.md`, the idle timeout in
   `docs/configuration-guide.md`, and the event in `docs/runbooks/monitoring.md`.

### The list of phrases

Upper and lower case, punctuation and the form of the apostrophe don't matter. Only whole
words match.

| Language | Phrases |
| --- | --- |
| English | take your time, time you need, no rush, no hurry, when you're ready, whenever you're ready, when you have it, once you have it, when you've got it, once you've got it, I'll wait |
| German | sich Zeit, dir Zeit, ruhig Zeit, so viel Zeit, keine Eile, kein Stress, in Ruhe, ich warte, soweit sind, so weit sind, soweit bist, so weit bist |

"No problem", "I'm here" and "one moment" aren't on it: Allegro also says them when nobody
asked for a moment. A wrong match only delays the question to 60 seconds.

### When something happens, with an idle limit of 30 seconds

| Caller | Question after about | Goodbye after about |
| --- | --- | --- |
| Silent | 27 seconds | 27 seconds after the end of the question |
| Silent after "Take your time" | 60 seconds | 27 seconds after the end of the question |

The 3 seconds before the limit are the existing lead of the goodbye.

### Work in parallel

[#589](https://github.com/PerfectThymeTech/allegro/pull/589) for issue 580 changes
`observed_speech` in the same `api/voice.py`. This plan changes another function there.
Whoever merges second merges `main` first.

## Constitution Check

Before design: no violation. After design: no violation.

- The question is a fixed text, and the log event has no content (II, VII).
- Failing tests come first (IX), and the documentation changes with the code (III).
- Each wait is bounded: a silent call ends after two idle limits, or after 60 seconds and
  one idle limit, and always at its time limit. The limit of five calls stays (VI).
- One new module without a setting, because it has its own rules to test (XVI).
- The help text keeps its place and its connection to the field (XVII).
- The spoken question is checked by calls in `int` before a release (XVIII).
- Shared assets and other features' directories stay unedited (XIII). A person approves
  before code (XI).

## Project Structure

New: `services/idle_question.py` and its tests. Changed: `api/voice.py`,
`services/conversation.py`, `observability.py`, three files of the management application,
their tests, and six documents.
