# Validation guide for #129

For the proposed implementation, not evidence of execution. Use the
[prepared environments and Chromium](../../docs/development-setup.md#frontend-and-browser-preparation)
and [owned test hosts](../../docs/testing.md#management-browser-suites).
Run from the repository root with synthetic records only, no live credentials.

```sh
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_draft_changes.py tests/contract/test_drafts.py tests/integration/test_drafts.py
uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_apply_default_prompts.py tests/integration/test_configuration_persistence.py
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
```

1. **Restore and isolate (SC-001).** In the owned fixture save an agent and
   a timeout at R13. Resume in another browser. Expect R14 and two changes.
   Repeat, revert and confirm one/all discard. Verify live remains R13.
   Try another environment, actor, tester, forged CSRF and runtime requests.
   Revoke the role with a tab open, restore it before expiry, then advance the
   fixture clock to the deadline. Check accepted actions including reverts
   remain attributable and sentinel content never reaches logs or audit.
2. **Race and recover (SC-002).** Race two initial saves and stale tabs after
   deletion. Publish a peer's conflicting R14. Require update, check independent
   merge, cancel, then choose mine/live on different items. Race review against
   another save and live publication. Inject validation, batch, lost response
   and audit failures. Verify [atomic results](data-model.md), no duplicated
   revision or audit, no lost newer draft and no unresolved publication.
3. **Keyboard (SC-003).** In light and dark themes, wide and narrow, follow
   the [dialog contract](contracts/drafts.md#shell-and-editors) using each
   trigger. Check accessible names, status announcements, focus and cancellation;
   complete required update, confirm and publish. Empty controls disappear.
## Maintenance races

Use two repository handles over the same local or doubled partition. Change a
synthetic protected prompt so maintenance actually publishes. Pause both
commands after they read the same marker. Repeat for first save and update,
switching commit order each time. Assert the winner alone commits:

| First commit | Expected loser and recovery |
| --- | --- |
| Maintenance | Editor gets 409. No new draft or partial update. Reload the new base or repeat review with fresh choices. |
| First save or update | Maintenance reports `configuration_conflict`; pointer and revision number stay unchanged. Reread and recompute; subsequent maintenance leaves the saved draft intact but outdated. |

Check marker, active, authority, owner version and audit together. A no-op
maintenance run does not publish. Test initialization failure and duplicate
seed attempts separately from post-initialization marker loss.

## Attribution recovery

Use the in-process synthetic fixtures with the injected manual clock and a controllable
audit sink and partition ([FR-009](spec.md#functional-requirements)). The
browser host never starts recovery, so these checks run only in-process. Run
the regression cases from the [test plan](plan.md#test-plan):

```sh
uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_draft_recovery.py
```

Then check the following:

- **Delivery without readers.** A revoked owner's receipt is delivered
  without any read. The old session still gets 401 or 403.
- **Metadata only.** A host-recovered publish reads only the revision's
  `id`, `createdAt` and `createdBy`, and never a configuration graph.
- **Pass bounds.** A pass of 24 stalled receipts ends within 60 s, and
  attempts continue past a failure.
- **Capacity.** The 25th new mutation gets 503 and exactly one `overload`,
  in both test stores, with no reconciliation or 409. A retry of a committed action is never refused for
  capacity: reconciliation returns its result, and a stale client retry keeps
  its 409. Editors see "temporarily unavailable" with reload guidance.
- **Expiry.** No attempt starts unless `floor(deadline) − now ≥ 2 s`.
- **Per-receipt timing.** With the sink down for the whole window, each
  receipt records at least nine attempts and no gap above 360 s.
- **Teardown:**
  - A clean store passes.
  - A store with pending receipts fails the test unless the test carries the
    `teardown_pending` marker; a marked test that ends clean also fails.
    Tests take the sink down at teardown with `sink.offline`, not
    `monkeypatch`.
  - An unreadable index, or a teardown stopped by the 10 s real-time
    watchdog, always fails the test.
  - `draft_api` runs only teardown, never periodic passes.
  - Synthetic data is disposed of in every case, within 64 s of clock time.
- **Live composition** builds no task and no cap.

Record the counts and alert codes only. Never record content or identity.

## Disabled parity matrix

Before merge (SC-005), use doubles with the **shipped** entry points, not the
enabled fixture. For every environment and the default, test absent, malformed
and attempted opt-in settings, legacy and v2 shell selection, and a seeded
synthetic pre-upgrade revision. Compare base → candidate → previous version
on the same store without cleanup between steps.

- Match startup acceptance/refusal, reviewed fingerprint, exported shell and
  server routes, access denials, session notices and both editor workflows.
  No draft API, control, event access, registration, polling or client.
- Compare ordered calls and counts for initialization, reads, editor publish,
  maintenance publish, no-op and conflict, including audit and exact batch
  operations. Preserve existing results, validation and persisted shapes.
  Zero extra operations, including marker probes. The previous version must
  read and publish the candidate's revision without migration or repair.
- Diff all environment inputs, grants, resources, TTLs and dependencies against
  the PR base. Require no new data exposure, provisioning, writes or cost.
  Block on missing coverage or unexplained differences. Destroy synthetic
  stores and verify no residue. Never infer live safety from a flag alone.

Record revision, scope, commands and outcomes without content. The feature
owner separately measures read and count p95 under representative volume
against 300 ms before activation (SC-004); this guide authorizes no live run.
