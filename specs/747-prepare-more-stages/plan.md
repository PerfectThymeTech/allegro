# Implementation Plan: Prepare more stages and share what can be shared

**Branch**: `copilot/prepare-more-stages` | **Date**: 2027-01-02 | **Spec**: [#747](spec.md)

## Summary

Two optional values let a test stage use the state account and the private DNS zones of `int`. The
checks refuse them for production and compare them with the file of `int`. One document decides for
each resource whether it is shared and ends with the checklist for a new stage. An example for `tst`
is checked on every pull request and can't be deployed.

The design was built completely in a copy outside the repository. It needs **85 new lines** of
Terraform without tests, of the 200 allowed, so nothing has to be left out. The plan of `int` is the
same before and after.

Rationale: The two shared things are optional inputs of modules that exist, so a stage without them gets exactly the plan of today, and no new module, root, workflow or service is needed.

Checks: Before the merge, all of these have to pass: the Terraform tests and the validator tests in quickstart.md, the example stage is accepted and every refused combination of FR-006 is refused, the plans of int before and after are identical for all three roots, the document check, and Project checks. What the trial has shown so far is in research.md.

Evidence: {"track":"high-risk","reason":"intentChanged, interface, access, security","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Terraform 1.17.2 with the pinned azurerm provider in `code/infra/terraform`, and Python 3.14 in
`code/tools`, as today. Tests are native Terraform tests with mocked providers, and pytest. No new
dependency and no change of a workflow: the storage area for plans already comes from the GitHub
variable `TF_PLAN_CONTAINER`.

## Lines for each file

Counted in the trial with `git diff --numstat`, below `code/infra/terraform/`:

| Terraform file | New | Removed |
| --- | --- | --- |
| `modules/state-backend/main.tf` | 26 | 0 |
| `modules/state-backend/variables.tf` | 6 | 0 |
| `state/variables.tf` | 13 | 0 |
| `state/state_backend.tf` | 1 | 0 |
| `app_environment/main.tf` | 1 | 1 |
| `app_environment/variables.tf` | 1 | 0 |
| **Shared state account** | **48** | **1** |
| `modules/private-dns/main.tf` | 10 | 3 |
| `modules/private-dns/variables.tf` | 12 | 0 |
| `modules/private-dns/outputs.tf` | 1 | 1 |
| `bootstrap/variables.tf` | 11 | 0 |
| `bootstrap/private_dns.tf` | 3 | 0 |
| **Shared zones** | **37** | **4** |
| **Together** | **85** | **5** |

Not Terraform: 80 new lines in `validate_environment.py`, 5 in `check_environment.py`, 3 in
`terraform_delivery.py`, where about 30 more lines only move to the right, and about 180 in the three
JSON files of the example. Tests and documents aren't written yet.

## Design

**1. Shared state account (FR-002, FR-004, FR-007).** The file of `int` may name test stages in
`state.shared_with`, each with the object IDs of its deployment identities. The `state` root then
creates the containers `tfstate-<stage>` and `tfplans-<stage>` and gives these identities *Storage
Blob Data Contributor* on those two only. An identity may occur only once, also among the writers of
`int`, because it would otherwise reach the state of two stages. The default is empty. A test stage writes
`state.shared_from: "int"` with the group and account of `int`. It has no `state` root and no
`state.azurerm.tfbackend.json`, and its other two roots use `tfstate-<stage>`. `app_environment`
reads the outputs of `bootstrap` from a container that is fixed to `tfstate` today; that becomes
`state.container_name` with the same default.

Before every plan and apply, `terraform_delivery.py` reads the settings of the account, such as whether
keys are off. The identity of a sharing stage has no right for that. So only `int` checks the account, and a
sharing stage checks that its own two containers aren't public (Q6).

**2. Shared zones (FR-003, FR-004, FR-008).** A test stage names the resource group with the zones of
`int` in `bootstrap.shared_private_dns_resource_group_id`. The module then creates no zone, derives
the ten IDs from the group, and links the stage's own network to each. Link names get the stage as an
ending, because a name is unique within a zone; `int` keeps its names. The output has the same shape,
so `app_environment` doesn't notice. The document names an own role for the deployment of `tst` that can
use the zones and manage links, but can't change records (Q8).

**3. Checks (FR-006 to FR-008).** `validate_environment.py` allows sharing only for `dev` and `tst`
and only with `int`, compares the shared group, account and zones with the file of `int`, and expects
`tfstate-<stage>` and no state file of a sharing stage. It refuses an identity that occurs twice, and
reports a `state` that is no object as today, without a crash. Every other rule about names that only one
stage may use stays. Terraform repeats the rules about the allowed stages and the identities. `terraform_delivery.py`
passes the container on. `check_environment.py` leaves the check of the account to `int`, because a
sharing stage may not read its settings.

**4. Example (FR-011).** `code/infra/examples/tst/` has the three files. A test copies them beside the
real `int` and runs the same checks as for a real stage, and a Terraform test plans them. The delivery
script reads only `code/infra/environments/`, so selecting `tst` stops before the sign-in to Azure.
Identifiers are made up, except for the shared resources of `int`. Console v2, quality checks and
recordings are off, and there is no public access.

**5. Document (FR-001, FR-009, FR-010, FR-012).** `docs/stages.md` has the picture, the table of
resources, the two prices that decide what is worth sharing, moving a version, and the checklist.
`docs/environments.md`, the runbooks and `docs/repository-layout.md` get only the changed facts and a
link to it. `docs/runbooks/environment-bring-up.md` already has the commands for a stage with its own
account, so the checklist links to its steps and doesn't repeat them.

Diagram: One Mermaid picture in docs/stages.md shows int, tst and production from left to right, and which of them use the state account and the zones of int.

Diagram index: The picture is a Mermaid block in the document itself, so it needs no entry of its own.

Rejected alternatives and sources are in the [research](research.md).

## What sharing opens up

| Risk | What limits it | What remains |
| --- | --- | --- |
| The deployment of `tst` can disturb the names of `int` in the zones | Only test stages share, `int` has made-up data, and a person grants an own role that can't change records | The role can remove the link of `int`. `int` then loses the way to its database, vault and models until `bootstrap` is applied again. Whether the role is enough is proven only when `tst` is created |
| The deployment of `tst` reads the state of `int`, which can hold two secrets | Its rights on data are only on two containers of its own, and no identity may belong to two stages | Whoever manages the account of `int` can reach all of them |
| Somebody changes a setting of the shared account by hand, for example turns keys on | `int` checks the settings before each of its own plans | A deployment of `tst` doesn't notice it. It is found at the next plan of `int` (Q6) |
| The account or the zones of `int` are gone | A delete lock on the account. A zone can't be deleted while a network is linked | Without the account, no sharing stage can be deployed. Running stages go on |
| A stage gets a private connection for logs | The document says that it needs its own zones first | These names are the same in every stage, so the last one would redirect the logs of the others |
| Somebody lets production share | Terraform and the validator both refuse it | None known |

## Risks and rollout

Impact: Maintainers can describe a test stage that shares. Nothing in Azure changes, no right is granted, and no file of a real stage uses the new values.

Rollout: The merge deploys nothing. Afterwards a maintainer can plan the three roots of int from main with expect_no_changes. Creating tst is a later decision in issue #769.

Success and failure checks: Before the merge, the plans of int with mocked providers are identical before and after. After it, the plan of a maintainer shows nothing to add, change or destroy. Anything else is a failure, and nothing is applied.

Recovery: Revert the merge. As long as no stage shares, no state and no resource depends on the new values. Once a stage shares, it has to be taken down before the revert, because the plan of int would otherwise delete its storage areas.

**When `tst` is really created**, the file of `int` gets an entry, and the plan of its `state` root
adds 2 containers and 2 rights for each deployment identity. The trial with one identity showed these
four and no other change. That is part of creating `tst`, not of this feature.

**Taking down a stage that shares**: the delete lock on the account also blocks deleting its rights
and, as far as I can tell from the documentation, its containers. The document says that the owner of
`int` lifts the lock on purpose for it.

## Constitution Check

Checked before and after the design; no violations. A person deferred the reviews of Principle X.

- **I, V**: hosting, storage and regions stay as they are. Nothing is created.
- **II, VII**: no secret in a file. Each stage reaches only its own state.
- **III**: the documents and the picture change in the same pull request.
- **VIII Terraform**: impact and recovery are above, and the state stays encrypted, locked and limited
  by rights. Due before approval: nothing more. Due before the merge: format, validation, tests and
  the security scan. Nothing is applied here, so no plan review for an apply is due.
- **IX**: every task starts with its tests, for allowed, default and refused values.
- **X Enhanced**: the trust between stages changes as soon as one shares. Threats, failures, cost and
  recovery are in this plan. It uses the *disabled increment exception*: the change is reversible,
  has no live effect and is inactive everywhere, because no file of a real stage uses it.
  - **Due before approval**: done. @marvinbuss, who owns security, access and cost, deferred the three
    reviews to [#769](https://github.com/PerfectThymeTech/allegro/issues/769) in
    [this answer](https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8308415109) (Q7).
    The ledger has the reason, the planned proof, the owner and the issue.
  - **Due before the merge**: proof that `int` is unchanged, that no file of a real stage shares,
    that missing values keep today's behavior, and that wrong values are refused before a plan (T001, T002,
    T003). The same comparison of `int` covers the way back, because a revert restores the code it is
    compared with. The ledger gets the results.
  - **Due before the first stage shares**: the deferred reviews, on the built code, and the proof that the
    role for the zones is enough. Both are in #769.
- **XI, XIII, XIV**: a person approves before any code, and merges. Copilot code review and the
  spec-conformance review are due before the merge.
- **XV**: no dependency or action changes. Secret scan before each push.
- **XVI**: optional inputs only, no new module, root or service.
- The other principles aren't affected.

## Project Structure

```text
code/infra/terraform/state/, modules/state-backend/           # areas and rights for a sharing stage
code/infra/terraform/bootstrap/, modules/private-dns/         # shared zones, links only
code/infra/terraform/app_environment/main.tf, variables.tf    # container of the bootstrap state
code/infra/examples/tst/                                      # the checked example
code/tools/scripts/validate_environment.py                    # allowed and refused combinations
code/tools/scripts/terraform_delivery.py, check_environment.py
code/tools/tests/                                             # tests of the three scripts and the example
docs/stages.md                                                # the document with the checklist
docs/environments.md, docs/repository-layout.md, docs/runbooks/   # changed facts and links
```
