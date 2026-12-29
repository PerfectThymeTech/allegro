# Implementation Plan: Try a new simulated caller, and correct six wrong texts in Console v2

**Branch**: `copilot/fix-console-v2-simulated-caller-issues` | **Date**: 2026-12-29 | **Spec**: [#527](spec.md)

## Summary

The caller that can't be tried comes first. Its panel and the number of callers have the
same cause: an event that runs once per visit instead of once per change. The other five
corrections change what is counted, listed or named. See [decisions](research.md),
[data](data-model.md) and [how to verify](quickstart.md).

Rationale: Everything needed exists already: small `rx.memo` readers that run again when their key changes, one function that counts passed conversations, the safe formatting of Test Lab, the reasons of advisory judges and the names in the live version. So no new setting, route, stored field or dependency is needed.

Checks: The tests for the new caller, the pass rate and the advisory failure fail without the correction and pass with it. For the other faults the test that already looks at the place is extended. `ci.py check` runs the linters, type checks and repository checks; Project checks run the complete suite in CI. See [quickstart](quickstart.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, security","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 and Reflex 0.11 in `code/management`, with small browser scripts in the
components; pytest and Playwright. The console stays where it runs today, and storage
doesn't change. No new language, framework, dependency, setting, route, stored field,
permission or log event.

## Design

Flow: Choose **New caller**, fill in the form, choose **Save**, then **Try one call**: the conversation starts without a reload. Selecting a stored caller reads its last conversation. After each save and archive the card **Run** reads again. On Quality and in "Latest run", **Open conversation** also works for a conversation that only an advisory judge failed.

Layout: No new area and nothing moves. Advisory failures are rows below the other failures, with a small chip that says "advisory". Formatted answers stay in their bubbles; wide tables and code scroll inside the bubble.

Reading order: Unchanged. In the list, failures that count for the gate come before the advisory ones. In a row the mark comes after the name, as "New in your draft" does.

Accessible use: The button of an advisory row has "advisory" in its accessible name. A reason for a start that can't happen shows in the panel's existing notice, which is announced. The focus doesn't move when a panel reads again. Formatted lists, headings and tables are real elements.

Impact: Editors and testers see other numbers for runs in which only some conversations have a verdict, also for runs of the past, because the numbers are counted on each read. The verdict, thresholds, rates of judges and the release gate stay. Model answers are formatted in two more places, under the rules of Test Lab.

Rollout: One release of the management image, without a migration, setting or order of steps. The backend doesn't change.

Success and failure checks: Success: the steps of the [quickstart](quickstart.md) in `int`, with one new text caller and one run in which no judge can block a release. Failure: "Last conversation" stays on "Loading…", a percentage shows for a run without a verdict, or an answer loads something by itself.

Recovery: Deploy the previous image or revert the pull request. Nothing stored changes, so the old version reads everything as before.

All paths are below `code/management/management_app/`.

### Simulated callers

1. **Panel (FR-001, FR-002)**, `components/caller_try.py`, `state/caller_try.py`:
   Reflex runs `on_mount` once per page visit, also when the `key` of the element changes.
   So a small `rx.memo` component with the selected caller as its key starts
   `open_panel(caller)`, as `standard_status_reader` does in Agent Studio. The event takes
   the ID, so the panel is always about the caller that was mounted. The guards against
   late answers stay.
2. **Start (FR-002)**, `state/caller_try.py`: when `act` can't start, it sets the existing
   notice instead of returning silently: save the caller first, one channel is needed, or
   the last conversation is still being read. A second press while a start is under way
   stays without effect.
3. **Number of callers (FR-003)**, `components/caller_runs.py`: the hidden element that
   should read again has the same fault. It becomes the same kind of `rx.memo` reader,
   with `message_id` as its key, as the hidden element has today.
4. **Transcript (FR-004)**: `shown_messages` in `state/caller_try.py` adds the tree of
   `services/formatted_text.py` to an agent's message of a text conversation. A message of
   the caller or of a voice call gets none. `state/run_view.py` does the same for the
   dialog. A small browser component draws the tree. The part of `format` in
   `components/live_audio_js.py` that builds the elements moves unchanged into a shared
   script, which both use. Without a valid tree the plain text stays.

### Quality, Releases and Conversations

5. **One count (FR-005, FR-006)**, `services/run_summary.py`: `share()` inside `summarize`
   counts only the conversations that ended and have a judge that can block a release. The
   others can't get a verdict, also when they broke. It is the only place that counts "N of
   M passed". All pages take their numbers from it:
   - `state/quality.py`: no edit. It already shows "–" and no "0 of N" for an empty share.
   - `state/caller_runs.py`: `_shown` uses `summary.share` instead of its own count, and no
     sentence when it is empty. `caller_results` says "no verdict" when a caller's
     conversations ended without one, and "cancelled" as before.
   - `state/datasets.py`: `_last_result` says "No verdict on R…" for an empty share of a run
     that ended without a verdict.
   - `services/quality_gate.py`: no edit. It sends numbers only for a run that passed or
     failed.
6. **Advisory failures (FR-007, FR-008)**: `ConversationSummary` also names the first
   advisory judge that failed the conversation, with its reason. `standing` doesn't change.
   `failure_rows` in `state/run_view.py` puts these conversations after the others, marked
   "advisory", without a comparison. `components/run_view.py` shows the mark. The number of
   further failures counts both kinds, in `state/caller_runs.py` and in `failed_others` of
   `state/quality.py`. `comparison_note` there looks only at failures that count for the
   gate. `components/quality.py` needs no edit: its sentence shows when the list is empty.
7. **Quality step (FR-009)**, `components/draft_card.py`: for the own draft the step says
   "See Ready to publish? on this page." when that card has a quality result, "Not
   available yet." without the evaluation setting, and otherwise "Only the author can check
   this draft."
8. **Agents of a draft (FR-010)**, `state/conversations.py`,
   `state/conversation_timeline.py`: the ID of a tested draft doesn't start with
   `revision-`. For it, `_names_of` takes the names from `read_active()` and doesn't cache
   them, because the live version changes. `Names` gets the text for an agent that isn't
   there: "Agent of a draft" here, "Unknown agent" otherwise. When nothing is live or the
   read fails, "Unknown agent" stays. `state/conversation_export.py` has its own lookup and
   stays (FR-011).

### Files that other pull requests change

| File | Here | Elsewhere |
| --- | --- | --- |
| `state/conversations.py` | the name lookup and the fallback in `_row` | #526: imports, `load`, `load_more`, the waiting and latest rows |
| `state/quality.py` | only `failed_others` and `comparison_note` | no overlapping lines found |
| `components/quality.py` | no edit | no overlapping lines found |
| `services/run_summary.py` | `share()` and `conversation()` | #517: one argument in `scores()` |

#517 brings runs with voice callers. If it merges first, the dialog keeps their messages
plain by the channel of the conversation.

### Documentation (FR-012)

`docs/management-frontend.md`: "Try one call", "Run all callers", "Quality", Conversations
and Releases. `docs/architecture.md`: a conversation without a verdict isn't in the count.

## Constitution Check

Before design: no violation. After design: no violation.

- Roles and ownership checks stay (I, II, IV, V). Model answers are untrusted: HTML stays
  text, only listed elements are built, links must be `https` and nothing loads by itself
  (II). Nothing new is logged (VII).
- Failing tests come first (IX), and the documentation changes with the code (III).
- No abstraction without two users: the shared script serves Test Lab and the transcripts
  (XVI). Names, focus and announcements are covered (XVII).
- Shared assets and other features' directories stay unedited (XIII). A person approves
  before code (XI).
