# Tasks: Add MCP servers and their tools in the console

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md), [contracts](contracts/),
[quickstart](quickstart.md)

Run the commands from the repository root. In each task, write the tests first and see them fail for the
named reason. `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`, and
`<management>` is `uv run --directory code/management --no-sync python -m pytest -q`. `<terraform>` is
`uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check --no-scan`, after
the same command with `prepare` once. After each task,
`<ci> check` passes, and after each change of a document also
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. Record observed results in
the ledger, not here. No test contacts a real server.

## Phase 1: Foundational - the address rule, the contract and the setting

**Goal**: Everything the stories share, with the setting off. Nothing changes for users.

- [X] T001 Make the check of an address complete in `code/management/management_app/services/capability_policy.py` and `code/management/management_app/adapters/public_tools.py` (FR-004, FR-005, SC-004)
  Add `public_address` and use it for an entered address and at each connection, as the plan's section *How we make sure that an address is public* says. Look up only IPv4, ask for uncompressed answers, refuse compressed ones before unpacking (no `Content-Encoding` and `identity` are accepted), and use the limits of the plan for MCP servers only. Remember the first refusal as the plan defines it, block later requests, and let `code/management/management_app/adapters/mcp.py` fail the call. In the same commit, refuse a public range for the network in `code/infra/terraform/bootstrap/variables.tf`, with a case in `code/infra/terraform/bootstrap/tests/composition.tftest.hcl` and a sentence in `docs/azure.md`. Tests go to the new `code/management/tests/unit/test_mcp_servers.py`: every row of the plan's table, every other spelling of a host, a redirect, another path, a name that points to an inner address at each request of one call, a refused background GET, DELETE and notification that each end the call, a compressed and a too large answer, a background answer that breaks a limit, a server that answers GET and DELETE with 405 and still works, and too many requests and too many bytes in one call.
  Check: `<management> tests/unit/test_mcp_servers.py tests/integration/test_mcp_policy.py tests/contract/test_capability_gateway.py` passes; before the change, the rows marked as allowed today and the background requests fail. `<terraform>` passes, and its new case fails before the change.
- [ ] T002 Add version 2.7.0 of the configuration in `code/management/management_app/models/configuration.py`, `code/management/management_app/models/capabilities.py`, `code/management/management_app/services/configuration_publication.py`, `code/management/management_app/services/configuration_validation.py`, `code/management/management_app/services/issue_wording.py`, `code/backend/src/caller_runtime/domain/configuration.py` and `code/backend/src/caller_runtime/domain/visibility.py` (FR-004, FR-008, FR-020, SC-006)
  Follow `contracts/configuration.md` and the rules of `data-model.md` for `mcpConnections.address`, `mcpConnections.credentialRef`, `mcpConnections.connectionId`, `mcpConnections.approvedEndpointRef`, `reviewedCapabilities.inputSchema`, `reviewedCapabilities.allowed`, `allowed.description`, `allowed.readOnly`, `allowed.allowedBy` and `allowed.allowedAt`. The runtime accepts 2.7.0 and gets neither the address nor the person. In the same commit, generate `code/contracts/configuration.schema.json` and update `code/contracts/README.md`, the versions in `docs/architecture.md`, `docs/configuration-guide.md` and `docs/conversation-endpoints.md`. Tests go to the new `code/management/tests/unit/test_mcp_server_configuration.py`, `code/management/tests/contract/test_runtime_configuration.py` and `code/backend/tests/unit/test_configuration_cache.py`: old versions keep number and hash, and each broken rule is refused, also an address together with a credential.
  Check: `<management> tests/unit/test_mcp_server_configuration.py tests/unit/test_configuration_validation.py tests/contract/test_runtime_configuration.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_configuration_cache.py` pass; before the change, 2.7.0 is refused.
- [ ] T003 Add the setting, off by default, in `code/management/management_app/settings.py`, `code/management/management_app/live.py`, `code/management/management_app/composition.py`, `code/infra/terraform/app_environment/container_apps.tf` and `code/infra/terraform/app_environment/variables.tf` (FR-016)
  If it is absent, the reviewed fingerprint stays as it is. If it is on, the fingerprint changes. In the same commit, describe it in the table of settings of `docs/configuration-guide.md` and add it to `code/tools/tests/test_application_settings_contract.py` in the same way as the other optional settings. Don't change a file of an environment.
  Check: `<management> tests/contract/test_entrypoint.py` and `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_application_settings_contract.py` pass, and so does `<terraform>`; before the change, the new cases fail because the setting is unknown.

## Phase 2: User Story 1 - Add a server and see its tools (P1)

**Goal**: An editor enters an address and sees the tools or one plain sentence.

**Independent test**: The dialog lists the tools of a local test server.

- [ ] T004 [US1] List the tools of a server in `code/management/management_app/adapters/mcp.py`, `code/management/management_app/services/capability_gateway.py` and the new `code/management/management_app/api/mcp_servers.py` (FR-002, FR-003, FR-005, FR-016, FR-017)
  Follow `contracts/mcp-servers-api.md`. Share the code that opens a connection between listing and calling. Tests go to `code/management/tests/unit/test_mcp_servers.py` and the new `code/management/tests/contract/test_mcp_servers_api.py`: each code of the contract that a list can return, the marks, a tool beyond the limits, more than four requests at a time, the setting off, a user without the editor role, a forged request, and a marked text in the server's own instructions that appears in no answer. A name that points to an inner address gets the same answer as an unknown name.
  Check: `<management> tests/unit/test_mcp_servers.py tests/contract/test_mcp_servers_api.py` passes; before the change, the request doesn't exist.
- [ ] T005 [US1] Add the button and the steps *Address* and *Tools* in the new `code/management/management_app/state/mcp_servers.py`, the new `code/management/management_app/pages/studio_inspector/mcp_servers.py`, `code/management/management_app/pages/studio_inspector/manage_tools.py`, `code/management/management_app/pages/tools.py` and `code/management/management_app/state/editor_draft.py` (FR-001, FR-002, FR-003, FR-008, FR-016, FR-019)
  Follow *The dialog* in the plan. Tests go to the new `code/management/tests/browser/test_mcp_servers.py`, with a local test server in `code/management/tests/editor_app.py`: by keyboard only, each problem as one sentence, a tool that can't be chosen with its reason, no button if the setting is off, focus and announcements, and 320 px.
  Check: `<ci> frontend` once, then `<management> tests/browser/test_mcp_servers.py` passes; before the change, the button is missing.

## Phase 3: User Story 2 - Try a tool before an agent uses it (P1)

**Goal**: An editor sees what an agent would get.

**Independent test**: **Try it** shows the result and its duration, before and after saving.

- [ ] T006 [US2] Add **Try it** in `code/management/management_app/services/capability_gateway.py`, `code/management/management_app/adapters/mcp.py`, `code/management/management_app/api/mcp_servers.py`, `code/management/management_app/state/mcp_servers.py` and `code/management/management_app/pages/studio_inspector/mcp_servers.py` (FR-005, FR-006, FR-008, FR-013, FR-018, SC-005)
  A call and a try share the code that makes one text of a result, cuts it and adds the note. Tests go to the files of T004 and T005: JSON, nested JSON, plain text, several texts, an exact and a longer result, an error of the tool, a missing confirmation, a tool that changes data, a block, a timeout, a second try while one is running, and a marked input and result that appear in no log and no audit record.
  Check: `<management> tests/unit/test_mcp_servers.py tests/contract/test_mcp_servers_api.py` and `<management> tests/browser/test_mcp_servers.py` pass; before the change, the request doesn't exist.

## Phase 4: User Story 3 - Allow tools and give them to agents (P1)

**Goal**: The allowed tools are part of the draft and can be given to agents.

**Independent test**: Save, find the server and the tool in the list of changes, give the tool to an agent, and publish.

- [ ] T007 [US3] Save the server and the allowed tools in `code/management/management_app/state/mcp_servers.py`, `code/management/management_app/state/editor_draft.py`, `code/management/management_app/pages/studio_inspector/mcp_servers.py`, `code/management/management_app/models/capabilities.py`, `code/management/management_app/services/drafts.py`, `code/management/management_app/api/configuration.py`, `code/management/management_app/services/configuration_validation.py` and `code/management/management_app/services/revision_changes.py` (FR-001, FR-007, FR-009, FR-010, FR-016, FR-017)
  The console's server writes `allowed.allowedBy` and `allowed.allowedAt` of `data-model.md`, also for the direct request that replaces the configuration, and never takes them from the browser. Tests go to `code/management/tests/unit/test_mcp_server_configuration.py`, `code/management/tests/contract/test_mcp_servers_api.py` and `code/management/tests/browser/test_mcp_servers.py`: the confirmation is needed, the same address can't be added twice, a forged name or time is replaced, unchanged tools keep theirs, an address that isn't public is refused when a draft is sent without the page, the list of changes names server and tool, an earlier version keeps what it had, and with the setting off only unchanged servers can be published. In the same commit, describe the dialog in `docs/configuration-guide.md`.
  Check: these three files and `<management> tests/unit/test_revision_changes.py` pass; before the change, **Save** is missing.

## Phase 5: User Stories 4 and 5 - An answer from a tool, and a tool that changed (P1)

**Goal**: A published tool answers, and a changed one is refused until an editor allows it again. Both stories are one phase because the comparison is part of each call.

**Independent test**: A published tool of a local server answers. After its description changes there, the call is refused and the Tools tab says **Changed**.

- [ ] T008 [US4] Let the gateway call allowed tools in `code/management/management_app/models/capabilities.py`, `code/management/management_app/services/capability_policy.py`, `code/management/management_app/services/capability_gateway.py`, `code/management/management_app/adapters/mcp.py` and `code/management/management_app/composition.py` (FR-008, FR-011, FR-012, FR-013, FR-016, FR-018, SC-003, SC-005)
  Compare before each call, as *A call* in the plan says, and make sure that a refusal inside the connection stays a refusal. Tests go to `code/management/tests/unit/test_mcp_servers.py` and `code/management/tests/contract/test_capability_gateway.py`: the description, inputs or a mark changed; the tool is gone; another tool of the same server still works; a block, an unpublished tool and the setting off are refused; a block still works after the server is removed and added again; and the tool is never reached in a refused call. In the same commit, update both diagrams and the text in `docs/runbooks/capabilities.md` and the diagram in `docs/architecture.md`. The runbook also says how to stop a server, that a block doesn't cover another path or name, and what to publish before going back to an older release (plan, *Recovery*).
  Check: `<management> tests/unit/test_mcp_servers.py tests/contract/test_capability_gateway.py tests/integration/test_mcp_policy.py` passes; before the change, each call is refused.
- [ ] T009 [US4] Give the agent the description and inputs, mark the texts and report a refusal in `code/backend/src/caller_runtime/services/conversation.py` (FR-012, FR-013, FR-014)
  Follow *In the runtime* in the plan. Only tools with a description change; all others behave as before. Tests go to the new `code/backend/tests/unit/test_console_tools.py`, by text and by voice: the agent gets name, description and inputs; description and result carry the fixed sentence; a refused call reaches the agent and the turn goes on; a timeout ends the turn as today. In the same commit, describe it in `docs/conversation-endpoints.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_console_tools.py tests/unit/test_conversation.py` passes; before the change, the agent gets only a code and no inputs.
- [ ] T010 [US5] Show the states and allow a changed tool again in `code/management/management_app/services/agent_tools.py`, `code/management/management_app/state/agent_tools.py`, `code/management/management_app/state/mcp_servers.py` and `code/management/management_app/pages/studio_inspector/mcp_servers.py` (FR-012, FR-015, FR-016)
  Tests go to `code/management/tests/unit/test_agent_tools.py`, `code/management/tests/unit/test_agent_tools_state.py` and `code/management/tests/browser/test_mcp_servers.py`: the list of servers with each state and the order of states in `data-model.md`, **Changed** in the Tools tab, the comparison, and **Allow again** followed by publishing and a call that works. In the same commit, describe the states in `docs/configuration-guide.md`.
  Check: these three files pass; before the change, a changed tool looks like every other tool.

## Phase 6: Polish

- [ ] T011 Get the independent review of the built rule and compare the size with the plan (FR-021)
  An agent that didn't write the code reviews the address check, the comparison, the roles and the setting in the built code. Fix what it finds, with a test for each fix. Write the result to the section *Independent review of the built rule* of `specs/723-add-mcp-servers/research.md`. Count the new lines of product code for each file, compare them with the plan, and put both into the pull request.
  Check: the section has a verdict and no open finding of critical or high severity, and `Project checks` passes.

## Dependencies and execution order

T001, T002 and T003 come first, in this order. T004 needs T001 and T003. T005 needs T004. T006 needs T005.
T007 needs T002 and T006. T008 needs T007. T009 needs T002. T010 needs T008. T011 is last. No task runs in
parallel, because most of them change the same files. Each task is one commit and one push, and the
setting stays off everywhere.

After the merge, a maintainer turns the setting on in `int` with a separate pull request. Then SC-001 and
SC-002 are checked with the steps of [quickstart.md](quickstart.md).
