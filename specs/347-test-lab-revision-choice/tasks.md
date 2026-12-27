# Tasks: Test Lab revision choice

After approval, merge `main` (with #409), then run T001 to T008 in order. The runtime
accepts a choice before the console sends one, and earlier revisions work before
drafts, because they need no draft store. Each task is one commit that leaves every
check green: besides its own check, `ci.py check` passes after each. Change each
task's tests first and see them fail. `run/` is
`code/backend/src/caller_runtime/`, `mgmt/` is `code/management/management_app/`, and
`tests/` is `code/management/tests/` unless a path starts with `code/`. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`
([quickstart](quickstart.md)). N1 to N8 are the rows of
[What must never happen](plan.md#what-must-never-happen).

Keep edits to shared files to a few lines. Test what can break, not each label or
size. Browser tests wait for what the page shows, never for a time. Keep v2, drafts
and this feature off everywhere.

## Phase 1: US2 - Test an earlier revision (P1)

**Independent test**: in a host without drafts, publish two revisions that behave
differently and test the earlier one, while a session beside it uses the live one.

- [X] T001 [US2] Let the runtime run one session on the content that its permit names
  (FR-008 to FR-011; both [contracts](contracts/); data-model.md
  `StartPermit.revision`). Tests first in `code/backend/tests/`, for text and voice:
  the session uses the named content while a session beside it and the next one use
  the live revision, and the shared cache is unchanged (N6). It is refused, without
  falling back (N7), for each refusal in the runtime contract, a late answer, and a
  permit that names content which the admission didn't get. A permit with `origin`
  and a choice, and a public request with `revision`, are refused (N1). The permit
  vector without a choice stays as it is. Then change `run/domain/conversation.py`,
  `run/adapters/identity.py`, `run/adapters/configuration_client.py`,
  `run/services/admission.py` and `run/composition.py`, add the new route's template to
  the fixed list in `run/observability.py`, and describe the claim in
  `docs/conversation-endpoints.md`.
  Check: `ci.py test` passes.
- [X] T002 [US2] Serve published revisions to the runtime (FR-009;
  [contract](contracts/runtime-test-revision.md)). Tests first in
  `tests/contract/test_runtime_configuration.py`: each row of the contract table for
  revisions, no release note, title or author name in the answer, and the existing
  endpoint unchanged. Traces and metrics name the route's template, never the id
  (FR-013). Add the path to the exact list in
  `tests/integration/test_management_composition.py`. Then add
  `mgmt/api/runtime_test_revision.py` and `mgmt/services/test_revisions.py`, wire them
  in `mgmt/composition.py`, add the route to `mgmt/observability.py` and
  `mgmt/metrics.py`, and describe the endpoint in `docs/conversation-endpoints.md` and
  `code/contracts/README.md`.
  Check: `ci.py test` passes.
- [X] T003 [US2] Issue tickets for an earlier revision (FR-006, FR-008, FR-010, FR-012,
  FR-013; [contract](contracts/start-permit-revision.md); data-model.md
  `TicketRequest.revision`, `StartPermit.revision`, `AuditRecord.action` and
  `AuditRecord.reason_code`). Tests first in `tests/contract/test_browser_tests.py` and
  `tests/contract/test_permit_vector.py`: each management row for published revisions,
  one record per request that is written before the permit, no permit when that write
  fails (N8), no second record for a repeated request, a `denied` record for a
  conflicting request and for an application token (data-model.md, *Test audit record*),
  unchanged bytes and no record without a choice, no configuration text in logs or
  records, and a refused session when the runtime reports another revision (N7). The
  welcome agent and idle time in a text test come from the tested revision. Then change
  `mgmt/models/test_session.py`, `mgmt/api/test_sessions.py`, `mgmt/services/audit.py`,
  `mgmt/services/test_revisions.py`, `mgmt/adapters/text_relay.py`,
  `mgmt/adapters/backend_connection.py` and `mgmt/composition.py`, use the shared check
  in `mgmt/services/drafts.py`, and describe the ticket field in
  `docs/conversation-endpoints.md`.
  Check: `ci.py test` passes, with the restore tests unchanged.
- [ ] T004 [US2] Add the **Revision** picker for live and earlier revisions (FR-001 to
  FR-003, FR-006, FR-010, FR-014, FR-016). Tests first: in a new
  `tests/unit/test_test_revision_state.py`, what each role receives (number and date
  only without the editor role), 20 at a time, a failed read, a new live revision while
  the page is open, reasons for editors only, and the tools for the sentence of plan.md,
  *Tools*: exactly those that the server's unchanged rule refuses because of live (not
  allowed for that agent, switched off, another destination), and none otherwise; in
  `tests/browser/test_test_lab.py`, the ticket carries the choice and none for live, the restart question for text and
  voice with cancel and confirm, the disabled reason, a clear message when a test is
  refused or its content can't be read, that one sentence before the start when a tool
  can't run and no sentence when all can, and the Session tab, names and turn trace of
  the tested revision. Then add `mgmt/components/lab_revision.py` and
  `mgmt/state/test_revision.py`, and change `mgmt/services/test_revisions.py`,
  `mgmt/components/live_audio_js.py`, `mgmt/components/lab_audio_js.py`,
  `mgmt/components/lab_session.py`,
  `mgmt/state/test_session.py`, `mgmt/state/test_console.py`, `mgmt/pages/test_lab.py`
  and `mgmt/page_registry.py`. Update `docs/configuration-guide.md`, also with the rule
  on tools, and `docs/management-frontend.md`.
  Check: `ci.py test` passes, with `tests/browser/test_test_page.py` unchanged.

## Phase 2: US1 - Test my own draft (P1)

**Independent test**: change an agent in a draft and test it. The change shows, the
live revision is unchanged, and the copy is gone after the session.

- [ ] T005 [US1] Freeze a draft for one test (FR-004, FR-005, FR-007 to FR-010, FR-012,
  FR-016;
  data-model.md `FrozenCopy.id`, `FrozenCopy.kind`, `FrozenCopy.owner`,
  `FrozenCopy.namespace`, `FrozenCopy.source`, `FrozenCopy.revision`,
  `FrozenCopy.expiresAt`, `TicketRequest.revision`, `AuditRecord.reason_code`). Tests
  first in a new `tests/integration/test_test_copies.py`, with the synthetic draft host:
  publish checks stop a draft with problems, being behind live or changing platform
  rules doesn't, a tester without the editor role and a host without drafts are refused,
  only the caller's own draft is used (N3), a copy's id in a ticket request is refused
  and a used ticket can't start again (N2), a copy can't be published, listed, restored
  or read as a draft (N5), a changed copy is refused, a failed audit write leaves no
  copy (N8), and the copy is deleted when the session ends or breaks and unreadable
  after 15 minutes on the test clock (N4). A blocked tool, and a tool that only the
  draft allows, stay refused. A draft session ends when the editor role is removed, also
  while testers can test without that role. Then add `mgmt/adapters/test_copies.py` and
  change `mgmt/services/test_revisions.py`, `mgmt/api/runtime_test_revision.py`,
  `mgmt/api/test_sessions.py`, `mgmt/services/capability_gateway.py` and
  `mgmt/composition.py`. Add the sequence diagram to `docs/architecture.md`, link it
  from `docs/conversation-endpoints.md` and `docs/configuration-guide.md`, and add the
  threats to `docs/security.md`.
  Check: `ci.py test` passes, with the draft tests unchanged.
- [ ] T006 [US1] Show the own draft on the page (FR-001, FR-004, FR-005, FR-007,
  FR-014, FR-016). Tests first in `tests/unit/test_test_revision_state.py`: only an editor with
  a draft gets it, with its number of changes; notices for behind live, platform rules,
  problems, tools that live doesn't allow, and a draft that was published or discarded; "changed since" after a later
  edit; a lost editor role removes all of it. In `tests/browser/test_test_lab.py`: pick
  the draft, start, and see the notices and the Session tab. Then change
  `mgmt/state/test_revision.py`, `mgmt/components/lab_revision.py`,
  `mgmt/components/lab_session.py` and `mgmt/pages/test_lab.py`. Update
  `docs/configuration-guide.md`, also on tools that only the draft allows.
  Check: `ci.py test` passes.

## Phase 3: US3 - Drafts never leak (P1)

**Independent test**: try each forbidden use against the servers directly.

- [ ] T007 [US3] Prove the boundary across both services (FR-007 to FR-011, SC-002 to
  SC-006) in a new `tests/integration/test_test_revision_boundary.py`, with the real
  permit, endpoint and runtime checks connected: a draft test and a live test side by
  side, an editor role removed during a draft test, two editors with drafts, and an old
  runtime that refuses the permit. Fix what it finds in the files of T001 to T006, and
  correct `docs/testing.md`.
  Check: `ci.py test` passes.

## Phase 4: Look and proof

- [ ] T008 Merge `main`, then follow every step of
  `specs/347-test-lab-revision-choice/quickstart.md`. Extend one browser journey in
  `tests/browser/test_test_lab.py`: with the keyboard only, in dark and light, pick a
  revision, start, change it and confirm (FR-014). Compare the page with the image in
  #347 in both themes and widths, and prove that v2, drafts and this feature are off
  everywhere (FR-015). Put the screenshots in the pull request and the results in ledger
  history (`gates.py log`).
  Check: every step has its expected outcome.

## Dependencies

T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008. No task runs in parallel: they
share the permit, the ticket route or the page. Phase 1 is useful alone and works
without drafts.
