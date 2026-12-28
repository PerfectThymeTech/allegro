# Research: Let the console use the evaluation storage

Read on this branch with `main` merged.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| The switch is a key of the existing `evaluation` object | The issue decides it. Without the storage there is nothing to switch on | A separate value that could be set without storage |
| Grants of Cosmos DB through `data_roles` | One grant for each container exists there for all other data, also for notifications | A grant on the account or the database |
| `Storage Blob Data Contributor` on one container | The issue decides it. The console writes, reads and deletes clips | A role of our own as for recordings, which splits writing and reading between two applications |
| The scope of the Blob grant is written as `<account id>/blobServices/default/containers/evaluation` | A test with mocked providers can check the whole scope | A new output of the storage module |
| Expiry as the default of the container, only while switched on | Every record gets it, also one that is stored already. No code for deleting | An expiry on each record, or a clean-up job |
| `ttl: -1` on the counter | A record's own value goes before the default of its container | A container of its own for the counter |
| The four grants are named in the delivery check | Otherwise the pipeline refuses to switch off | Switching off by hand, which bypasses Terraform; `destroy`, which removes the whole environment |

## Findings

**The pipeline refuses to switch off today.** `plan_changes` raises `terraform_destructive_plan_blocked` for each
deletion outside a destroy plan. It knows two exceptions, and none covers a grant. The issue doesn't mention
this, but its criterion "the setting and the access go" needs it. Removing a grant deletes no data, and setting
the value again brings it back.

**Only the counter has to stay.** `evaluation-records` holds runs, tries, answers, messages, results and the
counter. All but the counter belong to one run or one try.

**An older console can't read the marked counter.** The model of the counter refuses fields that it doesn't
know. The new one accepts a counter with and without the mark. So a console from before this change can show
runs but not start one.

**Audit records can come back.** Before each change of a dataset, judge or caller, the console writes the audit
record of the previous change again if it is missing. After 30 days that is an expired one. Q2 keeps this.

**The 30 days start at the last write of each record.** Conversations and results are written before the last
change of their run, so they can go shortly before the run does.

**The expiry works only while it is on.** Without a default on the container, Cosmos DB doesn't delete what is
overdue. It does once the switch is on again.

**A test with mocked providers can't show a replacement.** The provider isn't asked. Its documentation doesn't
say that a new default expiry replaces the container.

**Not checked here**: a deployment to Azure, and how long new grants need there. This pull request deploys
nothing.

Nothing is left to clarify.
