# Implementation Plan: In a voice call, waits sound natural and stay short

**Branch**: `copilot/fix-internal-announcements-bug` | **Date**: 2026-12-30 | **Spec**: [#582](spec.md)

## Summary

Voice agents lose the tool for progress reports, so internal steps no longer reach the voice
model. The runtime writes the status lines of the console itself. The remarks of a wait get
new times: early at first, then at growing distances. See [decisions](research.md),
[data](data-model.md) and [how to verify](quickstart.md).

Rationale: The fix takes a path away instead of filtering it. An agent without the tool can't have a step or a question spoken, and it saves the model step for each report. The runtime already knows the active agent and the tool, and the console already shows progress messages. So no new route, message, stored field, setting, model call or dependency is needed.

Checks: The regression test fails without the fix, because the report of an agent reaches the voice model, and passes with it. Each task adds its tests first. `ci.py check` runs the linters, type checks and repository checks, and Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python with FastAPI in `code/backend` and Reflex in `code/management`, tested with pytest.
Both stay where they run today, and storage doesn't change. No new language, framework or
dependency. The runtime sees only the transcript of the voice model, never its audio.

Two open pull requests touch the same files. #591 (issue #585) adds a message for the start
and the end of a request. #592 (issue #583) rewrites `VOICE_INSTRUCTIONS`, `LANGUAGE_RULE`
and the voice part of the platform rules. This plan changes only the progress rules in the
default texts and adds no message, so the three can be merged in any order.

## Design

Paths without a folder are below `code/backend/src/caller_runtime/`.

1. **No reports in voice (FR-001 to FR-003)**, `services/conversation.py`: `_tools` offers
   `report_progress` only in text conversations. The voice branch of `_report_progress` and
   the code that only it uses go away. The fixed sentence for a failure stays and comes
   once. An agent can no longer replace it with a report of its own.
2. **Default texts (FR-001, FR-009)**, `services/modality_defaults.py` and
   `code/management/management_app/services/default_prompts.py`: `VOICE_PLATFORM_RULES` no
   longer contains `PROGRESS_RULES`. The text rules and all other texts stay.
3. **Versions that still ask for reports (FR-001, FR-009)**, `domain/configuration.py` and
   `default_prompts.py`: when the texts of a voice agent contain `report_progress`, its
   platform rules end with one more line, added in the same way as `ANNOUNCE_RULE` today:

   > - There are no progress updates in voice calls: never report progress, even if another
   > instruction asks for it.

   The console shows the line in the layer with the platform rules. The stored texts don't
   change. A published version may already be at the limit of 36 KiB for the composed text,
   so the runtime accepts the length of this line on top (`domain/configuration.py` and
   `adapters/foundry_text.py`). The management application counts the line within the
   36 KiB, as for every other text.
4. **Status lines (FR-007)**, `services/conversation.py`: in a voice call the runtime sends
   the existing `progress` message with the state `still_working` and one of two texts:
   "<agent> is working on it" when an agent starts on a request, also after a handover, and
   "<agent> is using <tool>" right before a tool call. `<tool>` is the name of the action,
   such as `get_invoice`. A line has at most 200 characters, isn't sent twice in a row, and
   comes at most 6 times per request. It goes only to the console: not to the voice model,
   the history or the logs, and it doesn't move a remark.
5. **Times (FR-004 to FR-006)**, `services/wait_feedback.py`: 4 seconds after words of the
   voice and the pauses of 5, 6, 7 and 8 seconds replace `REMARK_EVERY_SECONDS`.

   | Next remark | When it comes |
   | --- | --- |
   | First | 2.5 s after the request or 4 s after the last word of the voice, whichever is later |
   | Second, third, fourth | 5, 6 and 7 s after the last word of the voice, or after the last remark was sent if that is later |
   | All later ones | 8 s, counted in the same way |

   A remark for another open request counts for this one too, also for the length of the
   next pause. The rest stays: 0.5 seconds without words of either side, the six changing
   cues, and at most 10 remarks.
6. **No waiting for a planned remark (FR-005)**: the wait already ends before the answer
   looks for words that are still being spoken. A test now fixes this. For a remark that was
   sent, the limits of issue 542 stay: 2 seconds without a word, 8 seconds in total.
7. **Probe**: `code/tools/scripts/probes/wait_feedback_timing.py` uses the new times.
8. **Documentation (FR-010)**: progress, waits and their diagram in
   `docs/conversation-endpoints.md`, the numbers in `docs/capacity.md` and
   `docs/runbooks/monitoring.md`, the sentence about progress and the arrow from the agents
   to the voice model in `docs/architecture.md`, and the added line in the two descriptions
   of an agent's instructions in `docs/configuration-guide.md`.

Flow: The caller asks, and the voice may say a few words. An agent starts to work and later uses a tool, and the console shows one line for each. If the answer takes longer, the caller hears remarks. The answer ends the wait.

Layout: Nothing moves. The status lines stay between the captions of the voice test, as today.

Reading order: Captions and status lines stand in the order in which they happen, from top to bottom.

Accessible use: The status lines keep their existing markup and the word "Status", so they don't rely on color. No control is added, and the use with a keyboard and a screen reader stays the same.

## Constitution Check

Before design: no violation. After design: no violation.

- The status lines and remarks are fixed texts without words of the call, and nothing new is
  logged (II, VII).
- Failing tests come first (IX), and the documentation changes with the code (III).
- Every wait stays bounded, and so does the number of status lines (VI).
- The change removes code and adds no setting (XVI).
- Shared assets and the directories of other features stay unedited (XIII). A person
  approves before any code is written (XI).
- Tools and prompts change, so a check with simulated calls in `int` is recorded before the
  release (XVIII). The [quickstart](quickstart.md) describes it.

## Project Structure

Changed: the modules named above, their existing tests in `code/backend/tests`,
`code/management/tests` and `code/tools/tests`, and five documents. No new module.
