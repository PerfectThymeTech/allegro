# Implementation Plan: Strong consistency for the data store account

**Branch**: `copilot/fix-cosmos-consistency-issue` | **Date**: 2026-12-26 | [Spec](spec.md)

## Summary

Set the Cosmos DB account to Strong, guard the level with one Terraform test, and
make the recording-audit reader ask for Strong. Correct the texts that name the
level. See [research](research.md) for sources and rejected alternatives.

Rationale: One fixed setting makes the account match the approved design. The existing language (Python 3), infrastructure tool (Terraform), storage (serverless Cosmos DB) and hosting stay; the rejected alternatives are weaker readers, a module input for the level, and a Python test that parses Terraform.
Checks: `terraform test`, `terraform validate`, `terraform fmt` and the security scan through `verify_terraform.py check`; pytest for the recording tests; Ruff and the type and lock checks through `ci.py check`; `verify_docs.py` for links; then the full `CI` workflow on the pull request.
Evidence: {"track": "standard", "reason": "No independent binding proof for the manual source; only an approved spec selects lightweight", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "plan", "rationale", "checks", "research", "data model", "quickstart", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Technical Context

- **Terraform**: 1.17.2 with `azurerm` 5.15.0, tested with a mocked provider.
- **Application**: `azure-cosmos` 4.17.1 in `code/management`; no dependency changes.
- **Interfaces**: no module input or output, API, or screen changes.

## Constitution Check

**Before design**: pass. **After design**: pass, no exceptions.

- **II, XV**: identity-only access, private networking and dependencies stay as they are.
- **III**: the module README and the recordings runbook change in the same pull request.
- **VIII**: the change is Terraform only, with no plan against a real environment and no apply.
- **IX**: the Terraform test and the recording-audit test fail before their fixes.
- **X, XI, XIV**: a person approves before implementation; separate agents review.
- **XVI**: a fixed value and one header; no new abstraction.

## Changes

| File | Change |
| --- | --- |
| `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl` | New run `account_supports_the_strong_reads_applications_request` |
| `code/infra/terraform/modules/data-store/main.tf` | `consistency_level = "Strong"`, with a one-line reason |
| `code/infra/terraform/modules/data-store/README.md` | Level, reason, read cost, and what to do with an existing account |
| `code/management/tests/integration/test_recording_audit.py` | The test double accepts only Strong reads |
| `code/management/management_app/adapters/recording_audit.py` | `_read` asks for Strong |
| `docs/runbooks/recordings.md` | "Session consistency" becomes "Strong consistency" |

If #335 is on `main` when implementation starts, the two headers in
`evaluation_store.py` and its test double change the same way. If not, that change
is tracked separately. `docs/acceptance/us2.md` is already right and stays as it is.

## Rollout and rollback

1. Change the account. Terraform updates it in place; don't apply a plan that
   replaces the account.
2. Then deploy or restart the applications, so that they read the new level.

To roll back, do the reverse: applications first, then the account.
