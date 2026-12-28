# Quickstart: verify the seven corrections

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The tests that fail without the correction:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_releases.py code/management/tests/browser/test_notifications.py code/management/tests/browser/test_test_lab.py -k "selecting_a_revision or opening_the_bell or end_keeps_only or ended_field"
   ```

2. The tests of the changed pages, and the repository check:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests -k "release or notification or test_lab or test_console or conversations or frame_components or theme or agents"
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

3. In a browser with the synthetic host, in both themes:
   - **Releases** with at least ten revisions: the titles of R9 and R10 start at the
     same pixel.
   - **Agent Studio**: **Community** of a specialist doesn't offer "Lifecycle"; an agent
     of Lifecycle still shows it, and its field is off.
   - **Sign-in**: the middle of the logo is at most 2 px from the middle of its card.
   - **Conversations**, **Test Lab** and the confirmation of a replay: no text about
     test conversations names a period.
