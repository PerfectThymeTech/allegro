# Validation — #154

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium, see
[testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/contract/test_draft_review.py tests/integration/test_draft_review.py tests/unit/test_draft_review_state.py
uv run --no-sync python -m pytest -q tests/contract/test_drafts.py tests/integration/test_drafts.py tests/integration/test_draft_recovery.py tests/integration/test_audit_privacy.py
uv run --no-sync python -m pytest -q tests/browser/test_draft_review.py tests/browser/test_releases.py
```

- [Reading](contracts/draft-review.md): an editor reads their own and a
  colleague's draft; a tester, an anonymous caller and an editor of another
  environment or tenant get no draft data. Reading changes nothing in the store.
- Changing: a colleague's version, discard or load never touches the draft.
- Loading: without a draft, with one, cancelled, stale, equal to live and
  invalid. Live stays the same each time.
- [Changes](data-model.md): after live moves on, only the draft's own items
  appear, each against live now.
- Privacy: no draft content, revision content or author name in logs or audit.
- Reach: every deployed composition answers 404 for the new routes and renders
  today's Releases page.
- Page: one keyboard journey through review, discard, load with replacement and
  a colleague's draft, in both themes, with the cards stacked below 1180 px.

Look at the page in both themes. CI runs the full suites.
