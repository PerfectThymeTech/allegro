# Implementation Plan: Switch conversation records on, with a way back

**Branch**: `copilot/feature-switch-conversation-records-on` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

The modules for storage and monitoring already have one input for everything that is protected. That input gets
a value of its own. The existing value then only sets the runtime's setting. One validation, two checks of the
environment file and a shorter runbook complete it. The reasons are in [research.md](research.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, access, security, privacy, breaking, irreversible", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Two inputs are connected to the new value, and nothing else moves. No resource, address, output, role or setting changes, and neither does the runtime or the console. A trial with mocked providers ([research.md](research.md), R1) showed the way back before this plan was written.

Checks: Terraform's own tests with mocked providers and pytest, listed in [quickstart.md](quickstart.md), then `ci.py check` and `ci.py test`. In CI the jobs behind `Project checks` run the same.

Impact: None on merge, because no file sets either value to `true`. Later, in `int`, the storage value adds the container, the procedure, the role, its assignment and the alert. The recording value restarts the runtime with one changed setting.

Rollout: Merge. Then the agent reviews privacy and security, and the result is recorded in [#287](https://github.com/PerfectThymeTech/allegro/issues/287). Then the maintainer sets both values for `int` in a separate change and deploys. Other environments stay off until another person's reviews and the latency comparison are done.

Success and failure checks: After switching on, the check of the environment passes and a conversation from Test Lab appears under Conversations and in the Overview. `settings-complete` fails if the file and the runtime differ. The alert `alert-record-drops` reports lost records. A plan that deletes anything is wrong and must not be applied.

Recovery: Set the recording value back to `false` and deploy. That changes only the runtime, and the stored records stay. Before the first use, reverting the commits is enough. After it, a revert would try to remove the storage, and the protection refuses that plan.

## Technical Context

Terraform 1.17.2 with the azurerm provider, its native tests with mocked providers, and Python with pytest for the
checks in `code/tools`. No new dependency.

## Constitution Check

Checked before and after the design; no violation.

- **I, IV, VIII**: the existing resources, still managed by Terraform. No new service, and tests need no Azure access.
- **II**: the role keeps its actions and its one container. No key, public endpoint or grant for a person is added.
- **III**: the runbook and every document that says that all environments are off change in this pull request.
- **IX**: the tests come first in each task and fail without the change.
- **X**: Enhanced, because access and storage that can't be removed can exist without recording. Threats, failures,
  cost and recovery are below. The exception for a disabled increment applies: it is off everywhere, it can be
  reverted before the first use, and the independent reviews are deferred to #287. The person who approves this
  plan confirms that, and the ledger holds the record. Both rounds and their due dates are in the spec's [changed commitments](spec.md#changed-commitments).
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are marked so.
  Implementation waits for approval.
- **XVI**: one value and one validation. The rejected designs are in [research.md](research.md).

## Design

### Terraform (US1, US2)

In `code/infra/terraform/app_environment`:

- `variables.tf`: `records_storage_enabled = optional(bool, false)` in `data_store`, and one validation:
  `application.records_enabled` needs `data_store.records_storage_enabled`. The message names both.
- `data_store.tf` and `monitoring.tf`: the input `records_enabled` of the two modules gets the new value.
- `container_apps.tf` stays. `CALLER_RECORDS_ENABLED` comes from `application.records_enabled`, and the runtime
  already depends on the whole storage module, so it starts after the container and the role assignment.

The modules keep the name of their input, their `moved` blocks and their `prevent_destroy`. Only the texts change
that say that switching recording off would remove the storage.

### Checks of the environment file (US3)

- **Before a merge**: `test_all_reviewed_environments_leave_conversation_metadata_off` in
  `code/tools/tests/test_application_settings_contract.py` allows `int`, and only `int`, for both values. It reads
  every checked-in file and names the one that fails. Its rule is one function, so that a second test can give it
  made-up files.
- **After a deployment**: `settings_complete` in `code/tools/scripts/check_environment.py` also fails for a storage
  value of the wrong kind, for recording without storage and for either value outside `int`.

The rules are in [contracts/environment-values.md](contracts/environment-values.md).

### Runbook (FR-010 to FR-012)

`docs/runbooks/conversation-records.md` starts with the table of the four combinations. Its headings are then
*Switch on* (the reviews first, then the values), *Check*, *Switch off*, *Roll back or restore* and *Diagnose and
recover*. The last two keep their names, so links to them still work, and keep their content except for sentences
about the old behavior. *Before real callers* names the reviews by another person and the latency comparison.

Three documents say that nothing is provisioned while recording is off: `docs/security.md` (resources and access),
`docs/runbooks/monitoring.md` (the alert) and `docs/runbooks/text-history.md` (the procedure). From now on that
depends on the storage value, so they say so.

## Threats, failures and cost

| Risk | Answer |
| --- | --- |
| The runtime has access to a container that it doesn't use | The same narrow role as in #118: one identity, one container, no deletion. Only `int` may have it, and the agent's review comes first |
| Someone sets a value for another environment | The test before the merge fails, and so does the check after a deployment |
| Someone takes the storage value back | Terraform refuses the plan and nothing changes. The runbook says so in its table |
| A new role assignment exists but doesn't work yet | Calls go on, lost records are counted, and the runtime tries again every five seconds. The runbook says to wait before the check |
| Someone goes back to an image from before `193448c` | It answers 503 for records with waiting times. The runbook names the oldest image |
| Records expire while recording is off | As decided in #118. The runbook says it where it explains switching off |
| Cost | The database bills storage and requests, so an empty container costs almost nothing. The alert adds the price of one alert rule |

## Project Structure

```text
code/infra/terraform/app_environment/      variables.tf, data_store.tf, monitoring.tf, tests: records.tftest.hcl (new), composition.tftest.hcl, evaluation.tftest.hcl
code/infra/terraform/modules/              data-store and monitoring: README.md, description of the input, one comment
code/tools/scripts/check_environment.py    more refusals in settings_complete
code/tools/tests/                          test_check_environment.py, test_application_settings_contract.py, test_validate_environment.py
docs/runbooks/conversation-records.md      shortened
docs/                                      architecture.md, security.md, runbooks/text-history.md, runbooks/monitoring.md
```
