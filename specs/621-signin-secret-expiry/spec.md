# Feature Specification: The deployment check warns before the console's sign-in secret expires

**Issue**: #621

```sdd-scope
{
  "repair": true,
  "expected": "The check after a deployment fails when the console's sign-in secret has 14 days or fewer left, and passes when it has more.",
  "source": {
    "kind": "contract",
    "revision": "f1ae2a1c6765606dd8ca6548493537f0fb06690c",
    "reference": "specs/004-int-environment-setup/contracts/tooling-and-workflows.md#L84",
    "authority": "Contract of the environment check. Its secrets-present row says that the vault secrets are not older than their validity. The check looks for an expiry date in the vault, where none is ever set, so it cannot see an expired sign-in secret."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "People who deploy see a failed check where it was green before."},
    "intentChanged": {"value": "yes", "fact": "The contract asks only that a secret is not older than its validity. The check now fails 14 days before the end."},
    "interaction": {"value": "no", "fact": "No page of the console changes."},
    "interface": {"value": "no", "fact": "The command, its options and the shape of its result stay the same."},
    "data": {"value": "no", "fact": "The check only reads and stores nothing."},
    "access": {"value": "no", "fact": "The deployment identity already reads this app registration with the permission it has."},
    "security": {"value": "no", "fact": "No permission, secret or trust boundary changes. Entra never returns the value of a secret, only its dates and name."},
    "privacy": {"value": "no", "fact": "No personal data is read or reported."},
    "breaking": {"value": "no", "fact": "Settings and commands stay valid. Only a secret that is about to expire changes the result."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or renewed."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous check."}
  }
}
```

**Feature Branch**: `copilot/fix-sign-in-secret-expiration`

**Created**: 2026-12-30

**Restores**: the `secrets-present` rule in the
[tooling contract](../004-int-environment-setup/contracts/tooling-and-workflows.md) of
`specs/004-int-environment-setup`, which serves its FR-028 and FR-041, and adds the 14 days

**Status**: Draft

**Input**: "The console's sign-in secret probably expires on 6 February, and nothing warns"

## What was observed

- The identity script makes the sign-in secret valid for 89 days. When it expires,
  nobody can sign in to the console.
- The deployment check looks for an expiry date in the vault. The deployment never
  sets one there, so the check stays green even after the secret has expired.
- The real end date is in Entra, in the app registration that the check already reads.
- The GitHub secret was last changed on 9 November, so the end is probably 6 February
  2027. This date is calculated and not confirmed in Entra.

## Clarifications

### Session 2026-12-30

- Q: Which sign-in secret must have more than 14 days left when Entra holds several? → A: The one
  that ends last. The runbook says in one sentence that a renewal is finished only after the
  deployment. (Q1, covers FR-003 and FR-006; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/635#issuecomment-8225391904))
- Q: Is it enough that the check warns only when somebody deploys? → A: Yes, for now. The runbook
  names both the check at a deployment and the reminder that the person sets. (Q2, covers
  FR-006; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/635#issuecomment-8225391904))

## User Scenarios & Testing *(mandatory)*

Acceptance scenarios: scenarios 1 to 3 of User Story 1 are the new cases for the changed intent.

### User Story 1 - Learn in time that the secret must be renewed (Priority: P1)

A person who deploys sees that the check fails because the sign-in secret ends soon,
while everybody can still sign in.

**Why this priority**: An expired secret locks every user out of the console.

**Independent Test**: Run the check against a registration whose secret ends in 10 days,
and against one whose secret ends in 30 days.

**Acceptance Scenarios**:

1. **Given** the secret ends in 10 days, **When** the check runs, **Then** it fails and
   says when the secret ends.
2. **Given** the secret ends in 30 days, **When** the check runs, **Then** it passes, also when
   an older secret ends sooner.
3. **Given** the secret ends in exactly 14 days, **When** the check runs, **Then** it fails.
4. **Given** the secret has already ended, **When** the check runs, **Then** it fails.
5. **Given** the check failed for this reason, **When** the person opens the runbook,
   **Then** it says how to renew the secret.

### Edge Cases

- **Several secrets**: a renewal leaves the old secret in the registration next to the new
  one. The one that ends last counts (FR-003).
- **Half-finished renewal**: a new secret exists in Entra, but no deployment has brought it to
  the console. The check passes, while the console still uses the old one. The runbook warns
  about this (FR-006).
- **No secret, or one without a readable end date**: the check fails.
- **The registration can't be read**: the check fails and says so, instead of passing.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Early failure**: The deployment check MUST fail when the console's sign-in secret
  has 14 days or fewer left, and MUST pass this point when it has more. The end date MUST
  come from the app registration in Entra.
- **FR-002 No silent pass**: The check MUST fail when the registration can't be read, holds no
  secret, or gives no readable end date.
- **FR-003 Which secret counts**: When the registration holds several secrets, the check MUST
  judge the one that ends last.
- **FR-004 Message**: A failure MUST say that the sign-in secret is the cause and, when known,
  when it ends. It MUST NOT show any part of the secret.
- **FR-005 Existing checks**: The checks for a missing or disabled secret in the vault and for
  the sign-in address MUST keep working as they do today.
- **FR-006 Documentation**: The runbook MUST name the 14 days and the two things that warn: the
  check at a deployment, and the reminder that the person who renews sets. It MUST give the
  steps of a renewal, including what happens to the old secret, and say in one sentence that
  a renewal is finished only after the deployment.

### Visual design

Visual decision: nothing visible changes in the console.

Diagram decision: not required

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A test with an end date in 10 days fails, and one with 30 days passes.
- **SC-002**: Every deployment in the last 14 days of the secret that ends last reports it.
- **SC-003**: The existing tests of the deployment check still pass.

## Assumptions

- The 14 days match the identity script, which creates a new secret only in the last 14 days.
  So a failing check can always be fixed right away.
- The deployment identity needs no new permission.
- The end date is no secret, so the message may show it.

**Out of scope**:

- The renewal itself. A person does it in the last week of January 2027. Merging this change
  closes the issue but doesn't renew the secret.
- Renewing automatically, and setting an expiry date in the vault.
- The permit signing key, which has no fixed end.
- A run without a deployment. It isn't wanted for now: `int` has one maintainer, who has a
  reminder for 25 January 2027, and a daily run would need its own access to Azure and Entra (Q2).
