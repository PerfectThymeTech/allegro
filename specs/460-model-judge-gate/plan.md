# Implementation Plan: Let a judge that uses a model block a release

**Branch**: `copilot/feature-console-v2-judges-block-release` | **Date**: 2026-12-27 | **Spec**: [#460](spec.md)

## Summary

The server stops refusing the gate for a judge that uses a model. The Judges
page enables the switch, asks before it goes on, and shows a note wherever such
a judge can block.

Rationale: The refusal sits in one place on the server and one on the page. Lifting both and reusing the page's own question dialog and chips needs no new element, field or setting.

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Checks: `ci.py check` and the changed test files pass locally; Project checks run the complete suite in CI.

## Technical Context

Python 3.15 and Reflex in `code/management`; pytest with Playwright. No new
dependency, setting, stored field, log event or infrastructure. Stored judges
keep their format, so the version in the store doesn't change either.

## Design

Flow: Switch on; the dialog opens and the switch stays off. Confirm; the switch goes on and the threshold appears. Save. Cancel or Escape leaves it off. Switching off never asks.

Layout: The chip "Not checked against people" follows **Gate** in the list row and at the top of the judge, and wraps below it where space is short. The explanation stays below the switch, where the old text is today.

Reading order: Name, type, **Gate**, note. In the form: switch, explanation, then the instructions, as today.

Accessible use: The switch is described by the explanation. The dialog takes the focus, Escape cancels it, and the focus returns to the switch. The note is text with an icon, so it doesn't depend on color.

- **Server** (FR-001): `EvaluationService.checked` in `services/evaluation.py`
  loses the `unchecked` refusal. **Try it** uses the same check, so an unsaved
  judge with the gate on can be tried too. The editor check stays.
- **Question** (FR-002): `JudgesState.set_gate` opens a new value `gate` of the
  existing `question` when the judge uses a model and the gate goes on. A second
  event sets the gate after the confirmation. `keep` and `restore_focus` already
  handle cancel and focus. The dialog is one more `ask(...)` in `_questions()`,
  titled "Let this judge block a release?", with **Keep advisory** and **Let it
  block**. Its text: "Nobody has compared this judge with people, so it can be
  wrong and stop a good version."
- **Note** (FR-003): `_effect` in `pages/judges.py` gets the judge instead of
  the gate alone and adds the chip for a judge of type `model` that gates. The
  list rows already carry both values. `UNCHECKED` becomes the explanation:
  "Nobody has compared this judge with people yet. It can be wrong and stop a
  good version."
- **Threshold** (FR-004): unchanged; it already depends only on the gate.

The question protects against a mistake, not against misuse: an editor may
store the gate anyway, so the server doesn't ask for proof of the confirmation.

## Constitution Check

No violations.

- **II**: the editor check on the server stays and is tested for this case.
- **III**: `docs/architecture.md`, `docs/management-frontend.md` and
  `docs/testing.md` change with the code.
- **IX**: tests first within each task.
- **XVI**: no new abstraction, and the unused refusal code goes.
- **XVII**: the keyboard journey runs in both themes and at 320 px.
- **XVIII**: no prompt, tool or routing changes.
- Not affected: I, IV to VIII, XV.

## Project Structure

```text
code/management/management_app/services/evaluation.py    # accepts the gate
code/management/management_app/state/judges.py           # question, explanation
code/management/management_app/pages/judges.py           # switch, dialog, chip
code/management/tests/integration/test_evaluation.py     # accepted, tester refused
code/management/tests/unit/test_judges_state.py          # drop the old refusal case
code/management/tests/browser/test_judges.py             # confirmation and note
docs/architecture.md, docs/management-frontend.md, docs/testing.md
```

## Rollback

Revert the change. Versions stored with the gate on stay readable, because only
new versions are checked. The old version of the page lets an editor switch the
gate off, and refuses any other save while it is on.
