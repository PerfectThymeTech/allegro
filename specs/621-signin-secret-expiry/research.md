# Decisions

The change was tried in a copy outside this branch. No code changed on the branch.

## Where the end date comes from

- **Decision**: `passwordCredentials` of the app registration, through Microsoft Graph.
- **Rationale**: Entra decides when a secret stops working. The check already reads this registration, and the
  deployment identity already has `Application.Read.All`. Graph returns the end date in UTC and
  [never the secret](https://learn.microsoft.com/en-us/graph/api/resources/passwordcredential?view=graph-rest-1.0).
- **Alternatives**: set an expiry date in the vault with Terraform. Someone would have to type the date in at
  every renewal, and a wrong date would again stay green.

## Which secret counts

- **Decision**: the one that ends last (Q1, @marvinbuss).
- **Note**: all secrets of the registration count, whatever their name, because the runbook also allows
  creating one in the directory. The identity script looks only at the name it uses itself.

## Extend `secrets-present` or add a check

- **Decision**: extend it.
- **Rationale**: its rule already is that secrets are not older than their validity. The list of checks and the
  shape of the result stay the same.
- **Alternatives**: a check of its own. It would add a name to the result for the same rule.

## When the end date can't be read

- **Decision**: fail with one message for all causes: no access, no secret, no date or a malformed date. One
  secret without a readable date is enough to fail.
- **Rationale**: the next step is the same for all of them, to look at the registration in Entra. A check that
  skips what it can't read is the fault this issue is about.

## The limit

- **Decision**: a constant of 14 days. Exactly 14 days fails.
- **Rationale**: the identity script creates a new secret unless its own has more than 14 days left. With the
  same limit, the script can always help when the check fails because a secret ends.

## Observed

- With today's code, the 9 cases of the new test that must fail don't: the check passes. The 4 others pass.
- With the change, all 221 tests of the file pass, and so do the 358 tests of the rollout report, the Terraform
  delivery and the settings contract.
