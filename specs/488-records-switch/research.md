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

- **Decision**: a new test file, `records.tftest.hcl`, plans the four combinations. It then applies with both values on, in a state of its own (`state_key`), plans with recording off, applies that and plans with recording on again. A test in `code/tools/tests/test_validate_environment.py` reads the actions of these plans, as the tests of the evaluation storage in that file do.
- **Rationale**: Terraform's tests can't read the actions of a plan themselves, but their output with `-json -verbose` holds them. Tried on 2026-12-28 with the file of `int`:

  | Plan | Managed objects | Changes |
  | --- | --- | --- |
  | Both missing | 57 | none of the records |
  | Storage only | 62 | exactly five more: container, procedure, role, assignment, alert |
  | Both on | 62 | as with storage only, except for the settings of the runtime app |
  | Recording off after an apply | 62 | 1 update, the runtime app; the outputs stay the same |
  | Recording on again | 62 | 1 update, the runtime app |

- **Needs**: the mocked resources of `evaluation.tftest.hcl` and one for the role, because the provider refuses made-up IDs on an apply. `evaluation.tftest.hcl` needs the mocked role too: it reads the file of `int` and applies it, so it would fail as soon as `int` has the storage. With it, all Terraform tests passed with both values on in that file.
- **Alternatives considered**: assertions in `composition.tftest.hcl` only. They show that the storage is still bound, but not that nothing else changes. Taking the storage value back can't be an automated case, because `expect_failures` doesn't cover `prevent_destroy`. `test_cosmos_contract.py` guards the protection in the source instead.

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
