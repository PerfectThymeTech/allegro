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

**Serving evidence accepted.** The [two read-only observations](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7750973110)
covered all pages of `GET {appId}/revisions?api-version=2024-03-01` on two
stable `Single` apps. Both independently identified serving revisions had
`properties.trafficWeight` present as integer `100`. Neither list returned
historical rows. Their weights are **unverified**, not measured zeros.

**Before merge**, retain all offline checks above. Verify the
[selection rule](data-model.md) with simulated history: explicit integer `0`
is non-serving; missing, malformed or inconclusive weights fail the check.
Verify every positive-weight recipient across all pages and traffic splits
for the full image reference, activity and health. The list may contain no
historical rows, but every returned row must include a weight.

The [maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/195#issuecomment-7751181793)
defers only the live historical observation. Confirm the deployment
maintainer's [one-time follow-up](../../docs/runbooks/image-publishing.md#one-time-follow-up-historical-traffic-weights)
is recorded for the next regular authorized deployment after stabilization.
Keep it pending until history is available; do not deploy, create a revision
or change traffic for it. Record only presence and values by role. Investigate
contradictions, revise and retest rather than assuming zero.

## Operator acceptance

Check both references in the pass detail against the reviewed file using
the revised [runbook](../../docs/runbooks/image-publishing.md#verify-the-deployment).
On the next authorized deployment, the existing job summary must show both
steps passing for a correct environment, with no routine manual image inspection.
Copy every served reference from the summary. Keep the pre-deployment pulls;
if verification fails, investigate the reported app and reason or use the
runbook rollback. Do not deploy or induce a broken rollout to run these tests.
