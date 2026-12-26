# Tasks: Agent Studio lenses, zoom and minimap

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each task's commit. Record observations in ledger
history or the PR, never here.

No setup or foundation phase is needed: the canvas, the card data and the
controls exist. Merge `main` before T001 and again before the last push.

## Phase 1: US1, see who has an addition (P1)

Independent test: switch through the three views with every combination of additions.

- [ ] T001 [US1] Add the view control, the fading and the announcement in `code/management/management_app/components/studio_view.py`, mark the cards in `code/management/management_app/components/studio.py`, and place the control next to the title in `code/management/management_app/pages/studio.py` (FR-001–003, FR-011–012, SC-001). First extend `code/management/tests/browser/test_studio.py`: exactly the agents without the addition fade, for each combination of additions, a disabled agent and a selected one; faded names keep 4.5:1 contrast in both themes; communities and lines stay the same; a card follows when its addition changes in Voice or Text; each change is announced once with the right numbers, also with a collapsed community; and a change sends nothing to the server. Describe the views in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` (quickstart) pass.

## Phase 2: US2, zoom and open the outline (P1)

Independent test: reach both limits with buttons and keys, fit, and open and close the outline.

- [ ] T002 [US2] Add the toolbar, the keys and the outline's Esc to `code/management/management_app/components/studio_view.py`, use them in `code/management/management_app/components/studio.py` instead of the default zoom buttons, and remove the Outline button and its server state from `code/management/management_app/pages/studio.py` (FR-004–007, FR-011–013). First add `code/management/tests/unit/test_studio_view.py`, which runs the script in Node like `code/management/tests/unit/test_configuration_draft.py`: steps from uneven levels, both limits, and which key does what, including Ctrl, Alt and Cmd. Then extend `code/management/tests/browser/test_studio.py`: a button at its limit does nothing and keeps the focus, fit stays between 20 and 100 percent, keys do nothing in a text field or outside the canvas, Esc returns the focus, and the canvas fits on a size change only until the editor zooms or moves. Use "Show outline" in the v2 browser tests that click "Outline", and describe the toolbar with a table of the keys in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass, including the unchanged `code/management/tests/browser/test_configuration_editor.py`.

## Phase 3: US3, find the way in a large configuration (P2)

Independent test: jump to a distant community with 50 communities and 200 agents.

- [ ] T003 [US3] Add the minimap and the size rules for toolbar, legend and minimap to `code/management/management_app/components/studio_view.py` and place it in `code/management/management_app/components/studio.py` (FR-008–009, SC-002). First extend `code/management/tests/browser/test_studio.py` with 50 communities and 200 agents: selected, unreachable and invalid communities are marked, a click and a drag move the canvas without changing the zoom, a zoom step, a view change and a jump each show within 200 ms, the minimap is hidden from assistive technology and takes no focus, on a small canvas it is hidden, and toolbar, legend and minimap never overlap, with or without the minimap. Describe it in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.

## Phase 4: US4, come back to the same view (P2)

Independent test: change view, zoom and position, reload, then open the page as another user.

- [ ] T004 [US4] Save and restore the view in `code/management/management_app/components/studio_view.py` and use it in `code/management/management_app/components/studio.py` (FR-010–011, SC-003). Follow `RememberedView.lens`, `RememberedView.zoom`, `RememberedView.x` and `RememberedView.y` in [data-model.md](data-model.md). First extend `code/management/tests/unit/test_studio_view.py` for valid, missing, damaged and out-of-range values, refused storage and no user, and `code/management/tests/browser/test_studio.py`: a reload restores all of it without an announcement, and it stays when the canvas then changes its size; another user gets a first visit, more than 400 card entries don't remove it, an automatic fit isn't saved, and a position without any item fits instead. Describe it in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `ci.py quick` and `ci.py test` pass.
- [ ] T005 [US4] Add one keyboard-only journey in both themes with reduced motion to `code/management/tests/browser/test_studio.py`: change the view, zoom to a limit, fit, open the outline, close it with Esc and select an agent (FR-012, SC-004). Correct what it finds in `code/management/management_app/components/studio_view.py`, and update the `test_studio.py` row in `docs/testing.md`. Compare the page with the images in #162 in both themes as the quickstart describes.
  Check: `ci.py test` and `ci.py check` pass, and both themes match the layout and character of the images.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005. T001 alone is a usable increment; T003 and T004
need the provider and the marking of the editor's moves from T002. One commit per
task and no parallel work, because the tasks share the module, the canvas and the
test file.
