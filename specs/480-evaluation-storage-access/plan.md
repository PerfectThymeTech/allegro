# Implementation Plan: int · Let the console use the evaluation storage

**Branch**: `copilot/feature-let-console-use-evaluation-storage` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

One optional value, `app_environment.evaluation.enabled`, decides over one setting, four grants and two
expiries. Without it, the plan is the one of today. The run counter gets a mark that keeps it from expiring.
The delivery check learns that these four grants may be deleted, because today it would block switching off.

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, access, security, privacy, destructive, irreversible", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because it prepares new data access and automatic deletion. It follows the switch for notifications, which exists already, and adds no service, module, role definition or dependency. The reasons and what wasn't chosen are in [research.md](research.md).

Checks: the Terraform tests of both changed directories, the plan comparisons and the validator, delivery and contract tests in `code/tools`, one storage test in `code/management`, then `ci.py check` and the required CI jobs. The commands are in [quickstart.md](quickstart.md).

Impact: on merge nothing changes in any environment, because no environment file has the value.

Rollout: 1. Merge this change. 2. Deploy a console image that contains it, so that the counter has its mark from the first run on, and a runtime image that accepts the `origin` field and has the judge endpoint, as the configuration guide asks today. 3. Record the security and the privacy review in #273. 4. Set the value and the new reviewed fingerprint in `int` in a separate pull request, then plan and apply. Azure can need some minutes until new grants work. Until then the four pages can show errors.

Success and failure checks: the plan with the value creates four grants, updates two containers and the console, and deletes or replaces nothing. If it shows anything else for evaluation, don't apply it. After the apply, the owner of `int` creates a dataset, a judge and a simulated caller, runs them and opens Quality.

Recovery: remove the value, restore the previous fingerprint, then plan and apply. The plan deletes the four grants and updates two containers and the console. All stored data stays. An older console image can't start runs once the counter has its mark, so go back to one only with the pages switched off. The app can't bring back expired runs.

## Technical Context

Terraform with the azurerm provider, Python, Pydantic and the async Cosmos SDK, all in use already and in
their present versions. Hosting and storage stay as they are: Container Apps, one Cosmos DB account and one
storage account behind private endpoints. Terraform is tested with `terraform test` and mocked providers,
Python with pytest. `ci.py check` lints both.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing Azure resources, changed only through Terraform. No deployment from this change.
- **II**: identity only, one container for each grant, private endpoints, no key. The runtime gets nothing.
- **III**: documents and the diagram change with the code.
- **IX**: tests come first in each task.
- **X**: Enhanced, with the disabled-increment exception under *Deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XIII**: the settings contract of feature 004 isn't edited. Its test checks the new optional setting.
- **XVI**: the pattern of the notifications is reused. The delivery check gets one short list, no option.

## Design

### Switch

A local, `evaluation_enabled`, is true only when `app_environment.evaluation.enabled` is the boolean `true`.
The validation in `variables.tf` and `check_evaluation` in `validate_environment.py` accept exactly
`storage_account` and an optional `enabled`, as [the contract](contracts/evaluation-switch.md) says. The rules
for the environment, the region and the account name stay.

### Access

- **Cosmos DB**: `data_roles.management` in `data_store.tf` gets `evaluation-control`, `evaluation-records` and
  `evaluation-audit` while the switch is on. The module accepts these names only for `management`, and only
  while both the storage and the switch are on.
- **Blob Storage**: `azurerm_role_assignment.evaluation` in `evaluation.tf` gives the console's identity
  `Storage Blob Data Contributor` on the container `evaluation` only. It waits for the storage.

### Setting and order

The console gets `CALLER_EVALUATION_STORAGE` with `https://<storage_account>.blob.core.windows.net` in
`container_apps.tf`. Its `depends_on` gets `azurerm_role_assignment.evaluation`, `module.evaluation_endpoint`
and `module.data_store_endpoint`. The Cosmos grants are part of `module.data_store`, which it waits for already.

### Expiry

The data store module gets `evaluation_enabled`. While it is true, `evaluation-records` and `evaluation-audit`
have a default of 2,592,000 seconds (30 days). `evaluation-control` never has one. In the app, the counter is
stored with `ttl: -1` ([data-model.md](data-model.md)).

### Switching off through the pipeline

`plan_changes` in `terraform_delivery.py` refuses every plan that deletes something, apart from two exceptions.
Switching off deletes the four grants and updates three resources, so the pipeline would refuse it and FR-010
couldn't be met. A third exception names exactly these four addresses:

- `module.data_store.azurerm_cosmosdb_sql_role_assignment.this["management/evaluation-control"]`, and the same
  for `evaluation-records` and `evaluation-audit`
- `azurerm_role_assignment.evaluation[0]`

Each of them may be deleted, also when only some are left after an apply that failed halfway. Creates and
updates may be in the same plan. Replacing one of them, and deleting anything else, stays refused. A plan that
also removes the private evaluation services stays refused too, because that exception allows no other change.

## Diagram

```mermaid
flowchart LR
    I[Selection in int] --> A[Private storage account]
    I --> S[Private Cosmos DB account]
    A --> C[Container evaluation]
    S --> L[evaluation-control<br/>no expiry]
    S --> R[evaluation-records and<br/>evaluation-audit]
    M[Console] -.->|only when switched on| C
    M -.->|only when switched on| L
    M -.->|only when switched on,<br/>30 days| R
```

Diagram: The one above replaces the diagram "Empty evaluation storage" in `docs/architecture.md`, together with the endpoint and DNS parts that are there today. It shows that only the console gets access, and only through the switch.

Diagram index: The diagram stays under its section in `docs/architecture.md`, and `docs/runbooks/evaluation.md` links to it. The repository has no separate index for product diagrams.

## Documents

| Document | Change |
| --- | --- |
| `docs/configuration-guide.md` | The setting comes from the switch. Reviews are due first |
| `docs/runbooks/evaluation.md` | What is due before the value (reviews, a console image with this change, a runtime image with the judge endpoint), switch on, check, expiry with the audit records that can come back, switch off, clips after that. Removing the whole selection still proposes deleting the storage |
| `docs/architecture.md` | Diagram and the sentences that say there is no expiry or access |
| `docs/environments.md`, `docs/runbooks/platform-security.md` | The value and the four grants |
| `docs/runbooks/terraform-delivery.md` | The third exception |
| `docs/runbooks/image-publishing.md` | The limit for older console images |
| `docs/security.md`, the READMEs of the modules `data-store` and `evaluation-storage` | Only sentences that would be wrong |

## Risks

| Risk | Answer |
| --- | --- |
| The value is set before the reviews | A test refuses it in every environment file. The change that sets it has to change this test |
| Numbers of runs start again at 1 | The counter has its own mark, tested after the first and a later start |
| The new exception lets another deletion through | Four full addresses, no pattern. Tests with a replacement and with other addresses |
| The mocked provider hides a replacement of a container | The provider's documentation doesn't list the default expiry as a reason for one. The real plan is checked before the apply |
| Expired runs are still in the account's continuous backup | The runbook says so |
| The deployment identity may not grant the Blob role | It creates role assignments for this app already. If Azure refuses, the console isn't changed, because it waits for the grant |

## Threats and cost

Principle X asks for both. Failures are under *Risks*, the way back is under *Recovery*.

| Threat once it is on | Control | What remains |
| --- | --- | --- |
| Someone takes over the console and reads, changes or deletes evaluation data | Grants for single containers, private endpoints, no key | All data in these four containers is exposed. Clips have no backup |
| The runtime, which talks to callers, reaches this data | It gets no grant and no setting, and tests check both | None known |
| Someone stores words of a real person | The editor confirms that a case has no personal data. Only made-up data is allowed | No technical check finds it. The controls for real data are in #273 and #252 |
| Someone removes grants through the pipeline by using the third exception | It needs a reviewed change on `main` and an approved apply | The pages stop working. No data is lost |

**Cost**: this change costs nothing while it is off. The switch itself adds no resource with a fixed price: the
storage exists already, and Cosmos DB is serverless. Once on, the cost is requests, stored data and, mostly, the
models that answer and judge in runs. The app limits a run to 200 conversations, 6 open runs and 3 conversations
at once, and run records go after 30 days. That limits the pace, not the sum: there is no limit for a month in
the app. The change that sets the value therefore names a cost ceiling, as the evaluation runbook asks already.

## Deferred reviews

Decided with Q1: the independent security review and the independent privacy review of this design are deferred
to [#273](https://github.com/PerfectThymeTech/allegro/issues/273), which the maintainer owns. He names the reviewers.
Until both are recorded there, nobody sets the value in any environment. Reviews of the pull request aren't
deferred.

**Why it is inactive everywhere**: without the value there is no grant, setting or expiry, and the pages say
that they aren't set up. The mark on the counter is written only when a run starts, which needs the setting.

## Project Structure

```text
code/infra/terraform/app_environment/
├── variables.tf, evaluation.tf, data_store.tf, container_apps.tf   switch, access, setting, order
└── tests/evaluation.tftest.hcl                                     on, off, refused
code/infra/terraform/modules/data-store/
├── main.tf, variables.tf, README.md                                expiry, allowed names
└── tests/data_store.tftest.hcl
code/infra/terraform/modules/evaluation-storage/README.md           who gets access now
code/tools/scripts/validate_environment.py, terraform_delivery.py   same rules, third exception
code/tools/tests/                                                   plan comparison, validator, delivery,
                                                                    structure, settings contract
code/management/management_app/adapters/evaluation_run_store.py     the mark on the counter
code/management/tests/integration/test_evaluation_runs.py
docs/                                                               as listed above
```

## Complexity Tracking

No violation to justify.
