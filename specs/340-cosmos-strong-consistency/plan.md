# Implementation Plan: Strong consistency for the data store account

**Branch**: `copilot/fix-cosmos-consistency-issue` | **Date**: 2026-12-26 | [Spec](spec.md)

## Summary

Set the Cosmos DB account to Strong, guard the level with one Terraform test, and
make the recording-audit reader and both evaluation-storage reads (#352) ask for
Strong. Correct the texts that name the level. See [research](research.md) for
sources and rejected alternatives.

Rationale: One fixed setting makes the account match the approved design. The existing language (Python 3), infrastructure tool (Terraform), storage (serverless Cosmos DB) and hosting stay; the rejected alternatives are weaker readers, a module input for the level, and a Python test that parses Terraform.
Checks: `terraform test`, `terraform validate`, `terraform fmt` and the security scan through `verify_terraform.py check`; pytest for the recording and evaluation tests; Ruff and the type and lock checks through `ci.py check`; `verify_docs.py` for links; then the full `CI` workflow on the pull request.
Evidence: {"track": "standard", "reason": "Previously approved full design", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "plan", "rationale", "checks", "research", "data model", "quickstart", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Technical Context

- **Terraform**: 1.17.2 with `azurerm` 5.15.0, tested with a mocked provider.
- **Application**: `azure-cosmos` 4.17.1 in `code/management`; no dependency changes.
- **Interfaces**: no module input or output, API, or screen changes.

## Constitution Check

**Before design**: pass. **After design**: pass, no exceptions.

- **II, XV**: identity-only access, private networking and dependencies stay as they are.
- **III**: the module README and the recordings runbook change in the same pull request.
- **VIII**: the change is Terraform only, with no plan against a real environment and no apply.
- **IX**: the Terraform, recording-audit and evaluation tests fail before their fixes.
- **X, XI, XIV**: separate agents review. Copilot gave the approvals behind T001 to T004
  under a standing instruction, so Q8 asks @marvinbuss himself for the whole design, before T005 starts.
- **XVI**: a fixed value and three headers; no new abstraction.

## Changes

| File | Change |
| --- | --- |
| `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl` | New run `account_supports_the_strong_reads_applications_request` |
| `code/infra/terraform/modules/data-store/main.tf` | `consistency_level = "Strong"`, with a one-line reason |
| `code/infra/terraform/modules/data-store/README.md` | Level, reason, read cost, and what to do with an existing account |
| `code/management/tests/integration/test_recording_audit.py` | The test double accepts only Strong reads |
| `code/management/management_app/adapters/recording_audit.py` | `_read` asks for Strong |
| `code/management/tests/evaluation_double.py` | Both test doubles accept only Strong reads (lines 110 and 181) |
| `code/management/management_app/adapters/evaluation_store.py` | `_read` and the audit comparison ask for Strong (lines 160 and 275) |
| `docs/runbooks/recordings.md` | "Session consistency" becomes "Strong consistency" |

T005 changes the two evaluation files; T001 to T004 cover the others. `docs/acceptance/us2.md` is already right and stays as it is, and
so does `specs/119-evaluation-foundation/`, which records that feature's decision.

## Rollout and rollback

1. Change the account. Terraform updates it in place; don't apply a plan that
   replaces the account.
2. Then deploy or restart the applications, so that they read the new level.

To roll back, do the reverse: applications first, then the account.
