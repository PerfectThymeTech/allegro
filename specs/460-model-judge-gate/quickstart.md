# Quickstart: verify that a judge that uses a model can block

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The changed tests and the repository check:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/integration/test_evaluation.py code/management/tests/unit/test_judges_state.py code/management/tests/browser/test_judges.py
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

2. By hand, as an editor on **Judges**: open "Task success" and switch on **Can
   block a release**. Expect the question. Cancel it and expect the switch off;
   repeat, confirm and save. Expect **Gate** and "Not checked against people" at
   the top and in the list, also after a reload. Switch it off and expect no
   question.
3. As a tester, open the same judge. Expect the note and no switch.
