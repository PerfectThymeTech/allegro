# Tasks: Allow a tool again after it was turned off, removed or changed

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contract](contracts/security-blocks.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push. Each task is one pushed commit. In T002 and T003
write the tests first and see them fail. Before each push,
`uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.
Run the tests that a task names with `uv run --directory code/management --no-sync python -m pytest -q`.
Results go to the ledger's history, not here.

## Phase 1: Prove the check that remains (US1, US2)

**Goal**: Tests show that calls are refused without any stored block, before anything changes.
**Independent test**: the new tests pass on the code of today.

- [X] T001 Prove with tests, before any code changes, that the check against the published revision refuses every case that the lists cover today (FR-003, FR-004, SC-002). Only tests change.
  - In `code/management/tests/integration/test_mcp_policy.py`: one table with the rows of *The check that remains* in the plan (tool off, tool removed, connection off, connection removed, assignment removed, action removed, agent off, agent removed, community off, community removed). Each row has a permission record with three empty lists and is refused twice: for a conversation on the published revision, and for one that started while the tool was allowed. Further rows for changed constraints: a new conversation follows the new ones, and an earlier one makes only calls that fit both. If the tool points to another connection or destination, an earlier conversation is refused.
  - In `code/management/tests/integration/test_configuration_publication.py`, through the gateway with empty lists, for the local repository and the Cosmos double: a tool is turned off by a publication between the check and the admission. The gateway checks again, refuses the call and never reaches the tool.
  - These tests pass at once, because they describe what the code does today. If a case isn't refused, stop, log it and reopen the design. Don't add a rule.
  - Check: `tests/integration/test_mcp_policy.py tests/integration/test_configuration_publication.py` pass.

## Phase 2: Publishing stores no blocks (US1, US2)

**Goal**: An editor allows a tool again by publishing.
**Independent test**: each case is published, then published again as before, and the call works.

- [X] T002 [US1] Let `publication()` in `code/management/management_app/services/configuration_publication.py` carry the three lists and `policyVersion` over unchanged, with empty lists and version 1 for a first publication, and still write the permission record in the batch (`data-model.md`, `security-authority.disabledToolIds`, `security-authority.disabledConnectionIds`, `security-authority.revokedAssignments`, `security-authority.policyVersion`; FR-001, FR-002, FR-003, FR-004, FR-005, FR-009). Remove both warnings from `pages/studio_inspector/tools.py` and `pages/studio_inspector/manage_tools.py`, and what only served them: `_published` in `state/agent_tools.py`, and `published` in `services/agent_tools.py`.
  - Tests first in `code/management/tests/integration/test_configuration_publication.py` and `tests/integration/test_configuration_persistence.py`: for tool off, tool removed, connection off, assignment removed, and changed actions or constraints, one publication refuses the call and stores no block, and the next one allows it again. This also holds for a conversation that started while the tool was allowed (SC-001). One that started while the tool was off stays refused. A block on a tool, a connection and an action stays as it was, also if it is set during a publication, and the call stays refused (SC-003). The batch still replaces the permission record under its ETag, and its ETag changes. A tool outside the reviewed catalog stays refused.
  - Change the tests that expect blocks from publishing: in these two files, in `tests/unit/test_agent_tools.py` and in `tests/browser/test_studio_inspector.py`. There a tool with changed constraints stays **Reviewed**, a block set with the `PUT` shows **Blocked**, and neither warning is on the page (SC-004).
  - Documents that this makes wrong (FR-011): in `docs/configuration-guide.md` the row **Blocked**, the paragraph about calls that are blocked for good, and the one about revocations that accumulate; in `docs/runbooks/capabilities.md` what raises the policy version and that publishing adds blocks; `docs/runbooks/configuration.md` (*Tool enabled but denied*); `docs/runbooks/configuration-updates.md` with its diagram. Say that **Off** isn't a security measure, and that a security decision needs a block.
  - Check: `tests/integration/test_configuration_publication.py tests/integration/test_configuration_persistence.py tests/integration/test_mcp_policy.py tests/unit/test_permission_ordering.py tests/unit/test_agent_tools.py tests/browser/test_studio_inspector.py` pass.

## Phase 3: Read and lift security blocks (US3)

**Goal**: A manager reads the blocks and lifts chosen ones. Nobody else can.
**Independent test**: set a block, read it, publish, lift it with the ETag of a new read, and make the call.

- [ ] T003 [US3] Add the read and the lift as in the contract (FR-006, FR-007, FR-008, FR-010): both routes in `code/management/management_app/api/capabilities.py`, with one handler for the `PUT` and the lift; the removal in `authority_change` and in both stores of `adapters/configuration_repository.py`, with its own error in `models/permissions.py` for an empty request or an entry that isn't blocked, which stays a 422; the record of a lift in `services/audit.py` and in the outbox, which names the lifted entries (`data-model.md`, `AuditRecord.action`, `AuditRecord.reason_code` and `AuditRecord.lifted_blocks`); the new path in `composition.py`, `reflex_security.py` and `metrics.py`.
  - Tests first in `code/management/tests/contract/test_capability_gateway.py`: one table with each answer of the contract for both routes, among them a tester, the runtime, an application token and a missing browser proof; a refused lift changes nothing and is audited; the read holds the four fields only, and logs and records hold no known word from constraints.
  - In `tests/unit/test_permission_ordering.py`, for both stores: a lift removes only the named entries and raises `policyVersion` by one, also for blocks stored before at version 1; an entry that isn't blocked, or an old ETag, writes nothing; a lift during a publication isn't lost; a missing or damaged permission record refuses the read, the lift and the call.
  - In `tests/unit/test_configuration_bootstrap_audit.py`: the lift and its record are stored together or not at all, the record names exactly the lifted entries and is delivered once, also late, and a record whose action, reason and entries don't belong together is refused.
  - Mixed versions (SC-005), in the same two files: a permission record from before this change keeps its blocks and they can be lifted; an older publisher that stores a block next to a new one makes a lift with the earlier ETag fail, and both blocks stay and can be lifted; an outbox record with an action that the reader doesn't know is refused for reading, delivery and acknowledgment, and stays as it is.
  - In `tests/integration/test_configuration_publication.py`: after a lift the call works if the published revision allows it, and is refused if the tool is off or outside the reviewed catalog. Add the new path to the lists in `tests/integration/test_management_composition.py`.
  - In `tests/integration/test_live_composition.py`: the application as it is deployed refuses to publish a tool, and it refuses a call of that tool also after a block on it was lifted. No tool is reached (constitution X).
  - Documents and diagram (FR-011): in `docs/runbooks/capabilities.md` how to read, set and lift blocks from the browser, what `pending` and an error after a time limit mean, what to do before going back to an earlier image (stop lifting, then deliver pending records), that the record names the lifted entries, the sequence of the audit, and the new flowchart *What decides about a tool call*. Link it from `docs/runbooks/README.md` and from *Tools tab* in `docs/configuration-guide.md`. Name the read and the lift in `docs/security.md`, where it says what an application token never reaches.
  - Check: `tests/contract/test_capability_gateway.py tests/unit/test_permission_ordering.py tests/unit/test_configuration_bootstrap_audit.py tests/integration/test_configuration_publication.py tests/integration/test_management_composition.py tests/integration/test_live_composition.py` pass, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

T001 comes first, because the owner asked for the proof before the change. T003 follows T002, because both
change `docs/runbooks/capabilities.md` and the tests of publishing. None can run in parallel. The first usable
result is there after T002. A tool that an earlier publication blocked needs T003.

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, FR-005 | T002 |
| FR-003, FR-004 | T001, T002 |
| FR-006, FR-007, FR-008, FR-010 | T003 |
| FR-009 | T002, T003 |
| FR-011 | T002, T003 |

| Success criteria | Tasks |
| --- | --- |
| SC-001, SC-004 | T002 |
| SC-002 | T001 |
| SC-003 | T002, T003 |
| SC-005 | T003 |
