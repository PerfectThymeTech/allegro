# Tasks: Agent Studio prompt stack and standard system

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each task's commit. Browser tests wait for what the page
shows, never for a time. Record observations in ledger history or the PR, never
here.

No setup or foundation phase is needed: the editor state, actions, limits and
composition exist. Merge `main` before T001 and before the last push.

## Phase 1: US1 and US2 — see the layers and edit the agent's own (P1)

Independent test: compare both stacks of an ordinary, an entry and a pre-defined agent with the composed text, and edit one text in place.

- [X] T001 [US1] Split `compose` in `code/management/management_app/services/default_prompts.py` into named layers that it joins, with an unchanged result ([Layers](data-model.md#layers); FR-002, FR-005). First extend `code/backend/tests/contract/test_modality_defaults.py`: for voice and text, the management text equals the runtime's `compose_instructions` in content and byte length, with and without the announce rule, additions, blank and missing texts, and non-ASCII characters. Extend `code/management/tests/unit/test_default_prompts.py` for the names and order of the layers and that joining the ones that aren't blank gives `compose`.
  Check: `ci.py quick` (quickstart) passes; the publishing tests are unchanged.
- [X] T002 [US1] [US2] Replace the prompt and addition fields in `code/management/management_app/pages/studio_inspector/instructions.py` with the Voice/Text switch and the stack: locked layers with their size and a link to Channels, the voice frontend above the voice stack, and the prompt and addition edited in place with Add, Remove, Restore default, size, limit and the New or Changed mark (FR-001–004, FR-010–012). Show the limits of `Agent.prompt`, `Agent.voiceAddition` and `Agent.textAddition` from [data-model.md](data-model.md#limits-of-the-agents-own-texts) with the existing constants. Reuse `edit_agent` and `restore_default_prompt`, and send an edit after 500 ms without typing or on leaving the field. Keep the description field as it is until T004. Open the section named in the address in `enter_channels` of `code/management/management_app/state/settings.py`; an unknown one opens Voice. First add `code/management/tests/unit/test_studio_prompt_stack.py`: order, size and "empty" of the layers for each kind of agent in both modes, saved draft settings, a layer with only spaces, the mode kept and the open layer closed for another agent, New and Changed, Add and Remove, a text over its own limit that says so and still counts, a refused edit that keeps the last text, and nothing without the editor role; and in `code/management/tests/unit/test_settings_state.py` the section from the address. In `code/management/tests/browser/test_studio_inspector.py` and `code/management/tests/browser/test_studio.py`, change only the steps that use the replaced fields, and check that typing a sentence sends fewer edits than letters. Describe the stack in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass, including the unchanged `code/management/tests/browser/test_configuration_editor.py`.

## Phase 2: US2 and US3 — length, full text and who reads the description (P1)

Independent test: take an agent over the limit in one mode and back, preview both modes, and read the description help of each kind of agent.

- [X] T003 [US3] Add the total, the warning for each mode over the limit and the preview dialog with Copy to `code/management/management_app/pages/studio_inspector/instructions.py` ([Total and limit](data-model.md#total-and-limit); FR-005, FR-006, SC-001, SC-002). First extend `code/management/tests/unit/test_studio_prompt_stack.py`: total and preview equal `compose` with unsaved edits, exactly at the limit there is no warning and one byte more gives one, the same result as the existing publishing validation in both modes, the mode that isn't selected is named, and the preview is empty while closed and after the editor role is lost. Describe both in the two guides.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T004 [US2] [US3] Rename the description to Handover description with its readers, leave it out for pre-defined agents, show the limit of `Agent.description` from [data-model.md](data-model.md#limits-of-the-agents-own-texts), and add Try in Test Lab in `code/management/management_app/pages/studio_inspector/instructions.py` ([Handover description](data-model.md#handover-description); FR-007, FR-008). Give the Test agent button in `code/management/management_app/components/studio_menu.py` a label and reason ID as optional arguments. First extend `code/management/tests/unit/test_studio_prompt_stack.py` for the three kinds of agent and for both roles, with a unique reason ID; update the field list in `code/management/tests/browser/test_studio_inspector.py`. Describe both in `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.

## Phase 3: US4 — standard system and keyboard journey (P2)

Independent test: read the bar with a known and an unknown model, open both sections, and complete the journey with the keyboard only.

- [ ] T005 [US4] Add the bar and its background status read in `code/management/management_app/components/studio_standard.py` and place it under the canvas, above the warnings bar, in `code/management/management_app/pages/studio.py` ([Standard system bar](data-model.md#standard-system-bar); FR-009, FR-010). First extend `code/management/tests/unit/test_studio_prompt_stack.py`: configured and default voice, a missing status, a failed read that gives "model unknown" without an error, nothing without the editor role, and no text in the logs of a failed read or a refused edit (SC-003). Describe it in the two guides.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T006 [US4] Extend the existing keyboard journey in `code/management/tests/browser/test_studio_inspector.py`, which runs in both themes and at 1440 and 360 px, with: switch mode, edit the prompt, add and remove an addition, preview, close with Esc, and open Channels on the right section from the bar with the edit still there on return (FR-011, SC-004). Correct what it finds in the two v2 modules, and in `docs/testing.md` update the `test_studio.py` row and add the missing one for `test_studio_inspector.py`. Compare the page with the images in #163 as the quickstart describes.
  Check: `ci.py test` and `ci.py check` pass, and both themes match the layout and character of the images.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005 → T006. T001 and T002 are a usable increment.
One commit per task and no parallel work, because the tasks share the tab and the
test file.
