# Quickstart: verify that a failed tool doesn't end the conversation

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic data.

1. The regression. Before the fix, all cases fail, because the turn ends with an error:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_tool_failure.py
   ```

2. The texts, the limits, closing an attempt, and tools that change something:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_console_tools.py tests/unit/test_conversation.py tests/integration/test_tool_status.py
   ```

3. The repository check and the docs check, from the repository root. The first command prepares the
   browser that the docs check needs:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

4. In Test Lab of `int`, before a release beyond it: give an agent in a draft a tool of an MCP server that
   gives no answer. Ask a question that needs it, by text and by voice. The agent says that it can't look
   this up, and the conversation goes on. The trace shows the failed call. Then ask something that needs
   no tool: the agent answers as usual. Record the result in the issue.
