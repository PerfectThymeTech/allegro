# Implementation Plan: The microphone button in Test Lab says what it does

**Branch**: `copilot/bugfix-microphone-button-status` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

One place in the page sets the name of the large microphone button. It will set "Mute the microphone" or
"Unmute the microphone", and no longer "pressed". Two style rules use "pressed" to know whether the
microphone is on. They get another mark, so the button looks as it does today.
See [decisions](research.md), [data](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

Rationale: Standard. A screen reader says something new at one button. No request, permission, stored data, log, dependency or Terraform changes, and a revert brings the old name back.

Checks: the tests in [quickstart.md](quickstart.md), first of all the one that fails today, then `ci.py check` and the required CI jobs.

## Technical Context

Python 3.15 with Reflex, and the existing browser code of Test Lab. Nothing is stored. Tests use pytest and
Playwright. No performance goal is affected.

## Constitution Check

Checked before and after design; no violation.

- **I, II, IV to VIII**: one page of an existing app. No service, contract, data, log or infrastructure changes.
- **III**: the fix updates the two documents that describe the button.
- **IX**: the failing test comes first.
- **X, XI**: Standard. A person answered the clarify round. Implementation waits for approval.
- **XIII**: only this feature's directory, the page, its tests and its documents change.
- **XVI**: no new control, text or helper. One attribute replaces another.
- **XVII**: see *Page*. Axe checks the page in every state of a voice test.
- **XVIII**: no agent changes.

## Design

**Name.** `updateComposer()` in `components/lab_audio_js.py` already runs after every change of the
microphone: a press of the button, the small control, Space, and the start and end of a test. There the
name becomes "Mute the microphone" or "Unmute the microphone". It stays "Start voice" outside a test. The
line that sets `ariaPressed` goes away.

**Look.** Two rules depend on "pressed" today:

| Rule | Today | After |
| --- | --- | --- |
| Light button while the microphone is off (`pages/test_lab.py`) | `aria-pressed=false` | `data-microphone=off` |
| Outline in forced colors while it is on | `aria-pressed="true"`, a rule for the whole app in `theme.py` | `data-microphone=on`, a rule for this button only, in `pages/test_lab.py` |

`theme.py` doesn't change, because other buttons need its rule.

**Not touched.** The small control, "Mute replies", the status and its announcements, the keys, and
everything that captures or plays sound.

## Page

Flow: Start voice → **Mute the microphone** → press, small control or Space → **Unmute the microphone** → again → **Mute the microphone** → Stop → **Start voice**. "Checking" and "Speaking" don't change the name.

Layout: Unchanged in every state, in both themes and in forced colors.

Reading order: Unchanged: microphone button, devices, status, message field, Send.

Accessible use: The button has a name that says the action, and no "pressed". Whether the microphone is on comes from the status and from "Muted" or "Listening", which are announced when it changes. The small control keeps its fixed name with "pressed" (Q1).

## Rollout and recovery

Merging deploys nothing. Only the console changes, so there is no order. The older console brings the old
name back.

## Project Structure

```text
code/management/management_app/components/lab_audio_js.py   name and mark
code/management/management_app/pages/test_lab.py            two style rules of the button
code/management/tests/browser/test_test_lab.py              the test that fails today, and the name after a restart
code/management/tests/browser/test_lab_voice_bars.py        the name in every state of the status
docs/configuration-guide.md, docs/management-frontend.md    the two actions
```

## Risks

- **#611 (#603) may change `lab_audio_js.py` too.** It has only a spec so far. This change replaces two lines
  there and none that play sound. `main` is merged before the first task and before the last push.
