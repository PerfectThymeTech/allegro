# Research: Switch conversation records on, with a way back

## R1: Where to split

- **Decision**: the new value feeds the input `records_enabled` of the modules `data-store` and `monitoring`. The old value feeds only the runtime's setting.
- **Rationale**: both modules already hang everything protected on that input. Tried on 2026-12-28 on a copy, with Terraform 1.17.2 and mocked providers:

  | Step | Result |
  | --- | --- |
  | Apply with both values on | Works |
  | Then recording off | 0 to add, 1 to change, 0 to destroy. The only change is `CALLER_RECORDS_ENABLED` of the runtime app, from `true` to `false` |
  | Then recording on again | Works |
  | Then the storage value off | Refused: "Instance cannot be destroyed" |
  | Recording without storage | Refused by the validation |

- **Alternatives considered**: one value with three states (off, storage, on) would change the type of an existing value. Removing the protection would let a mistake delete data.

## R2: How a test can prove the way back

- **Decision**: `composition.tftest.hcl` applies with both values on, in a state of its own (`state_key`), and then plans with recording off and with recording on again. Assertions check that the setting changes, that the storage is still bound and that the environment manifest stays the same.
- **Rationale**: Terraform's tests can't read the counts of a plan. But a plan that would remove a protected object fails, and no other object depends on either value. The counts are read once from the output of `-verbose` and logged as evidence.
- **Needs**: about ten mocked resources with IDs of the right form, because the provider refuses made-up ones on an apply. The runs that exist today still pass with them.
- **Alternatives considered**: a Python test that runs Terraform and reads its JSON. It would need the prepared binary and an initialized root in a job that has neither.

## R3: Where to refuse other environments

- **Decision**: in the test of the checked-in files and in the check after a deployment, for both values (Q2). Not in Terraform.
- **Rationale**: the issue decided on one validation, and only checked-in files are deployed, so the test before the merge covers them all.
- **Alternatives considered**: a second validation, as for `management_shell`. It would have to go again before real callers, and it adds nothing to the test.

## R4: The oldest image to go back to

- **Decision**: `193448c` (#410), which added the waiting times to the records.
- **Rationale**: a runtime from before it refuses fields that it doesn't know and answers 503 for such records. Since then no commit changed the code that reads or writes records, waiting times or text history. `conversation.py` changed, but only for start permits, which aren't stored in records.
- **Applies to**: the commit of the runtime image. The image that `int` uses today contains it.
- **Alternatives considered**: the commit that introduced the records. Its runtime can't read records with waiting times.

## R5: Reviews and latency

- **Decision**: as in the spec's [changed commitments](spec.md#changed-commitments) (Q1, Q3).
- **Rationale**: constitution X asks for the deferred independent review before the first activation, with the owner's decision recorded against the revision. It doesn't say that a person has to do the review.
- **Alternatives considered**: both reviews by another person before `int`. Q1 decided against it, because one person tests there with made-up data.
