# Implementation Plan: Console v2 - Save test cases from Test Lab and conversations

**Branch**: `copilot/feature-save-test-cases` | **Date**: 2026-12-27 | **Spec**: [#158](spec.md)

## Summary

One dialog in its own module, opened from Test Lab and from the conversation detail. It shares the
form of the Datasets page and saves with the existing `save` of `services/evaluation.py`.

Rationale: the form, its limits and messages, the role check and the versions exist since #119 and
#130, so this adds no endpoint, field, setting, permission or storage;
[rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, hosted on Azure Container Apps, with datasets in the
existing Cosmos DB container of #119. Tests use pytest and Playwright, checks Ruff and the type
checker of `ci.py check`. No new dependency. The backend, its contract and Terraform stay as they
are.

Flow: choose **Save to dataset** or **Turn into test case** → the dialog opens with the turns or the
recorded flow and reads datasets, agents and scenarios → correct the turns, fill in the rest, confirm
→ **Save** → the dialog closes and the page links to the dataset. A refusal keeps the dialog open
with its reason and everything entered.

Layout: a dialog with one column that scrolls inside a narrow screen. In Test Lab its button stands
between the voice choice and **New session**; in the conversation detail left of **Copy id**.

Reading order: title, where the case comes from (for a conversation its agents, tools and outcome,
and that the words weren't stored in the record), turns, name, scenario, expected agent with the last
agent, expected outcome, dataset, who will see the case, confirmation, message, **Cancel**
and **Save**.

Accessible use: every field has a visible label, and its problem is linked to it. A disabled button
names its reason in text that a screen reader gets too. Opening moves the focus into the dialog,
a refusal to the first problem, closing and saving back to the button. The result is a polite status.

Impact: what a person said or typed in a test session lasts in a dataset that every editor and
tester can read, instead of at most 30 days for its owner. Earlier versions keep a removed case.
No new Azure resource and no recurring cost; a save writes one version and one audit record.

Rollout: merging activates nothing. The buttons need the v2 shell (#297) and the evaluation setting
(#273), which are off everywhere. The independent privacy and security review is due before #273.

Success and failure checks: a save shows its new version on the Datasets page. A failure shows in
the dialog; the existing audit records count saves and refusals without any text of the case.

Recovery: leave the evaluation setting off or revert the change. Saved cases stay ordinary cases that
an editor can remove on the Datasets page.

Checks: state tests for the saves that can go wrong, and one keyboard journey through both places in
both themes. CI runs `ci.py check` and `ci.py test`. See [validation](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Decisions left to the plan

- **Shared form.** The case fields and their helpers move out of `pages/datasets.py` and
  `state/datasets.py` into shared modules that both pages use. The Datasets page behaves as before.
- **"Test Lab saves" has a fixed item ID**, a constant in the code. It is always the first choice,
  also before it exists.
- **A save reads the latest version, adds the case and saves**, at most three times when someone else
  was faster. The rules are in [data-model.md](data-model.md#save).
- **The confirmation is checked on the server**, and it starts unchecked each time the dialog opens.
- **Case names are unique in a dataset**, compared as the import does.
- **Turns are one per line**, as on the Datasets page. A line break inside a message, or between
  messages that were said before one answer, becomes a space. The editor sees the result.
- **Reads and saves run in the background**, so that a slow answer never holds up the controls of a
  running session (`state/test_session.py` does the same). After 10 seconds the dialog says so.
- **Turns leave the browser only when the dialog opens.** The page state drops them when the dialog
  closes, after a save and when the page loads.
- **The agent next to the field** is only shown. In Test Lab it is the one that answered last, read
  from the page. In the conversation detail it is the record's current agent, called "Last agent",
  because a handover changes it before the new agent answers.
- **The event that brings the turns has exact types**, so the existing guard refuses a malformed one
  before Reflex can log its text.
- **The heading of the detail is "Conversation".** The line below gets the zone, the start and the
  duration from `components/time_display.py`; a running conversation has no duration yet.

## Risks

| Risk | Control |
| --- | --- |
| Real personal data ends up in a dataset | Notice and confirmation, checked on the server; the editor sees every turn first |
| A case is lost or saved twice | Expected version on every save; `wrote` tells whether an earlier attempt arrived |
| A tester or a former editor saves | Role checked by the service on every read and save; the button is hidden only in addition |
| Text of a case in logs | No new log event; tests look for the text after a save, a failure and a malformed event |
| #159 changes the same files | Own browser module; edits to its files only place the button and read the turns |

## Constitution Check

Passes before and after design, without an exception.

- Azure hosting and storage stay as they are (I). The server decides about role and confirmation,
  and only needed text is sent (II). Docs change with the code (III). No text of a case is logged
  (VII). Tests come first (IX).
- Merged but switched off, with the privacy and security review deferred to #273; the
  [ledger](gates.md) has the record that needs approval (X). Approval precedes code (XI).
- No second form, endpoint or stored value (XVI). The journey meets WCAG 2.2 AA in both themes
  (XVII).

## Project Structure

Paths are under `code/management/` unless they start with `docs/`.

- `management_app/state/case_form.py`, `management_app/components/case_form.py` (new): the case form,
  moved from the Datasets page.
- `management_app/state/save_case.py`, `management_app/components/save_case.py` (new): the dialog, its
  save and "Test Lab saves".
- `management_app/components/save_case_js.py` (new): reads the turns in Test Lab and updates its button.
- `management_app/state/datasets.py`, `management_app/pages/datasets.py`: use the shared form.
- `management_app/pages/test_lab.py`, `management_app/components/lab_audio_js.py`: only the lines that
  place the button and connect the module.
- `management_app/state/conversation_timeline.py`, `management_app/state/conversation_panel.py`,
  `management_app/components/conversation_panel.py`: the recorded flow, the button and the heading.
- `tests/unit/test_save_case.py`, `tests/browser/test_save_case.py` (new), and the existing tests of
  the conversation detail and the Datasets page where the heading or the form moved.
- `docs/management-frontend.md`, `docs/configuration-guide.md`, `docs/security.md`, `docs/testing.md`.

## Other changes in flight

Merge `main` before the first code change and before the last push.

- **#447** (#159, replay) keeps every message the caller says before an answer in `lab_turns_js.py`.
  Today only the last one stays. If #447 isn't in `main` yet, make the same line changes here, so
  that the merge is empty.
- **#441** (audio cases) edits the case form of the Datasets page. If it is in `main` first, move its
  version of the form. This dialog still saves text cases only.
