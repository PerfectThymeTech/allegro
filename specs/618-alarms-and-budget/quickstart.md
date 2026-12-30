# Quickstart: verify the alarms and the budget

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md). Steps 1 to 3 need no Azure access.

1. The pattern matches a real line of each application:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_alert_query.py
   uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_alert_query.py
   ```

   With the old query in `modules/monitoring/main.tf`, both fail.

2. The modules, the delivery and the environment check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
   uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_terraform_delivery.py code/tools/tests/test_validate_environment.py
   ```

   Without the setting there is no budget, with 50 there is one.

3. The repository checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the merge, a maintainer does the rest:

4. Deploy `app_environment` in `int`. Before you approve the apply, check in the job summary that
   this change brings one alarm changed (`dependency-failures`), one alarm deleted (`latency`) and
   nothing else, both under `module.monitoring.azurerm_monitor_scheduled_query_rules_alert_v2.this`.
5. Send the test alarm (`check_environment.py --test-alert`) and record that it arrived.
6. Set the [limit](contracts/environment-setting.md) in a separate change. Its job summary lists
   `module.monitoring.azurerm_consumption_budget_resource_group.models[0]` as added.
7. A few days later, compare the current cost of the budget in the portal with the cost of the
   account. If it stays at 0 although the models were used, the filter doesn't match.
