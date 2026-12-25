# Tasks: Agent Studio canvas and inspector

Use [quickstart](quickstart.md) for full commands from the repository root.
Write tests first within each behavior commit. Record observations in ledger
history or the PR, never here.

## Phase 1: Foundation — view data and canvas

- [X] T001 Derive the [card and edge data](data-model.md) (FR-002–004). First extend `code/management/tests/unit/test_graph_view.py` for entry, additions, tool and routable counts, combined states and the five edge kinds. Implement it in `code/management/management_app/services/graph_view.py` and expose it in `code/management/management_app/state/configuration_editor.py` without changing what the legacy canvas shows.
  Check: `ci.py quick` (quickstart) passes.
- [X] T002 Add the v2 canvas in `code/management/management_app/components/studio.py`: groups, cards, edge styles, legend, link handles on hover or focus, and selection by click, Enter or Space (FR-002–004, FR-006). Move the position, collapse and hidden-edge logic of `code/management/management_app/components/configuration_graph.py` into a hook that both canvases use. Extend the pairs in `code/management/management_app/theme.py` only for new colour combinations.
  Check: `ci.py quick` passes and the unchanged `tests/browser/test_configuration_editor.py` still passes (`ci.py test`, CI management jobs).

## Phase 2: US1 and US2 — edit beside the canvas (P1)

- [X] T003 [US1] Add `code/management/management_app/pages/studio.py` with the studio bar, messages, outline panel, canvas and inspector around the panels of `code/management/management_app/pages/community_agent.py`, and select it for the v2 registry only in `code/management/management_app/page_registry.py` and `code/management/management_app/management_app.py` (FR-001, FR-005, FR-008). First extend `code/management/tests/unit/test_frame_components.py` for the selection by registry, and add `code/management/tests/browser/test_studio.py` for every item state and edge kind, selecting from canvas and outline, editing and publishing, linking, and no page scrolling at the SC-002 sizes.
  Check: `ci.py test` passes, including the unchanged legacy browser suite.

## Phase 3: US3 — keyboard and narrow windows (P1)

- [X] T004 [US3] Turn the inspector into a drawer below 960 px in `code/management/management_app/components/studio.py`, with the "Add and tools" button, focus on opening, Esc and Close, and focus return (FR-006–007). First add to `code/management/tests/browser/test_studio.py` one keyboard-only journey (select, edit, close, continue) in both themes at desktop size and in the drawer, including an unpublished edit that survives closing.
  Check: `ci.py test` passes.

## Phase 4: Documentation and visual check

- [ ] T005 Describe the v2 page in `docs/management-frontend.md` and `docs/configuration-guide.md`, list the new browser file in `docs/testing.md`, and compare the page with the images in #136 in both themes as the quickstart describes (FR-001–008).
  Check: `ci.py check` (quickstart) passes and both themes match the layout and character of the images.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005. T003 already gives a usable desktop page;
T004 is required before merge. One commit per task, no parallel work.
