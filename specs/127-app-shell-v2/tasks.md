# Tasks: Allegro Console v2 app shell

Follow [the plan](plan.md) and [shell contract](contracts/shell.md). One
commit per checkbox after approval. Write and exercise the tests first within
each change; push only with the expected checks passing. Record results in
ledger history, not here. Paths are repository-relative; `app/` below means
`code/management/management_app/` and `tests/` means `code/management/tests/`.
Run the `ci.py` commands via the [quickstart](quickstart.md) from the root.
`Project checks` refers to `.github/workflows/ci.yml`.

## Phase 1: Setup

- [X] T001 Establish the legacy baseline in `tests/unit/test_frame_components.py`, `tests/unit/test_session_profile.py` and `tests/contract/test_entrypoint.py` (FR-013, SC-005). Reuse existing assertions; fill gaps for default export, route order, profile shape, titles, page events and unbound fingerprint. Check: `ci.py quick` (quickstart) passes against the unchanged shell.

## Phase 2: Foundational prerequisites

- [X] T002 Test and implement the shared versioned registry in `tests/unit/test_frame_components.py` and `app/page_registry.py` (FR-001–003, FR-013). Cover both orders, uniqueness, aliases, fixed targets, future one-entry extension, four role combinations and both tester policies. Use [data-model.md](data-model.md) `Page.id`, `Page.route`, `Page.group`, `Page.aliases`, `Page.access`, `Page.badgeProvider`. Check: `ci.py quick` (quickstart) accepts both projections, rejects collisions and retains the legacy default.
- [X] T003 Test then bind optional labels across `code/infra/terraform/app_environment/{variables.tf,container_apps.tf,tests/composition.tftest.hcl}`, `app/{settings,live,fingerprint}.py` and `tests/{contract/test_entrypoint,unit/test_live_settings,unit/test_fingerprint,unit/test_reviewed_fingerprint_authority}.py` (FR-005, FR-013). Use [data-model.md](data-model.md) `Display.code`, `Display.name`, `Display.description`, `Display.tenant`. Include management-only settings parity and optional-map parsing in `code/tools/tests/test_application_settings_contract.py`, validation and drift comparisons in `code/tools/scripts/{validate_environment,check_environment}.py` with `code/tools/tests/{test_validate_environment,test_check_environment}.py`. Document the binding and recovery in `docs/environments.md`. Check: `ci.py quick`, `ci.py check` and `verify_terraform.py check` (quickstart, Project checks) pass for omitted and synthetic bindings, reject invalid candidates and detect each changed label. Confirm no checked-in environment binds the group, no runtime settings change, and legacy ignores absent or malformed inputs with its prior hash.

## Phase 3: US1 — Identify the deployment (P1)

**Independent test:** Compare two synthetic profiles and signed-out views;
only an authenticated v2 view shows the corresponding labels and title.

- [X] T004 [US1] Test profile, renewal, logout, invalid session and isolation in `tests/unit/test_session_profile.py` and `tests/integration/test_live_composition.py`; wire explicit selection through `app/{composition,security,management_app}.py` (FR-005, FR-013). Derive permission order from [data-model.md](data-model.md) `Session.roles`, `Session.pages` and the selected registry. Keep the shipped export and server on legacy and preserve the health-only path. Check: `ci.py quick` and `ci.py test` (quickstart) show additive v2 fields on authenticated reads and extension only, unchanged legacy profile and no cross-app leakage.
- [X] T005 [US1] Test and render the v2 environment card, header pill, tenant breadcrumb and session-bound title in `app/components/frame.py` and `tests/unit/test_frame_components.py` (FR-006–009, SC-002). Include existing mark, gradient line, theme slot and text-only hover/focus explanations. Check: `ci.py quick` (quickstart) verifies neutral initial title, no static labels and correct page metadata. Exercise actual sign-in, label changes and cleanup on the integrated host in T008.

## Phase 4: US2 — Reach authorized destinations (P1)

**Independent test:** Follow all five bookmark patterns and compare direct
access, page views, navigation and Overview cards with the role matrix.

- [ ] T006 [US2] Test exact returns, callback, aliases, unknown IDs, denied data calls and event values in `tests/unit/{test_session_profile,test_security,test_observability}.py` and `tests/integration/test_live_tester_access.py`. Wire registry projections into `app/{security,observability,management_app}.py`, `app/components/frame.py` and `app/pages/{dashboard,community_agent,settings,test_console,status}.py` (FR-001–004). Preserve pre-fork state imports, on-load bindings, card descriptions and guards. Check: `ci.py quick` and `ci.py test` (quickstart) confirm canonical returns only, `/` fallback, no alias view, no unauthorized data and unchanged legacy journeys.
- [ ] T007 [US2] Test then build grouped links, current-page cues, authorized Overview cards and optional badge resolution in `app/{page_registry,security}.py`, `app/components/frame.py`, `app/pages/dashboard.py` and `tests/unit/{test_frame_components,test_session_profile}.py` (FR-001, FR-009–010, SC-004). Use [data-model.md](data-model.md) `Session.badges`, `Badge.text`, `Badge.variant`, `Badge.accessibleText`. Check: `ci.py quick` (quickstart) verifies group filtering, accessible badge meaning, no provider call for denied pages and omission on absent, invalid or failed values.
- [ ] T008 [US2] Exercise US1 and US2 on an isolated v2 host in `tests/browser/{test_frame,test_shell}.py`; add explicit fixture selection in `tests/editor_app.py` and `code/tools/scripts/smoke.py` for both compile and serve, including fixture login targets and synthetic badges (FR-001–006, FR-010, FR-013, SC-001–002, SC-004). Preserve the default host and live-mode prohibition. Check: `ci.py frontend` then `ci.py test` (quickstart) prove sign-in from old bookmarks, allowed and denied destinations, matching title, links and content, rendered badge states, and no labels before sign-in or after expiry.

## Phase 5: US3 — Responsive navigation and account (P1)

**Independent test:** Complete the keyboard journey in both themes across
sidebar, rail and mobile Menu without losing focus or hiding page context.

- [ ] T009 [US3] Test then implement the user card, account menu, read-only profile and sign-out using `app/components/{frame,profile}.py` and `tests/browser/test_frame.py` (FR-011–012). Check: `ci.py test` (quickstart) verifies role words, initials, long names, arrows, Enter/Space, Escape, dialog focus return, protected logout, expiry, extension, same-user reauthentication and test-left notices. Preserve legacy Profile and Settings tests.
- [ ] T010 [US3] Test then complete responsive layout, padded and flush content, slots, landmarks, keyboard skip, visible focus, hover/focus tooltips and theme switching in `app/components/frame.py`, `tests/browser/{test_frame,test_theme}.py` and `tests/unit/test_frame_components.py` (FR-006–012, SC-003–004). Check: `ci.py test` (quickstart) covers both themes and contrast, 1440/1100/360 px, 1181→1180 and 768→767 transitions, scrollable navigation, rail badge names, avatar and Menu focus return. Long tenant hides before environment or page; no horizontal overflow.

## Phase 6: Cross-cutting verification

- [ ] T011 Document both modes, roles, Mermaid route flow, session, events and operational boundaries in `docs/management-frontend.md` and `docs/runbooks/monitoring.md`. Check `docs/{configuration-guide,conversation-endpoints,testing}.md` and `docs/runbooks/communities.md` for affected steps only. Verify with `verify_docs.py` (Project checks): links resolve and diagrams render; legacy instructions remain accurate until separate activation.
- [ ] T012 Prove upgrade and rollback in `tests/contract/test_entrypoint.py` and `tests/browser/test_frame.py` against T001 (FR-013, SC-005). Follow `specs/127-app-shell-v2/quickstart.md`; run `ci.py check`, `ci.py frontend`, `ci.py test`, `ci.py e2e` and `test_images.py` (Project checks). Confirm the shipped image still serves legacy and no checked-in environment enables v2. Record results and outstanding independent CI/review evidence in `specs/127-app-shell-v2/gates.md`; no live operations.

## Dependencies and implementation strategy

T001 → T002 → T003 → US1 (T004–T005) → US2 (T006–T008) → US3
(T009–T010) → T011 → T012. US1 is the first testable slice, not a
separate release. The merge milestone requires all three stories.
No independent parallel commits: the stories share registry, frame and
host wiring. Within each story, prepare profile examples alongside title
expectations, route cases alongside badge examples, and keyboard scenarios
alongside responsive cases respectively. Serialize browser runs.
