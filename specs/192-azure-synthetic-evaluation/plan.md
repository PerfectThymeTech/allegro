# Implementation Plan: Private evaluation AI services on Azure (#192, increment 1)

**Branch**: `copilot/fix-98260977-1430241032-dc5e2984-7312-4048-9aa2-5e786ddd2b75` | **Revised**: 2026-12-26 | **Spec**: [#192 increment 1](spec.md) | **Issue**: #310 (sub-issue of #192)

## Summary

Add one optional object, `app_environment.synthetic_evaluation`, to the
existing `app_environment` root. When it is present in `int`, Terraform
first checks the reviewed evidence record with preconditions. It then
creates:

- a dedicated AI Services account with one pinned `gpt-6-luna` deployment;
- a separate Language account;
- one private endpoint for each account, in the existing subnet and private
  DNS zones.

When the object is absent, nothing changes. Removing it plans the deletion
of exactly those resources. The existing delivery gets one narrow
exception so that this plan can be applied without a destroy plan. The
increment adds no identity, grant, workload, storage, monitoring, image or
workflow. Everything else from the full #192 design is deferred and stays
in history at `97b17a90` ([spec](spec.md#deferred-scope)).

## Technical Context

- **Platform:** existing `int` only, Sweden Central, existing delivery on
  GitHub-hosted runners. Terraform 1.17.2 and AzureRM 5.15.0 with the
  existing lock file. No new provider.
- **Code:** HCL in `code/infra/terraform/app_environment`, with the existing
  `modules/private-endpoint` module. One Python change in
  `code/tools/scripts/terraform_delivery.py`.
- **Tests:** `terraform test` with the existing mocked providers, pytest for
  the delivery guard, and the existing repository checks (`ci.py check` and
  `ci.py test`). All run offline.
- **Constraints:** no new permissions, grants, keys or live calls. No
  change to the checked-in environment files, so every environment stays
  inactive.

## Constitution Check

**Enhanced track (constitution 8.0.0).** The increment adds infrastructure
with cost and a private network boundary. Its gates were reopened on
2026-12-26 to add the scope record and this evidence. The scope is the one
of 2026-12-22. This revision needs a fresh human approval; earlier approvals
are history.

The 2026-12-21 maintainer decision deferred three domain design reviews
until before the first affected live operation:

- Azure platform and identity;
- Terraform delivery and networking;
- evaluation and privacy.

An apply of this increment is such an operation. The reviews must cover the
applied revision and their findings must be resolved first
([deferral record](gates.md#proposed-review-deferral)). The platform owner
owns this increment and the decision to apply it. The #252 owner owns the
consumer's identity, grants and qualification.

| Principles | Check |
| --- | --- |
| I, II, XV | Azure services in Sweden Central, Entra-only authentication (local keys disabled), no public access, no grants. Pass. |
| III | Document the services, evidence, teardown and delivery exception in `docs/`, with the existing Mermaid delivery diagram. Pass. |
| IV–VII, XVII | No call path, UI, agent tool or telemetry change. Not applicable. |
| VIII, IX | Existing root, pinned providers, protected saved-plan apply, tests first with mocked providers. Pass. |
| X, XI, XIV, XVI | Spec-driven, independent reviews, fresh approval, human merge. Pass when the gates close. |
| XIII | One feature directory; no shared-asset change (`.github`, `tooling`, `.specify`). Off by default; absent configuration and upgrade proven unchanged; activation is a separate human decision; #192 stays open. Pass. |
| XVIII | No evaluation runs; #252 keeps the T033 and privacy gates. Pass. |

### Why this increment stays inactive

No checked-in environment file sets `synthetic_evaluation`. Every added
resource and output value depends on it, so existing plans don't change.
The delivery exception applies only to a plan whose deletions are all
evaluation resources. Every other deletion stays blocked. Rollback while
inactive is a reviewed source revert. No data migration, remote write or
permission change is needed.

## Design

### Terraform (`app_environment`)

- `variables.tf`: an optional object, kept raw until it is validated. A
  typed object would silently drop unknown attributes and convert types.
  Validation compares it, at every level, with the closed schema in
  `synthetic_evaluation.tf` and rejects:
  - a missing, unknown or wrongly typed attribute;
  - an environment other than `int` in Sweden Central;
  - a name that isn't one lowercase DNS label of at most 63 characters;
  - names equal to each other or to the runtime model account;
  - a tier other than S or S0;
  - a capacity that isn't a positive whole number.
- `synthetic_evaluation.tf` (new file):
  - `terraform_data.synthetic_evidence` carries the FR-004 preconditions.
    Freshness uses `plantimestamp()` at plan time. A second precondition
    uses `timestamp()`, which is unknown during plan, so Terraform evaluates
    it when the saved plan is applied.
  - Both accounts depend on the evidence check, so a failure stops the plan
    or apply before any evaluation resource.
  - Accounts: `azurerm_cognitive_account.synthetic` for `model` (AIServices
    S0) and `language` (TextAnalytics at the tier). Each has
    `public_network_access_enabled = false`, `local_auth_enabled = false`,
    a default-deny `network_acls` and a custom subdomain equal to its name.
  - Deployment: `azurerm_cognitive_deployment.synthetic` with
    `NoAutoUpgrade`, Global Standard and the configured capacity.
  - Endpoints: `module.synthetic_endpoint` reuses `modules/private-endpoint`
    with the existing `local.zones`. The model uses the OpenAI, Cognitive
    Services and AI Services zones; Language uses Cognitive Services.
- `outputs.tf`: a new `evaluation_services` output, null when absent. The
  `environment_manifest.private_endpoints` list adds the new endpoints, so
  `check_environment.py` verifies their approval after an apply.

### Delivery (`code/tools/scripts/terraform_delivery.py`)

Without `destroy`, `plan_changes` accepts a deletion only as the exact
evaluation teardown ([approval](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7931007308)).
The plan must give a pure `["delete"]` action to all six resource addresses
in `REMOVABLE` and to nothing else:

- `terraform_data.synthetic_evidence[0]`;
- `azurerm_cognitive_account.synthetic["model"]` and `["language"]`;
- `azurerm_cognitive_deployment.synthetic[0]`;
- `module.synthetic_endpoint["model"].azurerm_private_endpoint.this` and
  `["language"]`.

Every other resource change must be `no-op` or `read`. Output changes are
counted as before. A partial set, a replacement, a create or update, or any
other deletion fails with `terraform_destructive_plan_blocked`. Plan and
apply both call the same function, so both enforce it.

### Documentation

- `docs/environments.md`: a section on the object, evidence and teardown.
- `docs/runbooks/terraform-delivery.md`: the second deletion exception.

### Removal from the net diff

Every other change made by this PR is restored to `main`'s content. That
covers the workload, controller, worker, protocol, evidence and plan
scripts, Dockerfiles, delivery and validator changes, tests and runbook.
The earlier Terraform files are restored the same way. The removed work
stays reachable at `97b17a90`.

## Evidence

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, security, destructive", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Reusing the existing root, module, DNS zones and saved-plan delivery adds the two accounts without a second state, new tooling or new permissions; the rejected alternatives are in [research](research.md#decisions).

Checks: the [offline checks](quickstart.md#offline-checks), which are `ci.py prepare`, `ci.py check` and `ci.py test`, with `terraform test` in `app_environment` and `pytest code/tools/tests/test_terraform_delivery.py -k removable` as the focused runs.

Impact: None while the object is absent, which is the case in every checked-in environment. Enabling it in `int` adds two billed accounts, one deployment that uses Global Standard quota, two private endpoints and one state record. The runtime account and its quota are untouched.

Rollout: Merge inactive. Enabling is a separate reviewed pull request and a separately authorized apply, after the three deferred reviews and with #250, #251 and #300 respected ([enable](quickstart.md#enable-separately-authorized)).

Success and failure checks: Success is a private plan that adds only the six evaluation addresses, then an apply whose `check_environment.py` step finds both private endpoints approved. Failure is a rejected object, a failed evidence precondition or `terraform_destructive_plan_blocked`; validation and the plan-time checks stop the run before any resource changes.

Recovery: While inactive, revert the source change. After a failed or unwanted apply, remove the object and apply the reviewed plan that deletes exactly the six addresses ([teardown](quickstart.md#teardown)). If only some of the six exist, that plan is blocked: first complete the apply with current evidence, then tear down. If the apply can't be completed, removing the remainder needs its own reviewed change. The accounts hold no data to restore.

## Project Structure

### Documentation (this feature)

[Research and alternatives](research.md) · [configuration and evidence](data-model.md)
· [output and delivery contract](contracts/evaluation.md) ·
[offline validation, enable and teardown](quickstart.md) · [tasks](tasks.md).

### Source Code (repository root)

```text
code/infra/terraform/app_environment/
├── synthetic_evaluation.tf                  # new: evidence check, accounts, deployment, endpoints
├── variables.tf                             # optional synthetic_evaluation object and validation
├── outputs.tf                               # evaluation_services and manifest endpoints
└── tests/synthetic_evaluation.tftest.hcl    # new: offline tests
code/tools/scripts/terraform_delivery.py     # evaluation-only deletion exception
code/tools/tests/test_terraform_delivery.py  # tests for the exception
docs/environments.md
docs/runbooks/terraform-delivery.md
```

## Complexity Tracking

None. The increment adds one Terraform file, one test file and a narrow
delivery exception.
