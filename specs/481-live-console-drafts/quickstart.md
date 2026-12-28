# Quickstart: Drafts in the live console

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). The container is a
stand-in, so no Azure access is needed.

## Tests

```bash
cd code/management
uv run --locked pytest -q tests/integration/test_drafts.py tests/integration/test_draft_review.py tests/integration/test_draft_recovery.py
uv run --locked pytest -q tests/integration/test_draft_partition.py tests/integration/test_configuration_persistence.py
uv run --locked pytest -q tests/integration/test_live_drafts.py tests/integration/test_live_composition.py tests/integration/test_audit_privacy.py
uv run --locked pytest -q tests/contract/test_drafts.py tests/contract/test_draft_review.py tests/unit/test_live_settings.py
uv run --locked pytest -q tests/browser/test_live_drafts.py tests/browser/test_drafts.py
cd ../..
terraform -chdir=code/infra/terraform/app_environment test
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The existing draft tests pass with the memory partition and with `DraftPartition`, except those of parts that only the test host has | FR-004, FR-008, FR-009, SC-005, SC-006 |
| The real live composition is started again on the same container: a fresh partition, key and repository find the draft; a page from before stays valid; a waiting receipt is delivered | FR-005, FR-011, SC-002 |
| A stop before the batch, after it and with a lost answer leaves a whole state for save, discard and publish | FR-005, FR-007, SC-002 |
| A draft is there one second before 30 days from its last change and gone after them, also if the store still returns it; a change on day 29 renews it, opening doesn't | FR-006, SC-004 |
| Two consoles on one container: one of two writes succeeds, for a save, a publish and a publish against a direct request | FR-007, FR-008, SC-003 |
| Missing marker, marker behind, a direct request and the default prompts: the next draft works, an open one gets the message | FR-015 |
| All kinds of draft items beside revisions: history, restore, runtime, start and direct request never see them | FR-010 |
| Without the setting: no draft item, no draft route, today's guard and fingerprint. Another value stops the start | FR-001, FR-002, SC-007 |
| Quality marks the failures of a draft that are new compared with the live version | FR-004 |
| A record that waits when the setting is removed is delivered when drafts are on again | FR-011 |
| A tester keeps Overview and Quality while drafts are on, and gets no draft. Test Lab needs the editor role as well, with and without drafts | FR-009 |
| An editor whose role is gone at the next sign-in gets no draft | FR-016 |
| A slow and a failed overlap query leave out only the hint | FR-017 |
| Publishing a draft sends the notification, and neither the version, the receipt nor the audit record holds the author's name | FR-012 |
| Known text is in no log, metric or audit record | FR-011 |
| No Terraform example sets the setting, and `drafts_enabled` changes only that one | FR-001, FR-013 |

## The keyboard journey

`tests/browser/test_live_drafts.py` does this with the keyboard alone, in both themes, with axe on each page
(FR-003, FR-004, SC-001). It uses the existing browser host, with the live builder, the live guard and
`DraftPartition` instead of those of the test host. The host has its own sign-in and keeps its store in the
process, so the integration tests prove the real composition and the restart.

1. An editor changes a prompt and saves it as a draft. The live version stays.
2. They leave, sign in again and find the draft.
3. They test it in Test Lab, run Quality on it and publish it with a note. The new version is live, the
   draft is gone, and the history shows the version.

## Undo

Remove `CALLER_DRAFT_STORAGE` and restore the fingerprint from before: saving publishes at once again, and
stored drafts expire. Revert the commits to remove the rest.
