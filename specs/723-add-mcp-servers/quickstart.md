# Quickstart: how to check this feature

## Tests, written first

| What | Where |
| --- | --- |
| Each row of the address table; other spellings of a host; redirects, also for background requests; a name that changes to an inner address at each request of one call; another path; a compressed or too large answer; too many requests; normal answers 405 and `identity` | `code/management/tests/unit/test_mcp_servers.py` with a local resolver and network |
| List, each problem, the marks, changed, gone, cut, error of a tool, blocks, setting off, four at a time | the same file |
| Version 2.7.0, old versions with the same hash, what the runtime gets, who and when | `code/management/tests/unit/test_mcp_server_configuration.py` |
| Roles, forged requests, codes, no contents in logs | `code/management/tests/contract/test_mcp_servers_api.py` |
| The dialog by keyboard, at 320 px and with announcements | `code/management/tests/browser/test_mcp_servers.py` |
| The agent gets name, description and inputs; marked result; refused call | `code/backend/tests/unit/test_console_tools.py` |

No test contacts a real server.

## By hand in `int`, after the setting is on

1. Open **Manage tools and connections** and choose **Add MCP server**. Enter `Microsoft Learn` and
   `https://learn.microsoft.com/api/mcp`. Three tools appear, all marked as only reading.
2. Open `microsoft_docs_search`, enter a question and choose **Try it**. The result and its duration
   appear.
3. Select the tool, confirm and save. The list of changes names the server and the tool.
4. Give the tool to an agent in the Tools tab and publish.
5. In Test Lab, ask by text and then by voice: "How do I create a storage account in Azure?" The answer
   comes from the documentation, and the trace shows the call.
6. Try `https://127.0.0.1/` and `https://learn.microsoft.com/api/mcp?key=x`. Both are refused with one
   sentence.
7. Turn the setting off in a test environment. The button is gone, the server shows **Off**, and the
   agent says that it can't look this up.
