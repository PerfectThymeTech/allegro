# Quickstart: verify the seven corrections

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The tests that fail without the correction:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_callers.py code/management/tests/unit/test_run_summary.py code/management/tests/unit/test_quality_state.py
   ```

2. All management tests, and the repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py test --only management
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

3. In a browser with the synthetic host, in both themes:
   - **Simulated callers**: with another caller selected, add a text caller, save it and
     choose **Try one call**. It starts without a reload, and **Run** counts one more caller.
   - **Simulated callers**: an answer with bold text, a list, a table and an HTML image is
     formatted. The HTML stays text, and the browser's network list shows no request for
     it. The same goes for the dialog of a conversation from a run.
   - **Quality** after a run with advisory judges only, one of which failed: pass rate "–",
     "3 without a verdict", and the failed conversation, marked "advisory", opens.
   - **Releases** with an own draft: the step "Quality" points to **Ready to publish?**.
   - **Conversations**: one with a draft names the agents of the live version, and an agent
     that is only in the draft is "Agent of a draft". The export still says "Unknown agent".
