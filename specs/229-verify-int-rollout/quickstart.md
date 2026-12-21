# Validate offline rollout evidence after implementation

From the repository root with the [prepared tools environment](../../docs/development-setup.md#locked-python-preparation),
use no Azure login, manifests or network access. These are planned checks, not live evidence.

```sh
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_rollout_report.py code/tools/tests/test_check_environment.py code/tools/tests/test_terraform_delivery.py
uv run --project code/tools --no-sync python code/tools/scripts/rollout_report.py --case healthy
```

Repeat the second command with each case. Check the [layout and exit status](contracts/report.md).

| Case | Expected |
| --- | --- |
| `healthy`, `recovered` | 0; every final recipient shown, including split traffic; no prior stale row after recovery |
| `no-history` | 0 for matching images; history unknown, probes not run |
| `stale`, `pull-failed` | 1; stale 1% on a later page or failed pull identified |
| `partial`, `denied`, `wrong-run` | 1; no partial success, fallback or wrongly attributed evidence |
| `later-failure` | 1; failed headline despite matching image rows |

An unknown case must return 2 without printing the argument. Verify synthetic
private markers never appear, even on errors. A clean run says nothing about
live traffic or a functional journey.
