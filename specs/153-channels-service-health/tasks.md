# Tasks: Console v2 Channels service health and text explainer

Use [quickstart](quickstart.md) for full commands. Write tests first within each
task and push each task as one commit. Record observations in ledger history or
the PR, never here. Merge `main` before T001 and before the last push.

## Phase 1: US1 — see whether the services answer (P1)

- [X] T001 [US1] Show live health in the Service section (FR-001 to FR-004, FR-007, FR-008). First extend `code/management/tests/browser/test_channels_page.py`: the voice model down while the others answer, with every Status detail and no secret or full URL; the conversation service down; a failed check with **Retry** while a setting is unpublished; and one journey by keyboard in both themes that opens Service, reads the states and refreshes (SC-001). Replace the assertions on the fixed deployment values there. Then add the optional details to `service_health()` in `code/management/management_app/components/service_health.py`, and in `code/management/management_app/pages/channels.py` show it in Service and load it from the **Service** menu button. Update the Service health and Channels text in `docs/management-frontend.md`, including that the details Overview omits are in Channels, for editors, and the Channels text in `docs/configuration-guide.md` and `docs/testing.md`.
  Check: `pytest tests/browser/test_channels_page.py tests/browser/test_overview.py tests/browser/test_settings_page.py` (quickstart 2) passes with the Overview and Settings files unchanged.

## Phase 2: US2 — follow an old Status bookmark (P1)

- [X] T002 [US2] Lead `/status` to Overview in the v2 shell (FR-005, SC-002, SC-003). First update `code/management/tests/unit/test_frame_components.py` and `code/management/tests/unit/test_security.py` for the v2 pages, permitted pages and old addresses, with the legacy expectations unchanged, and extend `code/management/tests/browser/test_frame.py` for `/status` as an editor, a tester and a signed-out visitor in the v2 shell, with each state on Overview and no secret or full URL there (SC-002); the existing cases cover the legacy shell. Then change the `status` entry, the old addresses of Overview and the legacy projection in `code/management/management_app/page_registry.py`. Update the page table in `docs/management-frontend.md`.
  Check: `pytest tests/unit/test_frame_components.py tests/unit/test_security.py` (quickstart 1) and `pytest tests/browser/test_frame.py tests/browser/test_status_page.py` (quickstart 2) pass with the legacy Status file unchanged.

## Phase 3: US3 — understand how a text turn is built (P2)

- [X] T003 [US3] Explain how a text turn is built (FR-006, FR-008). First change `test_only_voice_explains_the_order_of_the_instruction_layers` in `code/management/tests/browser/test_channels_page.py` to expect the text explainer with its four parts in order and where each is edited, and none in Handovers and Service. Then add the card to `code/management/management_app/pages/channels.py` from the parts Voice uses, in the same column and stacking rule. Update the Channels text in `docs/management-frontend.md`.
  Check: `pytest tests/browser/test_channels_page.py` (quickstart 2) and `ci.py check` (quickstart 3) pass.

## Dependencies

T001 → T002 → T003. No parallel work: the tasks share the Channels page, its
browser file and `docs/management-frontend.md`. After T001, Channels holds every
Status fact, so T002 can retire the page.
