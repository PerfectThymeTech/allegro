# Tasks: Move a published version from stage to stage with GitHub Actions

Full commands are in [quickstart](quickstart.md). Write the tests first within each task and
test only what can break. Record observations with `gates.py log` or in the pull request,
never here. Before each commit, compare the new product lines with the
[table of the plan](plan.md#new-lines): if the total would pass 580, stop and ask the
maintainer. Keep the design's reuse: no second check, list of changes, draft store or
publish. Change no file with values of `int`.

Paths without a folder in front are below `code/management/management_app/`, and paths that
start with `tests/` are below `code/management/`.

## Phase 1: US1 and US4 — a stage answers the check access and nobody else (P1)

**Goal**: a console exports and checks for the right sign-in only. **Independent test**: call
each route with each kind of token.

- [X] T001 [US4] Accept the two accesses (FR-012, FR-013, SC-004). First add `tests/unit/test_move_access.py`: one table with the right role; the other role, both roles, a person's token, another audience or tenant, older than 30 minutes, expired; the setting left out (no route), empty and wrong (the console doesn't start, as with its other switches); the setting without Console v2 or without stored drafts (the console doesn't start); the reviewed fingerprint without the setting is the same as before, and with it another one. Then add `verify_move` and `MoveAccess` to `security.py`, `CALLER_VERSION_MOVE` to `settings.py` and `live.py`, and the three paths to `reflex_security.py`, only if the setting is there. `code/tools/tests/test_application_settings_contract.py` compares the console with Terraform: name the setting there as one that Terraform doesn't know yet, like `CALLER_DRAFT_APPROVAL`, until T006. Also describe the accesses in `docs/security.md`.
  Source: [contract, Access](contracts/move-version.md#access), D1, F7. Expected: only the right token passes, and a console without the setting behaves as before.
  Check: the quickstart unit test, `ci.py check` and `verify_docs.py` pass; the existing sign-in and fingerprint tests pass unchanged.
- [X] T002 [US1] Export and check through the routes (FR-002 to FR-005, FR-009, FR-010, FR-015, SC-003). First add `tests/integration/test_version_move.py` with two live consoles on fixtures: export of live, an older and an unknown version; the file has the bytes of the editor's export; changes equal those of **Releases** and have no text; live gives no change; missing parts in `stops`; required quality check and second person in `needs`; platform rules; damaged, newer and too large files with their status; an export without `file`; a missing and an unknown field; no audit log, no answer; a cookie; drafts of people stay untouched. Then add `services/version_move.py` with `export` and `check`, `api/version_move.py`, their place in `composition.py`, the shared record in `services/drafts.py`, and the action and reason in `services/audit.py`, and the small change in `services/revision_changes.py`. Link the routes from `docs/version-file.md`.
  Source: [contract, Routes](contracts/move-version.md#routes), [data model, Audit](data-model.md#audit). Expected: a check changes nothing but the audit.
  Check: the quickstart integration test, `ci.py check` and `verify_docs.py` pass; the existing export, import and audit tests pass unchanged.

## Phase 2: US2 and US3 — publish, and go back (P1)

**Goal**: a stage publishes what was checked and says which run did it. **Independent
test**: publish, open the version on **Releases**, and go back.

- [X] T003 [US2] Publish the checked version with its run (FR-007, FR-008, FR-010, FR-011, FR-015, SC-003, SC-005). First extend `tests/integration/test_version_move.py`: publish and going back with one console as source and target; live, file or result changed since the check publishes nothing; the same publish twice makes one version; `stops` and `needs` publish nothing; a draft left by a failed publish is replaced and a person's draft stays; the release note and the run are in the version; a version without a run, also from an import by an editor, is stored as before; after a move, publishing live once more in the console without an import leaves no run in the live version, and the schema from before this feature accepts it (recovery); the conversation service's projection has no run; each access is refused on every other route of the console, taken from the list of its routes. Extend `code/backend/tests/unit/test_workload_identity.py`: a token with one of the two roles is refused. Then add `publish` to `services/version_move.py` and the route, `DraftOrigin.run` in `services/version_file.py`, which `services/drafts.py` sets only for the workflow, and `VersionOrigin.run` in `models/configuration.py`, which gets it from there. Generate `code/contracts/configuration.schema.json` again.
  Source: [contract, Routes](contracts/move-version.md#routes), [data model](data-model.md#versionoriginrun-and-draftoriginrun-optional), D3, F8. Expected: exactly the checked content is live, once.
  Check: the quickstart unit and integration tests, the named backend test, `ci.py check` and `verify_docs.py` pass; the existing publish and projection tests pass unchanged.
- [X] T004 [US2] Show the run in **Releases** (FR-011). First extend `tests/browser/test_releases.py`: a version with a run has the link **Workflow run** after its origin, reachable by keyboard with a visible focus in both themes, and one without a run has none. Then add the link to `pages/releases.py` and one sentence to `docs/configuration-guide.md`.
  Source: [plan, Layout and Accessible use](plan.md#design). Expected: source, number and link stand together.
  Check: the named browser test, `ci.py check` and `verify_docs.py` pass.

## Phase 3: US1, US2 and US3 — the workflow (P1)

**Goal**: one start moves a version. **Independent test**: the client moves a version between
two local consoles.

- [ ] T005 [US1] Add the workflow and its client (FR-001, FR-002, FR-004 to FR-009, FR-012, FR-016, SC-001, SC-003, SC-005 to SC-007). First add `code/tools/tests/test_move_version_workflow.py`: start by hand only, **check only** on by default, permissions, pinned actions, repository and branch, environment and concurrency of the publish job, where the publishes of one target wait for each other with `queue: max` while the job *check* has no group, and which needs the job *check* and has no condition that runs it after a refused or expired approval; inputs only through `env`, no stage set up; and for the client each refusal with its sentence, no redirect, a wrong and the highest version number, a newer file that says to move the images first, a lost answer after a publish, something missing only after the publish, and names with markup, percent signs, blank lines and links that stay text. Extend `tests/integration/test_version_move.py`: the client runs all steps between two local consoles over HTTP, with only GitHub and Entra replaced; **check only**, nothing to change with and without `needs`, a problem, a required quality check, publish and going back end as in the [contract](contracts/move-version.md#workflow); no summary, output or log has a text of the version, the file or a token. Then add `.github/workflows/move-version.yml` with `MOVE_STAGES` empty and `code/tools/scripts/move_version.py`.
  Source: D4, D5, D7, F2, F6. Expected: the workflow ends as the contract says and is set up for no stage.
  Check: the quickstart tests of tools and integration, `ci.py check` and `python3 tooling/ci/check_action_pins.py` pass.

## Phase 4: US4 — set up a stage (P1)

**Goal**: an administrator can switch a stage on and off again. **Independent test**: plan and
preview with and without `version_move`.

- [X] T006 [US4] Create the two accesses with Terraform and the identity script (FR-012 to FR-014). First extend `code/infra/terraform/app_environment/tests/composition.tftest.hcl`: without `version_move` there is no identity, trust or setting; with it there are two identities without an Azure role, and both rules have exactly the claims of the [contract](contracts/move-version.md#access), also `repository_id`. Extend `code/infra/scripts/identity/tests/Initialize-Identity.Tests.ps1`, and let `FakeAz.ps1` beside it keep the roles of a service principal: without it the same calls as before; with `version_move` in the file of the environment two roles and two assignments; a second run changes nothing; a preview writes nothing. Terraform refuses `version_move` without Console v2 or without stored drafts. Then add `version_move.tf`, the variable with its check in `variables.tf` and the setting in `container_apps.tf`, all in `code/infra/terraform/app_environment/`, and the parts of `code/infra/scripts/identity/Initialize-Identity.ps1`. In the settings contract test, move the setting to those that Terraform knows. Leave `int.tfvars.json` as it is. Describe identities and roles in `docs/runbooks/platform-security.md`.
  Source: D1, D2, F1. Expected: nothing changes for `int`, and a stage that is switched on gets exactly the two accesses.
  Check: `terraform test` of `app_environment` and the Pester tests pass through `ci.py` or in CI; `ci.py check` and `verify_docs.py` pass.
- [ ] T007 [US4] Write the runbook `docs/runbooks/move-version.md` (FR-017, FR-013, SC-002) with the flowchart of the [plan](plan.md#design) in *How it works*, and link it from `docs/runbooks/README.md`, `docs/version-file.md` and `docs/security.md`. Name each step that an administrator does once: the setting and the new reviewed fingerprint in one reviewed pull request, and its apply; that the stage needs Console v2 and its stored drafts; the identity script with preview; the GitHub environment with its settings (F4); the job on `main` that shows only the three claims (F3); the addresses in the workflow; **check only** with live and an older version. Then: move a version, with the hint to read the texts in the console of the source before an approval; go back; each refusal and what to do; list who has the roles (F7); read the rule with `az rest` (F9); what the deployment identity can do (F5); the draft left behind (F8); switch off, with the earlier reviewed fingerprint, and how long a token still works; what to do before going back to older images. Link [#765](https://github.com/PerfectThymeTech/allegro/pull/765) for what moves and what stays, without repeating it, or `docs/stages.md` if it is on `main` by then.
  Source: [plan, Impact, rollout and recovery](plan.md#impact-rollout-and-recovery), [research, findings](research.md#independent-review-of-the-two-accesses). Expected: a person who doesn't know the feature can switch a stage on, move a version, go back and switch it off.
  Check: `verify_docs.py` and `ci.py check` pass; each sentence of a refusal in the runbook is in the client or the contract; the new product lines are at most 580.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004, and T003 → T005 → T007. T006 needs T001 and comes before T007.
The tasks share tests, settings and guides, so they run one after the other.

T001 and T002 are the smallest useful increment: a stage that can be asked for a check. The
feature is merged as a whole, and the merge switches nothing on.
