# Research: Strong consistency for the data store account

Sources: this repository, `azure-cosmos` 4.17.1, the `azurerm` provider 5.15.0
(locked version) and Microsoft Learn. Nothing was observed on Azure.

## R1: Set the account to Strong

- **Decision**: `consistency_level = "Strong"` in the data store module, as a
  fixed value ([decision](https://github.com/PerfectThymeTech/allegro/issues/340#issuecomment-8081960359)).
- **Rationale**: A request can only relax the account's level. The account has one
  region, so Strong adds no cross-region write delay.
- **Rejected**: Relaxing the readers, because publication and admission would need
  new proof. A module input for the level, because nobody needs a weaker account
  and it could bring the bug back.

## R2: Cost

- Strong reads use two replicas and cost
  [twice the request units](https://learn.microsoft.com/azure/cosmos-db/consistency-levels#consistency-levels-and-throughput)
  of session reads. Writes cost the same.
- The readers that already ask for Strong expect this cost. Newly affected are
  the recording-audit reads, the evaluation-storage reads and the reads that name
  no level, such as text history, the stalled-deletion check and the configuration
  and evaluation lists. Evaluation storage is off, so its reads cost nothing yet.

## R3: Changing an existing account

- The provider updates `consistency_policy` in place: the
  [schema](https://github.com/hashicorp/terraform-provider-azurerm/blob/v5.15.0/internal/services/cosmos/cosmosdb_account_resource.go#L337)
  doesn't force a replacement, and the update code handles the change.
- Applications must
  [restart](https://learn.microsoft.com/azure/cosmos-db/consistency-levels#configure-the-default-consistency-level),
  because the client reads the account's level at startup.

## R4: The recording-audit and evaluation readers

- **Decision**: Ask for Strong in the recording-audit `_read`
  ([Q1](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083331948), asked again as Q7)
  and in both evaluation-storage reads (#352).
- **Rationale**: `azure-cosmos` keeps session tokens only when the client's level is
  Session. On a Strong account, a session read could miss the application's own
  last write.
- **Rejected**: Keeping Session and documenting the lost guarantee. Omitting the
  header, because the test double could then no longer check the level.
- **Evaluation storage**: #119 chose session reads while the account used Session.
  Its audit comparison runs only after a duplicate write, so a read that misses the
  existing record would turn a harmless repeat into an error. Its research stays
  as that feature's record.

## R5: The Terraform test

- **Decision**: One plan-time run in the module's existing test file with the mocked
  provider. In a scratch copy it failed on `Session` (10 passed, 1 failed) and
  passed on `Strong` (11 passed).
- **Rejected**: A Python test that parses Terraform and the adapters. It would
  add a parser to protect one fixed value.
