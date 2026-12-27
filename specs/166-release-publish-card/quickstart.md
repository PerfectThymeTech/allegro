# Validation — #166

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium, see
[testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_issue_wording.py tests/unit/test_release_card_state.py tests/unit/test_draft_review_state.py tests/unit/test_draft_state.py tests/unit/test_revision_changes.py tests/unit/test_configuration_validation.py tests/unit/test_frame_components.py
uv run --no-sync python -m pytest -q tests/contract/test_drafts.py tests/contract/test_releases_api.py tests/integration/test_drafts.py tests/integration/test_draft_recovery.py tests/integration/test_configuration_publication.py tests/integration/test_audit_privacy.py tests/integration/test_live_composition.py tests/integration/test_management_composition.py
uv run --no-sync python -m pytest -q tests/browser/test_release_card.py tests/browser/test_drafts.py tests/browser/test_draft_review.py tests/browser/test_releases.py
```

- Wording: every rule gives a sentence that names the item, without path, rule
  name, ID or refused text. An unknown rule gets the general sentence.
- [Note](contracts/release-publish.md): published, absent, only spaces, 1,000 and
  1,001 characters, with a secret. A refusal publishes nothing and repeats nothing.
- [History](data-model.md#revision-answers): the first line is the title, the
  detail has the whole note, and older revisions read as before.
- Publishing: an outdated draft, changed live, a role lost between check and
  publish and a missing confirmation publish nothing.
- Unknown result: exactly one publish is sent. The page shows the published
  revision, or checks the open draft again.
- Privacy: the note is in no log, audit record, receipt or runtime configuration.
- Going back: an unknown field in an earlier revision's record leaves the
  revision list working; only that revision's changes are unavailable.
- After a discard: a revision list that can't be read offers **Retry** and
  selects live only after it was read (#395).
- Reach: every deployed composition serves none of the draft routes and shows
  today's Releases page.
- Page: one keyboard journey through check, note and publish in both themes, with
  the card below the review on a narrow window. Compare with the issue's images.
