# Implementation Plan: The deployment check warns before the console's sign-in secret expires

**Branch**: `copilot/fix-sign-in-secret-expiration` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

`secrets-present`, the part of the deployment check that looks at secrets, also asks Entra when the console's
sign-in secret ends. It fails when 14 days or fewer are left. The runbook says what warns, and how to renew.
See [decisions](research.md), [data](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

Rationale: Standard. A deployment check that was green can now be red. It only reads, with a permission the deployment identity already has. No Terraform, workflow, dependency or app changes, and a revert restores the old check.

Checks: the tests in [quickstart.md](quickstart.md), first of all the one that fails today, then `ci.py check` and the required CI jobs.

## Technical Context

Python 3.14 in `code/tools`, with nothing new to install. Tests use pytest with a stand-in for Azure and Entra,
so they need no network. The check sends one more small request per run.

## Constitution Check

Checked before and after design; no violation.

- **I, IV to VIII**: no service, contract, app, log or Terraform changes.
- **II**: no new permission. Entra never returns the secret itself, and the check ignores the first characters
  that it does return.
- **III**: the runbook changes in the same pull request.
- **IX**: the failing test comes first.
- **X, XI**: a person answered the clarify round. Implementation waits for approval.
- **XIII**: only this feature's directory, the check, its tests and the runbook change. No workflow changes.
- **XVI**: one short function and one new test. No option, setting or new check name.
- **XVII, XVIII**: no page and no agent changes.

## Design

**The check.** A new function next to `secrets_present` in `check_environment.py` reads `passwordCredentials` of
the console's app registration, takes the latest end date and compares it with now. `secrets_present` adds
its result to the problems it already reports, so a missing vault secret and an ending one show up together.
The checks of the vault and of the sign-in address stay as they are.

| Situation | Result | Message |
| --- | --- | --- |
| More than 14 days left | pass | "secret names present", as today |
| 14 days or fewer left, or already ended | fail | "sign-in secret: ends at 2027-02-06 00:00 UTC, renew it" |
| Registration not readable, no secret in it, or an end date missing or not readable | fail | "sign-in secret: no end date can be read from the app registration" |

The time is in the message because the identity script sets only a date. The secret then stops at the start
of that day, not at its end.

**The runbook.** The *Sign-in secret* entry in `docs/runbooks/environment-bring-up.md` says:

- what warns: the check at a deployment, from 14 days before the end, and the reminder that the person sets;
- how to renew: the steps of today, and that the script creates a new secret only in the last 14 days;
- in one sentence, that a renewal is finished only after the deployment, because the check passes as soon as
  the new secret exists in Entra;
- that the old secret stays in Entra and ends by itself.

## Rollout and recovery

Merging deploys nothing and renews nothing. The new check runs at the next deployment of the app environment.
If it fails, that deployment is already applied; renewing the secret and deploying again makes it green.
Reverting the change restores the old check.

## Project Structure

```text
code/tools/scripts/check_environment.py       the end date in secrets-present
code/tools/tests/test_check_environment.py    the new test, and an end date in the shared test data
docs/runbooks/environment-bring-up.md         what warns, and how to renew
```

## Risks

- **No deployment in the last 14 days means no warning from the check.** @marvinbuss accepted this (Q2); the
  reminder for 25 January 2027 covers it.
- **A renewal without a deployment stays green.** @marvinbuss accepted this (Q1); the runbook warns about it.
- **The real answer of Entra for `int` wasn't seen.** The fields come from Microsoft's documentation. If
  they were missing, the check would fail and not pass silently.
