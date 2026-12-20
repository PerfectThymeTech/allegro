# Validation guide for #129

For the proposed implementation, not evidence of execution. Use the
[prepared environments and Chromium](../../docs/development-setup.md#frontend-and-browser-preparation)
and [owned test hosts](../../docs/testing.md#management-browser-suites).
Run from the repository root with synthetic records only, no live credentials.

```sh
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_draft_changes.py tests/contract/test_drafts.py tests/integration/test_drafts.py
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
4. **Inactivity (SC-005).** Compare all deployed settings, startup composition,
   routes, access, dependencies and infrastructure against the PR base. Run
   existing shell and publish journeys with defaults, missing/invalid inputs,
   upgrade and rollback. Assert zero draft activity, new grants, data exposure,
   provisioning or cost. Fail on skipped required cases. Tear down the fixture.

Record revision, scope, commands and outcomes without content. The feature
owner separately measures read and count p95 under representative volume
against 300 ms before activation (SC-004); this guide authorizes no live run.
