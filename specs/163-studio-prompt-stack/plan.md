# Implementation Plan: Agent Studio prompt stack and standard system

**Branch**: `copilot/feature-console-v2-prompt-stack` | **Date**: 2026-12-26 | [Spec #163](spec.md)

## Summary

Split today's composition into named layers, so that the stack, the total, the
preview and publishing all use one rule, and compare that rule with the runtime
in a test. Replace the v2 Instructions tab with the stack, and add one v2-only
module for the bar under the canvas. See [decisions](research.md) and
[derived data](data-model.md).

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","tasks","current scope"]}

Rationale: the server already composes these texts for publishing, so the page
only shows its result. Putting the text together or counting it in the browser
was rejected, because the page could then differ from what the agent receives.

Checks: a contract test that compares the management rule with the runtime;
unit tests for layers, sizes, limit, preview, edits, roles and the bar; the
extended Studio browser tests with one keyboard journey; the unchanged browser
suite of today's page. Commands are in the [quickstart](quickstart.md).

## Technical Context

Python and Reflex management app with the versions it already pins. Dialog,
switch, notice and clipboard come from Reflex and the existing v2 components. No
new dependency, endpoint, permission, setting, stored data, rule or limit. Tests
use pytest and the existing browser host with the v2 registry.

## Constitution Check

Before design: a reversible interface change inside the existing trust, access
and data boundaries, so the Standard track applies (X). No exception is needed.

After design, unchanged:

- **Security (II)**: every edit runs through the existing server-side editor
  check. Layers, preview and bar are empty unless that check has passed, and the
  status read checks the role again.
- **Simplicity (XVI)**: one rule instead of a second one, two v2 modules, and no
  new shared component.
- **Tests, documentation, accessibility (IX, III, XVII)**: in the same change as
  the behavior.
- **Logging (VII)**: nothing new is logged; refused edits are recorded as today,
  without the text.
- **Human decisions (XI)**: approval comes before code. Stop for renewed review
  if scope or risk grows.

## Interaction design

Flow: select an agent → choose Voice or Text → read the layers and the total →
open the prompt or the addition → edit it in place → the sizes and the total
follow after a pause in typing or when the field loses focus → preview the full
text and copy it. A locked layer or a part of the bar leads to its section in
Channels; unsaved Studio edits are kept, as with the navigation links today.

Layout: one column in the inspector or drawer. Layers are rows with a name, a
size and one action; the open one grows into its text field with size and limit.
Locked layers have a lock icon and "set in Channels". The voice frontend sits
above the voice stack, set apart from it. The total closes the stack, followed
by a warning for each mode over the limit. The bar is one line under the canvas
and above the warnings bar, with a voice and a text part that wrap when narrow.

Reading order: name and community, Voice/Text switch, voice frontend (voice
only), platform rules, global prompt, agent prompt, addition, total and
warnings, handover description, Preview full prompt, Try in Test Lab. On the
page: canvas, standard system bar, warnings bar, inspector.

Accessible use: every action is a native button or link whose name includes its
layer. An open layer reports its expanded state. Add moves focus into the new
field; Remove moves it to Add. Sizes, "empty", "New", "Changed" and the limit are
text, never color or a bar alone. The limit warning is announced politely. The
preview dialog has a title, scrolls by keyboard, confirms Copy as text, closes
with Esc and returns focus to its button. Without the tester role, Try in Test
Lab stays focusable, is announced as unavailable and gives its reason.

## Project Structure

1. `code/management/management_app/services/default_prompts.py`: named layers;
   `compose` joins them, with an unchanged result.
2. `code/management/management_app/pages/studio_inspector/instructions.py`: the
   tab and its v2-only state.
3. `code/management/management_app/components/studio_standard.py` (new): the bar
   and its status read, next to the warnings bar's module.
4. A few lines each: `code/management/management_app/pages/studio.py` places the
   bar; `code/management/management_app/state/settings.py` opens the Channels
   section named in the link; `code/management/management_app/components/studio_menu.py`
   lets the Test agent button take a label and a reason ID.
5. `code/backend/tests/contract/test_modality_defaults.py`, `code/management/tests/`
   and `docs/`: tests and descriptions. No runtime code changes.

The canvas belongs to #397, and the Handovers and Tools tabs to #405 and #406.
Merge `main` before the first code change and before the last push.

## Rollout and recovery

The v2 console is off by default, so nothing changes for today's users. Reverting
the pull request restores the previous tab; no data needs converting.
