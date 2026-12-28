# Implementation Plan: Console v2 · Drafts in the live console

**Branch**: `copilot/feature-console-v2-drafts` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

The draft code is finished and stays. It gets a second partition that reads and writes the real container
`configuration`, a small builder for the live composition, and one setting. The existing draft tests run
against both partitions, except those of parts that only the test host has.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy, destructive", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because unpublished content and names are stored durably, the server decides who may change them, and publishing goes through a new writer. It adds no container, role, account, dependency or page. It is off by default, and removing the setting ends it.

Checks: the existing draft tests on both partitions, and new tests only for what the real container does differently, all listed in [quickstart.md](quickstart.md); then `ci.py check`, `terraform test`, one keyboard journey in the browser with the live builder and partition, and the required CI jobs.

Impact: on merge nothing changes for anyone, because no environment has the setting. The disposable test host changes in two points: the lifetime counts from the last change, and the history names who published a draft.

Rollout: only the management app and one optional Terraform value. Switching drafts on is a separate change after the reviews below: set `drafts_enabled`, review the new fingerprint, deploy. Callers, the runtime and the backend aren't touched.

Success and failure checks: tests prove that without the setting no draft item is written and the fingerprint is the one of today, that a publish changes the live version and ends the draft in one transaction or changes neither, that of two writers one succeeds, that a stop at any point loses no draft and no audit record, and that nobody but the owner can change, test or publish a draft.

Recovery: remove the setting, restore the reviewed fingerprint from before and restart. Saving then publishes at once as today, and stored drafts stay unused until they expire. Published versions stay valid, because they are ordinary revisions. The recovery of audit records stops too: a record that still waits after an interruption is delivered when drafts are on again, if its retention hasn't ended by then. The runbook therefore says to remove the setting only when the log reports no waiting record. An older console ignores the draft items. Nothing stored has to be changed or deleted.

## Technical Context

Python 3.15, FastAPI, Pydantic, Reflex and the async Azure Cosmos SDK, all in use already. Tests use pytest,
in-memory containers and Playwright. Application code is only in `code/management`, plus one optional value in
`code/infra/terraform/app_environment`. The account uses strong consistency. The container has the partition
key `/organizationId`, expiry only on items, and the default index over all fields.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app, container and identity. One optional Terraform value, no new resource.
- **II**: the server decides about owner, version and expiry on every request. Logs, metrics and audit
  records have codes and IDs only.
- **III**: the documents and the diagram change with the code.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are
  marked so. Implementation waits for approval.
- **XVI**: repository, service, pages and recovery are reused. No second repository and no migration.
- **XVII**: finished pages and texts, unchanged, checked with axe and the keyboard.
- **XVIII**: no agent, judge or fixed rule for a model changes.

## Design

### A partition on the real container

`adapters/draft_partition.py` has `DraftPartition`. It wraps the container `configuration` and answers the
same questions as `SyntheticPartition`, so `DraftRepository`, `DraftReader`, `DraftRecovery` and
`GuardedConfigurationRepository` work with either. What reads the memory of `SyntheticPartition` directly
today becomes an async method of both:

| Question | In memory | On the container |
| --- | --- | --- |
| Which items do colleagues' drafts change? | scan with a limit | one query for owner, stamps and expiry, never content; at most 100 drafts and 1 second |
| Which drafts are open? | scan with a limit | one query, at most 100; more counts as a failed read |
| What happened to this draft? | scan, in the order of writing | one query by draft, newest first, one more than the 1000 that a page can ask for |
| Is this draft still there? | look into the memory | one read by ID |
| Which audit records are still to deliver, and how many? | index in memory | one query for receipts that aren't acknowledged |
| When and by whom was this version published? | look into the memory | one read by ID, with the same checks and never the configuration |
| Key for the versions of a view | random at each start | derived with HMAC from the console's signing key and a fixed label |

- Every query stays in the partition `default`, has a limit and gives up after 5 seconds, or 1 second for
  the overlaps. If the overlaps fail, `DraftService.review` leaves out the hint, as today. Saving never asks
  for them.
- The service adds fields of its own to every item (`_rid`, `_self`, `_attachments`, `_ts`). The marker, the
  drafts, the receipts and the copies are checked for exactly the fields they should have, so `DraftPartition` removes these
  from all it reads, except `_etag`. The checks don't change.
- The recovery takes at most 24 receipts in a pass and goes on behind the last one in the next pass, so
  a damaged receipt can't hold up the others.
- The limit of 24 waiting receipts for the whole host stays only in the test host. In the live console the
  receipts are stored, so a slow audit store must not stop all editors from saving.
- The names and rules of the stored items are in [data-model.md](data-model.md).

### Who writes with what

Everything live keeps the plain `CosmosConfigurationRepository`: runtime, gateway, history, the start, the
direct request and the default prompts. Only the draft builder gets a `GuardedConfigurationRepository` on
`DraftPartition`.

- **Publishing** is one transaction: new revision, live pointer, marker, and the end of the draft with its
  receipt. It needs the ETags of the live pointer, the marker and the draft that were read.
- **A direct publish** doesn't know the marker. It changes the live pointer, so a draft publish that read
  before it is refused. An open draft keeps the ETag it started from, so its owner gets the known message.
- **A save that crosses a direct publish** can still succeed, because it depends on the marker and not on the live
  pointer. The result is the same as with the save just before the publish: the draft is stored on the older
  version, callers get nothing of it, and the next step gives the known message.
- **The marker** can be missing or behind: at the first start, after such a publish, or after a time without
  the setting. The guarded reader then sets it to the live version with a conditional write and reads again, at most
  three times, and then answers with the known conflict. The test host keeps its strict check.
- **Two editors who save at the same instant** both renew the marker, and one of them can get the message for
  a conflict and saves again. The test host behaves the same.

### Expiry from the last change

`expires` becomes the truth. Each change of the content sets it to now plus the lifetime: save, discard a part,
update, load. A request for approval doesn't. Reads refuse a draft past `expires`, also if the store still
returns it. In the live console the lifetime is 2 592 000 seconds. Both hosts use the same rule.

Today a loaded draft carries only `created`, and the check before testing, checking and publishing adds the
lifetime to it. A draft that was renewed on day 29 would end on day 30. So the loaded draft carries `expires`,
and every check of the deadline uses it. The store counts whole seconds, so `ttl` gets one second more, and the
read decides the exact end.

The owner's marker must live as long as the draft. Today it ends after 900 seconds, and in a real container
that would turn an open page into a false conflict. It gets the lifetime plus 900 seconds, renewed with each
write. After that no old page can still be valid, so an old empty page can't bring a draft back.

### The live builder

`compose_live_drafts` stands beside `compose_synthetic_drafts`, whose check that keeps the test host separate
doesn't change. It builds, from what the live composition already has:

- `DraftAccess` with the roles of the sign-in. The environment reference of the request separates
  environments.
- `DraftRepository`, `DraftService` with the real audit container and the notifications of the environment,
  and the routes `/draft/v1`.
- `DraftCopies` for the test sessions, Quality and **Run this case**. The route from which the runtime reads
  a named version, the check of the tested version and the gateway for tools get them too, so that a test
  of a draft works to the end.
- `DraftRecovery`, started and stopped by `ManagedStartup` like the other tasks.
- An event guard for pages. The guard of the test host refuses everyone but editors. In the real console
  testers use the same pages, so the live guard keeps the normal sign-in check and asks for the editor role
  only for drafts. Refusing a draft doesn't close the connection of someone who is signed in.

With the setting the pages get this guard, and with it their existing draft mode. Without it nothing of this is
built.

**Setting**: `CALLER_DRAFT_STORAGE` works like `CALLER_NOTIFICATION_STORAGE`, see
[the contract](contracts/live-drafts.md). Approval (#355) and the quality gate (#465) still stop the start.

**Name in the history**: a direct publish stores who published. A draft publish doesn't hand the name over, so
switching drafts on would lose it. `DraftRepository.publish` passes the author's name.

## Page

```mermaid
flowchart LR
    E[Editor] -->|save, discard, publish| S[Draft service<br/>owner and version checked]
    C[Colleague] -->|read only| S
    S --> G[Guarded writer]
    G --> P[DraftPartition<br/>limits and time limits]
    subgraph K["configuration, partition default"]
        D[(Draft, owner marker,<br/>receipts, test copies)]
        L[(Live pointer, marker,<br/>revisions)]
    end
    P -->|one transaction,<br/>ETags checked| D
    P --> L
    O[Direct request,<br/>default prompts] -->|as today| L
    R[Runtime] -->|live version, or the<br/>copy of a test| M[Read routes]
    M --> L
    M --> D
    V[Recovery task] -->|receipts to deliver| P
    V --> A[(configuration-audit)]
```

Flow: Change a prompt in Studio → save it as a draft → test it in Test Lab with the draft picked → run Quality → **Review and publish** with a note → the new version is live and the draft is gone. In a conflict the known message appears, the edits stay, and the editor updates the draft and goes on.

Layout: No change. The pages show what they already show in the test host.

Reading order: No change. The order of the finished pages stays, and no element is added.

Accessible use: No new control or text. The journey runs with the keyboard alone, with the live builder and partition behind the pages, and checks them with axe in both themes.

Diagram: The flow above, from the people over the draft service and the guarded writer to the two groups of items in one partition. It shows why a publish can be one transaction, which writers stay as they are, and what the runtime reads.

Diagram index: The flow goes into a new section "Drafts in the live console" in `docs/architecture.md`, before "Test of a draft", and `docs/configuration-guide.md` and `docs/security.md` link to it. The repository has no separate index for product diagrams.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| The Cosmos stand-in behaves differently from the service | It checks ETags, transactions, conflicts, expiry on the item and the exact queries. The queries use only plain filters, `TOP` and one sort. The first environment is tested before editors use it |
| A reader takes a draft for a version | The list of revisions asks for `graphHash` at the top level, which no draft item has. A test puts every kind of draft item beside revisions and asks each reader |
| A publish that isn't one step | All parts are in one batch. Tests stop it before and after the commit, and with a lost answer |
| A new console version has stricter checks, and an older draft fails them | As in the test host, the draft is then unavailable and its owner can't save. With 30 days this matters more, so the runbook says how a maintainer deletes this one item |
| Testers are locked out of the console by the draft guard | The live guard, with a test of a tester's way through Overview, Test Lab and Quality |
| Names and unpublished prompts are kept too long | Expiry on each item, checked again on every read. Backups keep them for up to 7 more days |
| Someone switches drafts on too early | No environment sets it, the fingerprint needs a new review, and the guide names the open reviews first |

**Deferral, asked with the approval**: the independent security, privacy and platform reviews of drafts in the
real console, to [#298](https://github.com/PerfectThymeTech/allegro/issues/298), which @marvinbuss owns. He
names the reviewers; owning the issue isn't reviewing it. Until they are recorded there, nobody sets
`CALLER_DRAFT_STORAGE` in an environment. Reviews of the pull request aren't deferred. How each open point of
#298 stands after this change is in [research.md](research.md).

**Why it is inactive everywhere**: the setting is missing in every environment, and Terraform sets it only for
`drafts_enabled = true`. Without it no draft route, task, guard or query exists.

## Project Structure

```text
code/management/management_app/
├── adapters/draft_partition.py            new: the partition on the real container
├── adapters/configuration_repository.py   shared questions, marker repair in the live variant
├── adapters/draft_repository.py, adapters/draft_reader.py     async questions, expiry, owner marker, name
├── services/drafts.py, services/draft_review.py, services/draft_recovery.py   await them, accept both
├── composition.py                         live builder and wiring
├── reflex_security.py, security.py        live guard and authority
└── settings.py, live.py                   the setting
code/management/tests/                     both partitions, the live composition, one journey
code/infra/terraform/app_environment/      drafts_enabled
docs/                                      architecture, configuration-guide, security, testing,
                                           management-frontend, conversation-endpoints, runbooks
```

**Size**: five tasks, so one pull request and no split.

## Complexity Tracking

No violation to justify.
