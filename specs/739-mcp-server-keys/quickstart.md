# Quickstart: check MCP servers with a key

Prepare once: `uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`. The new tests use a
server, a sign-in service and a vault in the test process, and marked keys.

Paths without a folder in front start at `code/management/`.

| What is proven | Test (new or extended) |
| --- | --- |
| `signIn`, its name, 2.8.0, old versions unchanged | `tests/unit/test_tool_keys.py`, and a test for 2.8.0 in `code/backend/tests/unit` |
| form of a key and a header; audit first; exists, replace, delete, enter again | `tests/unit/test_tool_keys.py` |
| key only to its address; redirect; name that leads to an inner address; other address in the version | `tests/unit/test_tool_key_calls.py` |
| sign in, renew, refused, slow or hostile sign-in service | `tests/unit/test_tool_key_calls.py` |
| repeated key in a name, a description, inputs, nested and escaped values, an error, and after a change of the kind | `tests/unit/test_tool_key_calls.py` |
| marked key in the status line of a server and in a failed event of the page: not in the log | `tests/integration/test_tool_key_secrecy.py` |
| replace, delete and cancel at the same time; only one version stays enabled | `tests/unit/test_tool_keys.py` |
| roles, codes, nothing repeated in a problem, setting off | `tests/contract/test_tool_keys_api.py` |
| marked key not in state, draft, version, file, log, trace, audit or answer | `tests/integration/test_tool_key_secrecy.py` |
| the dialog by keyboard and at 320 px, delete with agents, missing key before publishing | `tests/browser/test_mcp_servers.py` |
| no change without the setting; only additions with it; who may read | `code/infra/terraform/app_environment/tests/composition.tftest.hcl` |

Run one file: `uv run --directory code/management --no-sync python -m pytest -q <file>`. Terraform:
`terraform -chdir=code/infra/terraform/app_environment test`.

## By hand in `int`, after the activation

1. Add a test server with a wrong key: the page says that the server refuses the key.
2. Replace it with the right key, allow a tool, give it to an agent, publish. Ask the agent by text and by voice.
3. Replace the key in the server and then in the console. The next call works, without publishing.
4. Delete the key: the page names the agent, and the agent then says that it can't look it up right now.
5. Search the logs, the audit and the exported file for the key. There must be no match.
