# Runtime Configuration Updates

## Scope and Ownership

US4's local snapshot, refresh and revision-pinning components are implemented. They do not
enable live calling, give runtime direct access to management's Cosmos containers, qualify
real persistence or clear the existing full-suite failures. See [local US4 evidence](../acceptance/us4.md)
and [live environment status](../acceptance/live-environment.md). T043 media, T097 live metric
delivery and T099 environment qualification remain open. No deployment/authentication occurred.

Management owns immutable configuration revisions, the active pointer, permission authority
and publication audit. Runtime retrieves snapshots only through authenticated management HTTP.
Ordinary configuration cache entries never authorize a capability attempt. Both services
remain independently packaged; no shared database or runtime import of management code exists.

```mermaid
sequenceDiagram
    participant Manager as Authorized manager
    participant Management as Management publication service
    participant Store as Management-owned configuration partition
    participant Cache as Runtime ordinary revision cache
    participant New as New call
    participant Old as Existing pinned call
    participant Gateway as Current capability gateway
    Manager->>Management: Save graph with current manager If-Match
    Management->>Store: Atomic revision, active pointer and unchanged blocks under a new ETag
    Store-->>Management: Commit or conditional conflict
    Management-->>Manager: New immutable revision or safe rejection
    Cache->>Management: Runtime identity GET with prior active ETag
    Management-->>Cache: Complete verified revision or authenticated 304
    Cache->>Cache: Validate schema, hash, references and monotonic identity
    New->>Cache: Pin current complete revision at admission
    Cache-->>New: Immutable revision and lifecycle instance
    Old->>Old: Keep original revision across SDK handovers
    Old->>Gateway: Pinned grant and current action attempt
    Gateway->>Store: Fresh authority-ordered admission
    Store-->>Gateway: Current allow, or denial by the published revision or a block
    Gateway-->>Old: Public allowlisted result or safe unavailable/denied outcome
```

## Snapshot API

The explicitly composed router provides `GET /v1/runtime/configuration`. Default management
startup does **not** mount it. Supply the management-owned repository, an actual runtime service
identity implementation and metadata-only telemetry. The existing identity boundary requires
the correct tenant/issuer/signature/time/audience, application identity and reviewed runtime
role/client, not a manager session, browser/model assertion or synthetic test header.

Authentication occurs before request-body/condition checks and private repository reads. Query
parameters and GET bodies are rejected. `If-None-Match` is restricted to one bounded, quoted
strong ETag; wildcard, weak/list or duplicate header forms are not part of this local contract.
This is not a general public caching interface.

| Result | Contract |
|--------|----------|
| 200 | Complete verified immutable revision: ID, organization `default`, schema version, number/time/creator, graph hash and all graph collections |
| 304 | No body, only after authentication and a fresh successful read/verification of the current pointer/revision with matching ETag |
| 401/403 | Safe identity failure before storage; no-store problem response |
| 422 | Unsupported body/query/condition without input reflection or storage read |
| 503 | Missing or malformed revision/pointer/hash/schema or unavailable storage; never stale 304 |
| 504 | Bounded operation deadline, not a fresh budget for each step |

Successful 200/304 responses carry `ETag`, `Cache-Control: private, no-cache`,
`Vary: Authorization` and a sanitized correlation ID. Errors use `application/problem+json`,
fixed codes and `Cache-Control: no-store`. Revision prompts, credentials and dependency
exceptions are not recorded in events/spans. An authorized response contains declarative
configuration, not caller conversation or executable SDK objects.

## Runtime Validation and Refresh

`RevisionSnapshot` stores canonical detached bytes behind a frozen value; it preserves revision
ID/number/hash/schema/ETag and hides content from its representation. Strict envelope/agent/
community/relationship/public-read-only catalog shapes, metadata and assignment/connection
references are checked, along with the canonical SHA-256 graph hash and 512 KiB bound.
A consistently recomputed hash does not legalize unknown tool fields, write classification or
unresolved grants. Management's publication validator and independent capability review remain
authoritative; runtime shape/reference checking is not a replacement for those reviews.

The hash uses UTF-8 JSON, sorted keys, compact separators, non-ASCII preserved and non-finite
numbers rejected, over the six graph fields only. Metadata remains in the full immutable
envelope. `for_runtime()` returns a detached **trusted orchestration graph**, never an agent
prompt. `view_for()` uses the existing community visibility boundary: same-community directory
metadata, Routing's community entries and no foreign prompts/catalogs. Tool execution is still
denied by default in these discovery projections; explicit SDK tools require the separate
trusted binding/reviewed catalog/current-gateway boundary.

`RevisionCache.install` validates a whole candidate before one current-pointer assignment.
Rejected or partial responses leave the last complete snapshot intact. Revision-number
regression, changed content under a reused ID or different identity at the same number is
rejected. A call retains its immutable pin when the current cache pointer advances. There is
no persistent cache or silent file/local-database fallback: a restarted empty cache cannot
admit a new call until it obtains a valid revision.

`ConfigurationClient` accepts an explicitly reviewed fixed HTTPS management origin, exact UUID
audience, injected credential, transport, cache and optional metadata meter. It requests only
`api://<audience>/.default`, requires a current token and uses normal TLS with environment proxy
trust and redirects disabled. No caller/model/response can select a different endpoint or
credential scope. Origins with user-info, path overrides, query/fragment or unsafe characters
are rejected. This constructor is a trusted composition boundary, not a manager-editable URL.

Refresh attempts have one original ten-second budget including lock, credential and HTTP work.
A single lock coalesces due attempts; cadence is 30 seconds from the previous attempt, including
failures. The body is bounded to 512 KiB and duplicate/malformed JSON keys, incompatible
snapshots, wrong ETags and HTTP errors are rejected. An unsolicited 304 without a cached pin or
a mismatched 304 ETag cannot establish configuration. A later valid ordinary revision can be
selected without deployment, while current permission checks remain uncached.

Imports/constructors create no worker or live credential/client discovery. An explicit
`ConfigurationActivation.running()` scope warms the cache, owns the stop/cancel task and cleans
it before telemetry shutdown. The runtime app factory accepts optional activation injection;
default startup constructs none, and unconfigured live mode is rejected **before** entering
that scope. Work must honor async cancellation; noncooperative transports are not qualified.

## Admission, Handovers and Current Authority

`ConfigurationActivation.admit` pins once before conditional metadata creation and builds a
per-call `CallLifecycle` from that same revision. Its returned immutable admission value keeps
both snapshot and lifecycle; later cache updates cannot mutate the graph or stored revision.
Duplicate admission does not return a new owned lifecycle. No valid enabled business community
means decline new admission, not a substitute protected-agent-only call.

Use the same pin's trusted graph to construct community visibility and the fresh-session SDK
handover coordinator. The actual SDK/container-double test preserves the original physical
owner and stored configuration revision after a newer pointer is installed. No live route,
provider protocol, cross-pod socket migration or automatic existing-call refresh is introduced.
Integrated media composition still depends on T043; local admission is not a phone call.

Publication policy now has its own service module, with repository exports retained for
compatibility. The repository still atomically creates the immutable revision, replaces the
active pointer conditional on manager ETag and replaces current authority conditional on its
ETag, in the same `default` partition. Security blocks, policy version and admission sequence
are carried over unchanged. An admission-only authority conflict retries with fresh authority inside the
existing budget; stale manager-pointer conflict returns rejection without overwriting edits.
A failed authority batch does not partially publish a revision or pointer.

Each capability attempt intersects pinned grants with fresh current authority at management.
A save that removes/restricts an assignment or disables a tool/connection stores no block: the
published revision itself denies the next affected action, even though the call keeps its older
revision. A later save can allow the action again for a call whose pin grants it, but it never
expands that pin. Neither 304 responses nor cache
fallback changes this rule. Previously admitted public reads may finish; retries/new attempts
still require current admission. Keep the [capability runbook](capabilities.md) controls.

## Failure and Recovery

On refresh failure, retain only the last complete validated in-memory revision for eligible
new calls. If there is no pin, decline new admission. Keep existing calls pinned; do not replay
their content, switch owners, force a new SDK session using current prompts or broaden grants
to repair an outage. A corrupt dependency result produces a safe fixed category and optional
metadata-only configuration failure metric, not a payload/trace dump.

Investigate safe schema/hash/ETag, revision-order, credential audience/expiry and private
dependency categories. Do not enable public/key storage, alternate feeds, redirects, arbitrary
destinations or stale-permission caching to make a failed refresh pass. A manager corrects an
invalid edit through the normal validated save using current ETag; rejected edits do not advance
the pointer. A failed or stale save preserves unsaved UI work under the existing conflict flow.

This feature adds no draft approval, scheduling, playground, configuration rollback product or
undrain API. A reviewed later save can publish corrected values as a new revision, not mutate
history or revoke already pinned ordinary state. Image/infrastructure rollback is separate and
must preserve active owners and current security revocations. See [scaling](scaling.md).

## Going back to a console without release notes

A console from before release notes refuses a revision that has one. Before you go back:

1. Publish once more with the current console and leave the release note empty.
2. Open **Releases** and check that the live revision shows no note.
3. Go back to the earlier image.

If the live revision still has a note, the earlier console can't read the live configuration, and
neither can the calls that depend on it. Return to the current console, then follow the steps.
Earlier revisions with a note stay in the list. The earlier console can't show their details or
compare with them; the current one can again. Never edit a stored revision to remove its note.

## Going back to a console without origins

A revision that was made from an imported file has an origin, and so has its draft. A console from
before the import can't read a draft or a revision with an origin, nor a draft whose history has an
import. One such draft stops its whole list of drafts. Before you go back:

1. Ask every editor to publish or discard their draft. **Releases** lists all open drafts.
2. Wait until no audit record is pending. The console delivers them every 300 seconds and logs
   `draft.audit` with the reason `pending` or `backlog` while one is waiting.
3. If the live revision shows an origin, for example "From INT, R28", publish once more without
   importing a file.
4. Go back to the earlier image.

Earlier revisions with an origin stay stored, and a later console can read them again. Never edit a
stored revision or draft to remove its origin. If the earlier console already refuses drafts or the
live revision, return to the current console, then follow the steps.

## Drafts in the live console

This applies where [drafts](../configuration-guide.md#draft-storage) are on. They are items of kind `draft-v1`
in partition `default` of the container `configuration`, beside the live version. The console delivers waiting
audit records at its start and every 300 seconds, and logs `draft.audit` events with the signals of the
[table below](#personal-draft-recovery). It never disposes of drafts, so the `teardown_` signals don't occur.

**An editor sees a conflict after a direct update.** Someone published without a draft, for example with the
default prompts command, so the draft is based on an older version. Nothing is lost. The editor selects
**Update draft** on **Releases**, chooses a value where both changed the same field, and publishes. Don't
repair anything in the store.

**One draft can't be used.** It can't be opened, discarded or published, also after a reload. Delete only this
draft. The live version doesn't change, but the editor's changes are gone:

1. Get the approval of the draft's owner and of the environment's maintainer. You need a time-limited grant
   to write data in this container.
2. In partition `default`, find the draft without its content:

   ```sql
   SELECT c.id, c.author, c.expires, c._etag FROM c WHERE c.kind = "draft-v1"
   ```

3. Delete this one item by its ID, with its `_etag` as the `If-Match` condition. If that is refused, the
   editor has changed the draft in the meantime. Ask again before you go on.
4. Let the editor reload the page and save a new draft.

Never delete or change `active`, `draft-publication-v1`, a `draft-command-v1-` item or a revision. Copy no
content into a ticket or a log. If you do nothing, the draft is deleted 30 days after its last change.

## Personal draft recovery

For live operation, see [Drafts in the live console](#drafts-in-the-live-console). The table below includes
signals from both hosts. In the [synthetic host](../configuration-guide.md#personal-drafts-in-the-disposable-host),
bounded attribution recovery ([FR-009](../../specs/129-per-user-drafts/plan.md#fr-009-synthetic-attribution-recovery))
runs only in the in-process draft fixtures under `code/management/tests/`: their
recovery task attempts pending receipts at startup, every 300 seconds and once
more at teardown. The browser host never starts it. The synthetic store deletes
drafts, their overlap stamps and receipts at their fixed deadlines during any
write or recovery pass, without an owner read. The Console drafts owner
investigates `draft.audit` events using fixed reason and correlation IDs.

| Signal | Action |
| --- | --- |
| `denied` | Check session, current role, origin and CSRF. Sign in again if authorized; never grant access to recover a draft. |
| Stale view or marker conflict (409) | Reload and review again. Views expire after 15 minutes, independently of draft retention. A view loaded before UTC midnight also returns 409 on save or publish after midnight; reload for a new operation ID. Maintenance must reread and recompute on `configuration_conflict`; do not reset a missing marker. |
| Timeout or lost response | Stop writes. Recovery reauthorizes the owner's session but does not require the review window or draft lifetime to still be open. Match the committed operation ID, owner, expected version and action against its receipt in the fixture. For publish, verify the referenced immutable revision, not just the current pointer. Recovery returns the committed number without an ETag because another writer may already have published. Reload the owner's current work for a fresh ETag. If uncertain, escalate; never replay the mutation or delete a newer draft. |
| `pending` or `backlog` | A committed action succeeded, but its audit record is not yet written. Restore the audit sink; no owner reload is needed. In a fixture that started recovery, the next pass delivers pending receipts within the 300-second schedule, using only committed revision metadata and without reauthorizing the owner, even after discard, publish, draft expiry or revocation. An authorized owner load also retries at most eight of the owner's own receipts within one second. Each delivery attempt has a two-second bound. Check acknowledgement and outstanding receipts; do not republish. |
| `overload` | The partition holds 24 pending receipts, so it refused a new save, discard, update or publish before writing; editors see "Temporarily unavailable". Retries of committed actions still succeed. Restore the audit sink and deliver outstanding receipts as for `backlog`; each acknowledgement frees one slot. Do not raise the limit, delete receipts or extend their deadline. Each refused retry adds one alert, as `denied` does, so alert volume can exceed the number of distinct actions. |
| `conflict` | Stop on the first mismatched duplicate. Compare stable ID, actor, revision, timestamp and original deadline. A duplicate is exact only if its store expiry (`_ts` plus TTL) lies within the second before the deadline's whole second: the first create reserves one second for its own write, so it never outlives the deadline. Escalate to the data owner; never overwrite, extend expiry or acknowledge an unverified record. |
| `overrun` | The recovery task emits this once a fixture starts it. A pass was cut at its 60-second budget, or it crossed a scheduled pass, which is then skipped. Check the audit sink and the pending index for stalls. The next pass resumes on schedule; do not shorten attempt timeouts or raise the budget. |
| `at_risk` | The recovery task emits this once a fixture starts it. The count is the number of pending receipts within 720 seconds of their deadline. Restore the audit sink before the deadline: once the store deletes a receipt, no delivery can be proved. Do not extend the deadline. |
| `unavailable` | The recovery task emits this once a fixture starts it. A pass could not read the pending index, so it attempted nothing. Restore the partition; the next pass retries. |
| `priority_unavailable` | In the live console, the lookup for receipts nearing expiry failed or timed out. The pass still attempts the receipts it found by ID. Check the configuration container before the pending receipts expire. |
| `teardown_clean` | The recovery task emits this once a fixture starts it. Teardown found no pending receipts before disposing of the synthetic data. No action. |
| `teardown_pending` | The recovery task emits this once a fixture starts it. The count is the number of receipts still pending at teardown. The test fails unless it deliberately leaves receipts pending. Investigate as for `backlog`; the synthetic data is still disposed of. |
| `teardown_unknown` | The recovery task emits this once a fixture starts it. Teardown could not stop the schedule, its final pass could not read the pending index, or it could not count pending receipts in time. A readable count never replaces an unread final snapshot. The test always fails and the synthetic data is still disposed of. Investigate the stalled dependency. |

Investigate the first backlog alert before the audit deadline. Only a verified
append or exact duplicate permits conditional acknowledgement. The host limits
requests to 10 seconds, snapshots to 512 KiB and batches to 768 KiB including
overhead. Reduce oversized edits rather than bypassing validation. The overlap
scan stops at 1,024 items or 100 ms; its failure is advisory.

### Fixture teardown

Every in-process draft fixture ends with recovery teardown before it disposes of
its synthetic data. Teardown stops the schedule, runs one final pass and counts
the pending receipts, within 64 seconds of the fixture's manual clock. While it
runs, the clock advances to its next due time whenever the loop is otherwise
idle. A 10-second real-time watchdog in the test harness
(`TEARDOWN_WATCHDOG_SECONDS`) reports `teardown_unknown` for a teardown that
keeps the loop busy without waiting on the clock.

- A test passes only on `teardown_clean`, unless it carries the
  `teardown_pending` pytest marker; a marked test passes only on
  `teardown_pending`. `teardown_unknown` always fails.
- The synthetic partition, receipts and audit records are disposed of in every
  case, including failures.
- To make the audit sink fail through teardown, set the fixture sink's
  `offline` switch. A `monkeypatch` patch may already be undone, or may still
  be active, when the fixture tears down.
- Mark a test only when it deliberately leaves a receipt pending or
  undeliverable. Never mark a test to hide an unexpected backlog.

To roll back the recovery task, revert its change set: the fixtures then
dispose of their data without teardown checks, and live composition is
unaffected because it never imports the recovery service.

For rollback, stop the owned host, destroy its disposable store, audit sink
and sessions, and restore the previous revision. Verify the
[disabled matrix](../../specs/129-per-user-drafts/quickstart.md#disabled-parity-matrix)
without altering published data or grants. Block merge on drift or residue.
Never use the fixture against a live store. See [activation prerequisites](../security.md#personal-draft-isolation).

## Verification and Open Gates

```powershell
uv run --directory code/backend --locked --no-sync pytest tests/unit/test_configuration_cache.py tests/integration/test_revision_activation.py -q
uv run --directory code/management --locked --no-sync pytest tests/contract/test_runtime_configuration.py tests/integration/test_configuration_publication.py tests/unit/test_permission_ordering.py -q
```

Local tests prove twenty virtual revision changes become available to new calls on the next
30-second due refresh, immutable existing pins, actual lifecycle/SDK metadata binding, real
FunctionTool gateway dispatch, current revocation denial and local/Cosmos-double atomic policy.
They do not establish wall-clock SC-007 under deployed load, real Cosmos restart/durability,
token/private network propagation, live handover timing or working alerts. The 60-second target
remains a live observation obligation, not a claim from the virtual clock.

The full backend still has deferred media errors; full management has editor export setup
errors. No failed test is excluded, assertion weakened or timeout increased. T099/T118 and
all existing advisory/native-Linux/remote-CI/release obligations remain open. Review exact
environment/identity/privacy inputs before any live configuration or provider activation.
