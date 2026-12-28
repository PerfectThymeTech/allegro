# Research: Drafts in the live console

Read on `main` at `a31f5e0`.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| A second partition class with the same questions as `SyntheticPartition` | The repository, service and recovery stay one code, and their tests run on both | A second repository; flags inside `SyntheticPartition`, which must stay disposable |
| Only the draft builder uses the guarded writer | Runtime, history, direct request and default prompts keep their code. A draft publish is still conditional on the live pointer | The guarded writer for everyone, which changes the live path also without drafts |
| Repair the marker when it is read | Works for the first start, a direct publish, an older console and a pause of the setting, without a command | A step at the start, which misses a later direct publish; teaching every writer the marker |
| Queries for overlaps, open drafts, history and receipts | They are right after a restart and with a second console | An index in memory that is loaded at the start |
| `expires` is stored and renewed with each content change | FR-006. One field decides, and `ttl` follows it | `created` plus lifetime, which ends a draft that is still worked on |
| The owner's marker lives as long as the draft, plus 900 seconds | It is part of the version of a view. If it ends first, an open page gets a false conflict | Leaving it out of the version, which would let an old empty page bring a draft back |
| The key comes from the signing key of the console, with HMAC and its own label | A restart changes nothing, and there is no new secret. The derived key can't be used to sign permits | A new secret; a random key in the container |
| No limit for waiting receipts in the live console | They are stored and expire. A limit would stop every editor while the audit store is slow | The limit of 24 of the test host |
| A live event guard that asks for the editor role only for drafts | Testers use Overview and Quality in the real console; Test Lab needs the editor role as well | The guard of the test host, which disconnects them |
| `data_store.drafts_enabled` beside `notifications_enabled` | Same form, same place. It sets one app setting and no resource | A free text value |

## Findings

**A version published from a draft has no publisher's name.** A direct publish stores the name with the version, a
draft publish only the ID. That stays (Q20): the documents say that the name is deleted with the draft.

**The runtime needs no change.** It asks the console for the version that the permit names. In the test host this
route also knows the frozen copies. The live composition doesn't pass them yet, neither there nor to the gateway
for tools or the check of the tested version. Without them a test of a draft couldn't start or use its tools.

**The older queries skip draft items already.** `REVISIONS_QUERY` asks for a `graphHash` at the top level. A
draft has none, and a copy keeps its content nested.

**Receipts stay as long as their audit record.** The history of a draft is read from them. They have IDs, times
and codes, never content or a name.

**[#416](https://github.com/PerfectThymeTech/allegro/issues/416) is fixed** (#452): a page can only publish the
draft that it shows. #298 asked for this first.

## Open points of #298

"One person" means: while only one person uses `int`, as today. A review that is due stays open in #298.

| Point | After this change |
| --- | --- |
| Identity and roles | Settled in the design: the roles of the sign-in, no new privilege, testers get no draft, and the runtime gets only the copy of a test. A removed role counts until the sign-in ends (Q4), which doesn't matter for one person. **Security review due** |
| Lifetime, deletion, backups | Settled: 30 days after the last change the item is deleted with its stamps and name. Backups keep it for up to 7 days. **Privacy review due** |
| Every editor reads colleagues' drafts, with the name (#154) | Decided as in the test host (Q1). There is no colleague while one person uses it. **Privacy review due** |
| Release note, publishing from the card (#166) | Implemented on both partitions, and #416 is fixed. **Independent security and privacy decisions on both are due against the exact revision before first activation or any affected live operation, whichever comes first** |
| Tests of a draft with frozen copies (#347) | Settled: the runtime reads only the copy named in the permit. It ends after 900 seconds, or a day for a run. Part of the security review |
| Approval by a second person (#355) | Doesn't matter: it is off, and the console refuses to start with it |
| Notifications (#146) | Settled: publishing a draft notifies as a direct publish, where notifications are on |
| Atomic updates across all writers | Settled: one transaction with ETags, and the marker is repaired. Tested with the direct request and the default prompts |
| Mixed versions and rollback | Settled: an older console ignores the items and the setting, and the marker is repaired afterwards. One replica runs |
| Cost, capacity, monitoring | Limits on every query and item. For one person the amount is negligible. The recovery logs fixed codes; no alert on them is set up. **Platform review due** |
| Same behavior while off, and rollback | Settled with tests (FR-002, SC-007) |
| 300 ms for a read or a count, p95 | Can't be measured without the real store. For one person a slower page loses nothing. **Measure in the first environment** |
| Conflict handling | Settled with tests on both partitions (FR-008) |
| No content in logs | Settled with tests (FR-011) |
| Approval of the exact release and environment | Stays with the maintainer. This change deploys nothing |
| Refusals in the last second before expiry | Stays as it is. With 30 days from the last change it is very rare, and unsaved edits stay in the page |
| The owner's marker must outlive the draft | Settled: lifetime plus 900 seconds, with a test that an old empty page can't bring a draft back |

Nothing is left to clarify.
