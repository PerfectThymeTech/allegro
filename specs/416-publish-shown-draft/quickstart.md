# Quickstart: verify the shown draft and the names

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The new tests. They fail without the fix and pass with it:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/contract/test_drafts.py code/management/tests/unit/test_release_card_state.py -k "shown_draft or refused_update_names"
   ```

2. The draft, card, approval and Overview tests, and the repository check:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests -k "draft or release or overview or audit_privacy or test_copies or composition"
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

3. By hand, in the synthetic host: open a draft on **Releases** in two tabs and type a
   note in the first. In the second, change the draft, then select **Publish** in the
   first: expect that nothing was published, a new check and your note. Now discard the
   draft in the second tab and create a new one. Select **Publish** in the first and
   expect "This draft was discarded.", no **Publish**, and the new draft in the list.
   The moment between loading and checking is too short to hit by hand; the tests of
   step 1 cover it. Then open the **Overview** and expect the new draft with the result
   of its check.
