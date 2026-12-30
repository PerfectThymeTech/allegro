# Quickstart: check that tools can be allowed again

Everything runs locally with the local repository and a stand-in for Cosmos DB. No Azure access is needed.
Run `uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once, and the same command
with `frontend` once for the browser tests.

```bash
uv run --directory code/management --no-sync python -m pytest -q \
  tests/integration/test_mcp_policy.py tests/integration/test_configuration_publication.py \
  tests/integration/test_configuration_persistence.py tests/unit/test_permission_ordering.py \
  tests/unit/test_configuration_bootstrap_audit.py tests/unit/test_agent_tools.py \
  tests/contract/test_capability_gateway.py tests/integration/test_management_composition.py \
  tests/integration/test_live_composition.py
uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_studio_inspector.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| With empty lists, each row of the table under *The check that remains* in the [plan](plan.md) is refused, for a new conversation and for one that started before | FR-003, SC-002 |
| A publication between check and admission: the call is checked again and refused | FR-003, T2 |
| Each case is published, then published again as before: the call works | FR-001, FR-002, SC-001 |
| Changed constraints: a new conversation follows the new ones, an earlier one makes only calls that fit both | FR-004 |
| A block on a tool, a connection or an action stays the same after publishing, also if it is set during a publication | FR-001, FR-005, SC-003 |
| A lift removes only the named entries, and the call works if the published revision allows it | FR-002, FR-006 |
| Blocks stored before the change can be read and lifted | FR-008 |
| Old version, missing version, unknown entry, empty request, tester, runtime and application token: refused, and nothing changes | FR-006, FR-007 |
| Each lift has one record `security.lift` that names exactly the lifted entries, also when its delivery is late | FR-007, SC-003 |
| A permission record from before the change, and a block that an older image stores next to a new one: both blocks stay, refuse and can be lifted | FR-008, SC-005 |
| A record with an action that the reader doesn't know: refused, not changed, and still there for later | FR-008, SC-005 |
| Known words from constraints are in no log and no record | FR-010 |
| A tool outside the reviewed catalog, or a missing permission record: refused after a lift too | FR-009 |
| The application as it is deployed: a tool can't be published, and its calls are refused, also after a lift | FR-009, constitution X |
| The Studio has neither warning, and still shows **Blocked** for a security block | SC-004 |

## In `int`, after the deployment

Sign in as a manager and open the console. In the browser's developer tools read the blocks with
`GET /v1/security/revocations`. Set a block for a made-up tool ID with the `PUT`, read it, lift it, and read
again: the lists are as before and `policyVersion` is two higher. The runbook has the commands.

## Undo

See *Recovery* in the [plan](plan.md).
