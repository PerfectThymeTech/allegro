# Tasks: MCP servers with a key or a sign-in

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md), [contracts](contracts/),
[quickstart](quickstart.md)

Run the commands from the repository root. In each task, write the tests first and see them fail for the
named reason. `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`, and
`<management>` is `uv run --directory code/management --no-sync python -m pytest -q`. `<terraform>` is
`uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check --no-scan`, after
the same command with `prepare` once. After each task, `<ci> check` passes, and after each change of a
document also `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. No test
contacts a real server or a real Key Vault. Count the new lines of product code after each task, as in the
plan's section *Size*, and record the count and the observed results in the ledger, not here. If the count
shows that the agreed limit won't be enough, stop and ask.

## Phase 1: Foundational - the version, the logs, the setting and the vault

**Goal**: Everything the stories share, with the setting off. Nothing changes for users.

- [ ] T001 Add version 2.8.0 with the sign-in of a server in `code/management/management_app/models/capabilities.py`, `code/management/management_app/models/configuration.py`, `code/management/management_app/services/configuration_publication.py`, `code/management/management_app/services/configuration_validation.py`, `code/management/management_app/services/issue_wording.py`, `code/management/management_app/services/revision_changes.py`, `code/backend/src/caller_runtime/domain/configuration.py` and `code/backend/src/caller_runtime/domain/visibility.py` (FR-001, FR-015, FR-018, SC-007)
  Follow `contracts/configuration.md` and the rules of `data-model.md` for `signIn.kind` and `signIn.keyName`. The runtime accepts 2.8.0 and doesn't get `signIn`. In the same commit, generate `code/contracts/configuration.schema.json` and update `code/contracts/README.md`, the versions in `docs/architecture.md`, `docs/configuration-guide.md`, `docs/conversation-endpoints.md`, `docs/versioning.md`, `docs/security.md` and `docs/runbooks/capabilities.md`, and `CHANGELOG.md`. Tests go to the new `code/management/tests/unit/test_tool_keys.py`, to `code/management/tests/unit/test_revision_changes.py`, `code/management/tests/contract/test_runtime_configuration.py` and `code/backend/tests/unit/test_configuration_cache.py`: each broken rule of *Integrity* about `signIn` is refused, old versions keep number and hash, and the list of changes names a changed sign-in.
  Check: `<management> tests/unit/test_tool_keys.py tests/unit/test_mcp_server_configuration.py tests/unit/test_revision_changes.py tests/contract/test_runtime_configuration.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_configuration_cache.py` pass; before the change, 2.8.0 is refused.
- [ ] T002 Keep keys out of the logs in `code/management/management_app/observability.py` (FR-011, FR-015, SC-002)
  Limit `httpx2` and `httpcore2` to warnings, and filter the values of a failed event out of the one logger of the page framework, as *Logs* in the plan says. Both start with one call that T003 makes only with the setting. Tests go to `code/management/tests/unit/test_observability.py` and the new `code/management/tests/integration/test_tool_key_secrecy.py`: a local server that puts a marked text into its status line, and an event with a marked value for which the queue of the page framework itself fails. Neither text is in the log, and the failure itself still is.
  Check: both files pass; without the call of T003, each marked text is in the log.
- [ ] T003 Add the setting, off by default, and the client of the vault in `code/management/management_app/settings.py`, `code/management/management_app/live.py`, `code/management/management_app/composition.py`, `code/management/management_app/services/configuration_validation.py` and the new `code/management/management_app/adapters/tool_keys.py` (FR-002, FR-021)
  The client reads, writes, disables, deletes, recovers and lists, with the limits of *Time* in the plan. Add `azure-keyvault-secrets` 4.12.0 with `uv add` after a new check against the advisory database. Without `CALLER_TOOL_KEYS_URI` there is no client, the logs stay as they are, and the reviewed fingerprint stays as it is. With it, the fingerprint changes. The setting without the one from #723 is refused at the start. Without the setting, a draft can't add or change a `signIn`, and an unchanged one can still be published. In the same commit, describe it in the table of settings of `docs/configuration-guide.md` and the library in `docs/library-decisions.md`, and add the setting to `code/tools/tests/test_application_settings_contract.py`. Don't change a file of an environment. Tests go to `code/management/tests/unit/test_live_settings.py`, `code/management/tests/unit/test_azure_clients.py`, `code/management/tests/unit/test_tool_keys.py` and `code/management/tests/contract/test_entrypoint.py`.
  Check: these four files and `uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_application_settings_contract.py` pass; before the change, the setting is unknown.
- [ ] T004 Add the second vault in the new `code/infra/terraform/app_environment/tool_keys.tf`, in `variables.tf`, `container_apps.tf` and `outputs.tf` of the same folder, and in `code/infra/terraform/modules/secret-store` (FR-020, FR-021, SC-006)
  Follow *Role*, *Network of the vault* and *Terraform switch* in `research.md`, and `recordings.tf` for the role and the log of reads. Only `int` can switch it on. Don't change a file of an environment. In the same commit, describe the vault, who can get at it and its log in `docs/azure.md` with its overview, `docs/stored-data.md`, `docs/environments.md` and `docs/runbooks/platform-security.md`. Tests go to `code/infra/terraform/app_environment/tests/composition.tftest.hcl` and `code/infra/terraform/modules/secret-store/tests/secret_store.tftest.hcl`: nothing is planned without the object; with it only additions; the one identity and the exact data actions; no public access and no exception; the log goes to the workspace; the setting only with `enabled`; another environment is refused; and the existing vault is unchanged.
  Check: `<terraform>` passes; before the change, the variable doesn't exist.

## Phase 2: User Stories 1 and 2 - Enter, replace and delete a key (P1)

**Goal**: An editor adds a server with a key, and can replace or delete the key. Both stories are one phase because one service with one lock makes all three changes.

**Independent test**: Add a test server that needs a key, replace the key and delete it. Search everywhere for the marked key.

- [ ] T005 [US1] Enter, replace, delete and list keys in the new `code/management/management_app/services/tool_keys.py`, and in `code/management/management_app/services/audit.py` and `code/management/management_app/api/mcp_servers.py` (FR-002, FR-003, FR-004, FR-005, FR-006, FR-008, FR-019, SC-004)
  Follow `contracts/tool-keys-api.md` and the plan's steps 1, 2 and 6 and its section *Time*. Use the rules of `data-model.md` for `Key.address`, `Key.header`, `Key.secret`, `Key.server`, `Key.by` and `Key.at`, and for `AuditRecord.action`, `AuditRecord.reasonCode`, `AuditRecord.serverId` and `AuditRecord.changedFields`. Tests go to `code/management/tests/unit/test_tool_keys.py` and the new `code/management/tests/contract/test_tool_keys_api.py`: every refused header name and form of a key; a key that is also in the name or the address; each code of the contract; no answer and no problem repeats what was entered; the audit fails before and after the change; the vault fails at each step of a replacement and a deletion; a change whose page stops waiting right after the new key was written still disables the older version and writes the second record; a change that runs out of its 30 seconds, and the next one that disables what was left; replace, delete and **Cancel** at the same time; enter again after a deletion; only one version stays enabled; no tags; the setting off; a user without the editor role, whose attempt is recorded; and a forged request.
  Check: `<management> tests/unit/test_tool_keys.py tests/contract/test_tool_keys_api.py` passes; before the change, the requests don't exist.
- [ ] T006 [US1] Use the key to list and try tools in `code/management/management_app/adapters/public_tools.py`, `code/management/management_app/adapters/mcp.py`, `code/management/management_app/services/capability_gateway.py` and `code/management/management_app/api/mcp_servers.py` (FR-007, FR-008, FR-009, FR-011, FR-013, SC-002, SC-004)
  Follow steps 3 to 5 of *How a key is protected*. Tests go to the new `code/management/tests/unit/test_tool_key_calls.py` and to `code/management/tests/contract/test_mcp_servers_api.py`: the right, a wrong and a missing key; a redirect, another path and a name that leads to an inner address get no key; an address in the secret that differs; a key repeated in a name, a description, the names and values of inputs, a nested value, an escaped value, a number, a value with control characters, a value that would be cut and an error; a server without a sign-in that repeats a key stored for it; a disabled second secret that counts as missing and not as a failing vault; a slow and a failing vault within the 10 seconds; and a server without a sign-in that works as before.
  Check: `<management> tests/unit/test_tool_key_calls.py tests/unit/test_mcp_servers.py tests/contract/test_mcp_servers_api.py` passes; before the change, a server that needs a key can't be listed.
- [ ] T007 [US1] Add **Sign-in** and the field for a key to the dialog in `code/management/management_app/state/mcp_servers.py`, `code/management/management_app/pages/studio_inspector/mcp_servers.py` and `code/management/management_app/state/editor_draft.py` (FR-001, FR-002, FR-003, FR-005, FR-023, SC-001)
  Follow *The page* in the plan, and *Time* for how long the page waits. The key is never assigned to the state, and no event handler passes the form on. Until T013, the dialog offers only *None* and *Key in a header*. Tests go to `code/management/tests/browser/test_mcp_servers.py` and `code/management/tests/integration/test_tool_key_secrecy.py`: add a server with a key by keyboard only, each problem next to its field, an existing key that is used or replaced, a change that takes longer than the 20 seconds of the other requests, **Cancel** deletes the key but not one that the draft or the live version uses, no choice if the setting is off, focus, announcements and 320 px, and a marked key that isn't in the state, the draft, the version, the log or the audit, also if the connection of the page breaks while it is sent. In the same commit, describe it in `docs/configuration-guide.md`.
  Check: `<ci> frontend` once, then both files pass; before the change, **Sign-in** is missing.
- [ ] T008 [US2] Add **Replace key**, **Delete key** and "Keys without a server" in `code/management/management_app/state/mcp_servers.py` and `code/management/management_app/pages/studio_inspector/mcp_servers.py` (FR-003, FR-004, FR-005, FR-010, FR-019, FR-023)
  Tests go to `code/management/tests/browser/test_mcp_servers.py`: who entered the key and when, the warning about live calls, the agents named before a deletion, a key whose server is in neither the editor's draft nor the live version, with the sentence about drafts of others, a deletion that fails halfway and then shows the real state, and the focus afterwards. In the same commit, describe it in `docs/configuration-guide.md`, and in `docs/runbooks/capabilities.md` what to do if a key leaks, if the vault is down or if the setting stays off, with the query for reads by any other identity than the console's.
  Check: `<management> tests/browser/test_mcp_servers.py` passes; before the change, the buttons are missing.

## Phase 3: User Stories 3 and 4 - A call with a key, and a key that is refused (P1)

**Goal**: An agent gets an answer from a server behind a key, and a refused key is visible to editors. Both stories are one phase because a refusal is one result of the same call.

**Independent test**: An agent uses the tool by text and by voice. Then the server refuses the key, the page says **Key refused**, and the agent says that it can't look it up.

- [ ] T009 [US3] Add the key to the calls of agents in `code/management/management_app/services/capability_policy.py` and `code/management/management_app/services/capability_gateway.py` (FR-004, FR-007, FR-008, FR-011, FR-012, FR-014, FR-021, SC-002, SC-003, SC-005)
  Tests go to `code/management/tests/unit/test_tool_key_calls.py`, `code/management/tests/contract/test_capability_gateway.py`, `code/management/tests/integration/test_tool_key_secrecy.py` and `code/backend/tests/unit/test_console_tools.py`: the runtime sends and gets no key; a replaced key counts for the next call and a deleted one is refused at once; a changed kind, another address, a block and the setting off are refused before the vault is asked; a repeated key reaches neither the agent nor the trace; and after a refused or missing key the agent gets the same "not available" as today, by text and by voice. In the same commit, update both diagrams in `docs/runbooks/capabilities.md` and the text in `docs/security.md`.
  Check: `<management> tests/unit/test_tool_key_calls.py tests/contract/test_capability_gateway.py tests/integration/test_tool_key_secrecy.py` and `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_console_tools.py` pass; before the change, the calls with a key are refused.
- [ ] T010 [US4] Show **Key refused** and **Key missing** in `code/management/management_app/services/agent_tools.py`, `code/management/management_app/state/mcp_servers.py` and `code/management/management_app/pages/studio_inspector/mcp_servers.py` (FR-013, FR-021, FR-023, SC-005)
  Tests go to `code/management/tests/unit/test_agent_tools.py` and `code/management/tests/browser/test_mcp_servers.py`: each state in the list and in the **Tools** tab with what to do, the order of states in `data-model.md`, and **OK** after the key was replaced. In the same commit, describe the states in `docs/configuration-guide.md`.
  Check: both files pass; before the change, a refused key looks like a server that can't be reached.

## Phase 4: User Story 5 - The same version in another environment (P2)

**Goal**: The page names a missing key before publishing, and an exported file has only its name.

**Independent test**: Bring one version to a second test environment without a key, review it, then enter the key there.

- [ ] T011 [US5] Name missing keys before publishing and export the name of a key in `code/management/management_app/state/release_card.py`, `code/management/management_app/components/release_card.py`, `code/management/management_app/pages/community_agent.py` and `code/management/management_app/services/version_file.py` (FR-015, FR-016, FR-017, SC-002)
  Needs #771 for the file. If it isn't merged when this task starts, stop and ask. Tests go to `code/management/tests/unit/test_release_card_state.py`, `code/management/tests/unit/test_version_file.py`, `code/management/tests/integration/test_tool_key_secrecy.py` and `code/management/tests/browser/test_mcp_servers.py`: each server without a key is named, publishing needs the confirmation, the same if the vault can't be asked, two vaults give two keys for one version, and the file has kind and name but no key, no detail and no person. In the same commit, describe it in `docs/configuration-guide.md`.
  Check: these four files pass; before the change, the page doesn't name the missing key.

## Phase 5: User Story 6 - Sign in with a client ID and a secret (P2)

**Goal**: A server that wants OAuth client credentials works. Nothing in the other phases depends on this one.

**Independent test**: A test service gives short-lived access, and a test server accepts only that.

- [ ] T012 [US6] Sign in with client credentials in `code/management/management_app/adapters/public_tools.py`, `code/management/management_app/adapters/mcp.py`, `code/management/management_app/services/tool_keys.py` and `code/management/management_app/api/mcp_servers.py` (FR-007, FR-008, FR-009, FR-010, FR-011, FR-013, FR-019, SC-002, SC-004)
  Follow *Client credentials* in the plan and the rules of `data-model.md` for `Key.tokenAddress`, `Key.clientId`, `Key.scope`, `Access.text`, `Access.end` and `Access.version`. Tests go to `code/management/tests/unit/test_tool_key_calls.py`, `code/management/tests/unit/test_tool_keys.py` and `code/management/tests/contract/test_tool_keys_api.py`: sign in, renew and refuse; a colon and a percent sign in the client ID; an `&` in the scope; an end of zero or below; a redirect, an inner address at entering and at each use, and a slow or too large answer; each broken rule for the access; a repeated secret, access and Basic text; a changed detail needs the secret again and is in the first audit record; and two calls that sign in at the same time.
  Check: these three files pass; before the change, the kind `client` is refused.
- [ ] T013 [US6] Add *Client ID and secret* to the dialog in `code/management/management_app/state/mcp_servers.py` and `code/management/management_app/pages/studio_inspector/mcp_servers.py` (FR-001, FR-010, FR-013, FR-023)
  Tests go to `code/management/tests/browser/test_mcp_servers.py` and `code/management/tests/integration/test_tool_key_secrecy.py`: add, replace and delete by keyboard and at 320 px, each problem next to its field, **Key refused** for a refused secret, and a marked secret and access that are in none of the places of T007. In the same commit, describe it in `docs/configuration-guide.md` and add the sign-in service to the diagrams in `docs/runbooks/capabilities.md`.
  Check: both files pass; before the change, the option is missing.

## Phase 6: Polish

- [ ] T014 Get the independent review of the built code and compare the size with the plan (FR-022)
  An agent that wrote neither the design nor the code answers the four questions of FR-022 for the built code and checks what the first review couldn't (`research.md`, *What the review didn't check*). Fix what it finds, with a test for each fix. Write the result to a new section *Independent review of the built code* of `specs/739-mcp-server-keys/research.md`. Count the new lines of product code for each file, compare them with the plan, and put both into the pull request. Add to `docs/runbooks/capabilities.md` what an administrator checks before the activation in `int`: inherited rights, the rights of a preview place, and replacing, deleting and entering again in the real vault.
  Check: the section has a verdict and no open finding of critical or high severity, and `Project checks` passes.

## Dependencies and execution order

T001 to T004 come first, in this order. T005 needs T001 and T003. T006 needs T002 and T005. T007 needs T006. T008 needs
T007. T009 needs T006. T010 needs T008 and T009. T011 needs T008. T012 needs T009. T013 needs T010 and T012. T014 comes last.
Without client credentials, T012 and T013 fall away and the rest stays as it is.
