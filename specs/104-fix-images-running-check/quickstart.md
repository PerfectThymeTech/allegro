# Validate #104 after implementation approval

From the repository root, use Python 3.14, uv and the prepared tools
environment from [development setup](../../docs/development-setup.md).
For local mirrors configure the ignored feeds file as documented, then
prepare once if needed:

```sh
uv run --no-project --python 3.14.10 python code/tools/scripts/ci.py prepare
```

## Offline regression and integration checks

```sh
uv run --project code/tools --no-sync pytest -q code/tools/tests/test_check_environment.py -k images_running
uv run --project code/tools --no-sync pytest -q code/tools/tests/test_check_environment.py code/tools/tests/test_terraform_delivery.py
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

1. Run the first command with the new regression fixtures **before** changing
   the checker. The wrong repository and stale serving cases must fail because
   the old check returns `pass`, not because a fixture is incomplete. Record
   the failing cases on the PR, including inactive/unhealthy and digest cases.
2. After the fix, all cases must pass. Check the [decision table](data-model.md)
   with fake ARM responses and simulated time: success after traffic moves,
   failure at expiry, and no additional sleep with an exhausted window.
   Confirm that a later page or second app cannot hide a failing recipient.
3. The second command exercises the complete fake report and deployment
   workflow contract. Check the [detail examples](contracts/images-running.md)
   against both apps, a failed pull and a synthetic secret sentinel. Run the
   third command for the normal CI checks, including all tools tests.

## T015: one-time compatibility check before merge

**Required before merge, not before T010.** After separate implementation
approval, T010 uses the documented `properties.trafficWeight` shape. Neither
approval nor passing fake tests proves compatibility with `Single` mode.

1. An authorized maintainer uses read-only access to an existing, stable
   `Single` app with a known serving revision and historical revisions.
   Inspect all pages of `GET {appId}/revisions?api-version=2024-03-01`
   ([List Revisions](research.md#which-revisions-receive-traffic)). Do not
   deploy, change traffic or infer the serving revision from its age.
2. Compare the independently known roles with the [selection rule](data-model.md).
   The serving revision must have a positive integer weight and each historical
   revision an explicit zero. Record on the PR **only** field presence and
   values grouped by serving versus historical. Do not save or paste raw
   Azure responses, identifiers, settings or credentials.
3. Leave T015 unchecked and block merge if evidence is missing, inconclusive
   or inconsistent. If the shape differs, revise the design, fixtures and
   implementation and retest before merge. Never treat missing weights as
   zero or weaken checks for split traffic.

This is a one-time compatibility check, not a routine post-deployment step.

## Operator acceptance

Check both references in the pass detail against the reviewed file using
the revised [runbook](../../docs/runbooks/image-publishing.md#verify-the-deployment).
On the next authorized deployment, the existing job summary must show both
steps passing for a correct environment, with no manual revision inspection.
Copy every served reference from the summary. Keep the pre-deployment pulls;
if verification fails, investigate the reported app and reason or use the
runbook rollback. Do not deploy or induce a broken rollout to run these tests.
