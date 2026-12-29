# Quickstart: verify the WCAG 2.2 AA check

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The new and extended checks:

   ```bash
   uv run --project code/management --locked python -m pytest -q -m browser code/management/tests/browser/test_wcag.py code/management/tests/browser/test_theme.py code/management/tests/browser/test_studio.py -k "wcag or first_paint or primary_actions or without_dragging or keeps_its_place or keeps_focus"
   ```

2. Each check fails with its flaw put in on purpose. Undo each one afterwards:

   | Flaw | Fails |
   | --- | --- |
   | The warning no longer moves covered controls | Check of all pages, focus |
   | A shared small button is 20 px and has no distance | Check of all pages, size |
   | The page has the right theme class but the other background first | First background, all 12 cases |
   | **Stay signed in** has a plain background | Main button, both themes |
   | The new place isn't read again after a move | The tests of moving and dragging a card |

3. The other tests of the changed parts, and the repository check:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/unit code/management/tests/browser/test_preferences.py code/management/tests/browser/test_frame.py code/management/tests/browser/test_studio.py code/management/tests/browser/test_studio_inspector.py code/management/tests/browser/test_configuration_editor.py
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

4. In a browser with the synthetic host, in both themes, at 1440 and 320 px:
   - **Agent Studio**: move an agent to the edge of its community, select another item, and
     load the page again. The card stays where it was moved.
   - **Agent Studio** at 200 percent: choose each item in the outline. It comes into view.
   - **Agent Studio** with the session warning: a focused control isn't covered.

After the merge, a person does the test with a real screen reader (#297).
