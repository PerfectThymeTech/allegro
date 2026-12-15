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

## Operator acceptance

Check both references in the pass detail against the reviewed file using
the revised [runbook](../../docs/runbooks/image-publishing.md#verify-the-deployment).
On the next authorized deployment, the existing job summary must show both
steps passing for a correct environment, with no manual revision inspection.
Copy every served reference from the summary. Keep the pre-deployment pulls;
if verification fails, investigate the reported app and reason or use the
runbook rollback. Do not deploy or induce a broken rollout to run these tests.
