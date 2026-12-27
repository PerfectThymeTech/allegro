# Tasks: Console v2 · Releases approval by a second person

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task and test only what can break, not each field, label or size. Record
observations with `gates.py log` or in the pull request, never here. Requests,
decisions and the page stay in the synthetic draft composition. Merge `main`
before the first code change and before the last push, and keep edits to files that
other open pull requests change to a few lines.

Paths without a folder in front are below `code/management/management_app/`, and
paths that start with `tests/` are below `code/management/`.

## Phase 1: US1 and US3 — the server refuses what nobody else approved (P1)

- [X] T001 [US1] Store request and decision with the draft (FR-003, FR-004, FR-005, FR-006, FR-007, FR-012, FR-013, SC-002, SC-003, SC-005). First add `tests/unit/test_release_approval.py` for the states in [data-model.md](data-model.md#states) and `tests/integration/test_release_approval.py`: an own draft; a missing role and a role lost before and after the decision; content changed during a request and after an approval by a save, a discard of one item, a load and **Update draft**; a save without a change; a decision on an older request; two approvers at once; a decision that changes nothing but the approval; the same operation sent twice; a reason that is too long or holds a secret; one audit record for each step; and no reason in a log, audit record or refusal. Extend `tests/contract/test_draft_review.py` with the statuses of the [contract](contracts/release-approval.md). Then add `services/release_approval.py` and store `StoredDraft.approval` with `state`, `request`, `requestedAt`, `content`, `decidedBy`, `decidedAt`, `reason` and `ended` as [data-model.md](data-model.md#storeddraftapproval-optional) defines them, through the files in step 2 of the [plan](plan.md#design). Whether approval is required and the role's name are parameters of the composition, off by default.
  Check: the quickstart unit, contract and integration tests and `ci.py check` pass; the existing draft tests pass unchanged.
- [X] T002 [US3] Refuse every publish without an approval where one is required (FR-001, FR-008, SC-001, SC-004). First extend `tests/integration/test_release_approval.py` with one test that sends every publish that exists today with approval required: v1 and v2 pages, access token, default prompts command, and drafts without a request, with an open, rejected or ended one, and with an approval of other content. Live stays unchanged, an approved draft and the first configuration succeed, and with the setting off everything publishes as before. Extend `tests/unit/test_live_settings.py`, `tests/contract/test_entrypoint.py`, `tests/integration/test_live_composition.py` and `tests/integration/test_apply_default_prompts.py`: absent settings keep the reviewed fingerprint, no deployed console serves a request or decision route, and each refused start of the [contract](contracts/release-approval.md#settings) gives its code. Then add the check to `adapters/configuration_repository.py`, the settings to `settings.py`, `live.py`, `composition.py` and `services/apply_default_prompts.py`, the code to `api/configuration.py` and its sentence to `services/issue_wording.py`. List both settings in `code/tools/tests/test_application_settings_contract.py` as known to the application only.
  Check: the quickstart unit, contract and integration tests and `ci.py check` pass; the existing publish tests pass unchanged.

## Phase 2: US1 and US4 — the right people hear about it (P2)

- [ ] T003 [US4] Create the role and notify approvers and the owner (FR-002, FR-011, FR-013, SC-005). First extend `tests/unit/test_notifications.py` and `tests/contract/test_notifications.py`: a request reaches every approver except the owner; a result reaches only the owner; a lost approval reaches nobody; an approver who isn't an editor gets nothing; other people's events don't shorten the list; `revision-published` stays as it is; and a failed notification doesn't undo the step. Extend `tests/unit/test_session_profile.py` for the user card, `code/infra/scripts/identity/tests/Initialize-Identity.Tests.ps1` for preview, one creation, no assignment and no role named, `code/infra/terraform/app_environment/tests/composition.tftest.hcl` with and without the role, and the tests of the two scripts in `code/tools/`. Then change the files in steps 4 and 5 of the [plan](plan.md#design), with `exceptFor` and `onlyFor` as [data-model.md](data-model.md#notification-events) defines them, and move the role's setting in `code/tools/tests/test_application_settings_contract.py` to those that Terraform passes. No environment file names the role.
  Check: the quickstart unit and contract tests, `run_pester.py`, `verify_terraform.py check` and `ci.py check` pass.

## Phase 3: US1 and US2 — ask, approve and send back on the page (P1)

- [ ] T004 [US2] Show the approval and act on it on Releases (FR-003, FR-005, FR-009, FR-010, FR-014, SC-006). First add `tests/unit/test_release_approval_state.py`: why a request or a publish isn't possible; each state for owner, approver and other editors; the second approver sees the first result; an unclear answer sends nothing again; a refused reason stays in the dialog; and a link from a notification to an open and to an ended draft. Add `tests/browser/test_release_approval.py` with one keyboard journey in both themes: request, reject with a reason, request again, approve and publish, on a narrow window at the end, with the existing contrast and axe checks. It waits for what the page shows, never for a time. Then add the modules in step 6 of the [plan](plan.md#design) and connect them in the files listed there.
  Check: the quickstart unit and browser tests and `ci.py check` pass; look at the page in both themes against the issue's image.

## Phase 4: Documentation

- [ ] T005 Describe role, setting and flow (FR-015). In `docs/configuration-guide.md`, describe both settings, what each refused publish means and what to do, and add the Mermaid sequence of request, approval and publish directly after the existing draft flow. In `docs/management-frontend.md`, describe section, card and notifications. In `docs/security.md`, describe who can approve, what an approval is bound to, what is stored and logged, and correct what it says about colleagues' drafts. In `docs/setup.md` and `docs/environments.md`, describe how the role is created, that nobody has it, and that #297 assigns it and switches approval on. In `docs/architecture.md`, say that an event can also address approvers or one person. Link the other guides to the diagram.
  Check: `verify_docs.py` and `ci.py check` accept the guides and the diagram.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004 → T005, without parallel work because the tasks share the
draft record, the settings and their tests. T001 and T002 are the smallest useful
increment: the server enforces the approval, and nothing can switch it on in a
deployed console. Rejecting (US2) is built with T001 and shown with T004.
