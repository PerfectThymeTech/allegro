# Validation — #355

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium, see
[testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/run_pester.py
uv run --project code/tools --no-sync python code/tools/scripts/verify_terraform.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit tests/contract tests/integration
uv run --no-sync python -m pytest -q tests/browser/test_release_approval_page.py tests/browser/test_release_card.py tests/browser/test_releases.py tests/browser/test_drafts.py tests/browser/test_draft_review.py tests/browser/test_notifications.py
```

- [Decisions](contracts/release-approval.md): approve, and reject with and without a
  reason; own draft, missing and lost role, two approvers at once and an unclear
  answer. Each refusal leaves the draft as it was.
- [Changes](data-model.md#states): a save, a discard of one item, a load and
  **Update draft** end an open request and an approval. A save without a change
  doesn't.
- Publishing: one test sends every publish that exists today with approval required
  and finds live unchanged. The first configuration still works. With the setting
  off, the existing publish tests pass unchanged.
- Start: approval required without a role or without drafts refuses the start.
  Absent settings keep the reviewed fingerprint.
- Notifications: every approver except the owner sees a request, only the owner sees
  the result, and a lost approval sends nothing.
- Privacy: the reason is in no log, audit record, notification or refusal.
- Identity script: preview changes nothing, a run creates the role once and assigns
  it to nobody, and an environment without the role works as before.
- Page: one keyboard journey in both themes: request, reject, request again, approve,
  publish. Compare it with the issue's image.
