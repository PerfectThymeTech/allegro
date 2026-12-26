# Implementation Plan: Console v2 · Conversation records (runtime)

**Branch**: `copilot/feature-console-v2-conversation-records` | **Date**: 2026-12-14 | **Spec**: [#118](spec.md)

**Input**: Issue #118, clarification rounds 1–6 and analysis decisions.
The [2026-12-20 delta](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7890677662)
changes the delivery checkpoint, not the enabled contract or thresholds.

## Scope evidence

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, access, security, privacy, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: the runtime already sees every lifecycle event, so a bounded worker there can write records without delaying a caller; a separate event service, reuse of history content and synchronous writes were rejected in R1 to R7.

Checks: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `ci.py test` pass on Linux and Windows, including the unchanged T065 budgets; `verify_docs.py` passes for the documents.

Impact: off by default, so merging changes no stored data, access or caller behavior; when enabled it adds operational metadata, one container-scoped role, management reads and storage and monitoring cost.

Rollout: merge switched off, then reconcile the actual infrastructure, deploy compatible readers, qualify with production-representative traffic, and enable each environment only after its own reviews and authorization.

Success and failure checks: zero healthy drops, both latency budgets, list and aggregate read times and matching caller events count as success; sustained drops raise the alert, and store failures give a 503 on record reads while calls continue.

Recovery: roll back consumers, switch recording off on the compatible runtime, drain writes and keep data, expiry, grants and resources, as the [runbook](../../docs/runbooks/conversation-records.md#roll-back-or-restore) describes.

## Summary

The runtime owns recording and querying. An executor observer accepts typed
metadata only. A lifespan worker reconciles bounded snapshots in a new Cosmos
container, separate from history and admission. Management gets a server-side
client, not store access or screens. Two model summaries survive record expiry.
See [decisions](research.md), [state and concurrency](data-model.md),
[contract](contracts/conversation-records.openapi.json) and [validation](quickstart.md).

### Inactive increment (FR-036, SC-011)

**Enhanced**, because the enabled design stores operational metadata,
adds runtime permissions and incurs storage and monitoring costs. Under
Constitution v7 X/XI the reversible increment stays off everywhere.
The following write/read and provisioning design describes the enabled
target, not permission to deploy it.

- Default `records_enabled` to false and explicitly disable it in `int`.
  Reject invalid candidates before resource acquisition; do not silently
  enable or replace a working configuration. Keep test voice audio and
  display bindings independent. With metadata off, do not start a writer,
  open a records client, execute an order projection or publish record
  telemetry. Keep normal status and authorized disabled-read errors.
- Preserve ordinary history and admission operations. Never originate
  ordering metadata while off. Carry forward existing history markers
  without advancement; do not erase unexpired predecessors or change
  retention. Compare fresh and previously extended inputs, not flags alone.
- Fresh off plans must omit the container/index, history procedure, runtime
  role and assignment, and drop alert. Protect existing tracked instances
  against destruction, including addresses from the unconditional design.
  Scope protection to record resources, not shared containers or alerts.
  A change that cannot preserve existing state must stop, not forget,
  recreate, regrant or delete it. Before merge @marvinbuss must reconcile
  actual and proposed state through an independently authorized process.
  Mock plans cannot establish what is deployed.
- Keep all existing CI and SDD checks and leave T065 open. Only once
  [#287](https://github.com/PerfectThymeTech/allegro/issues/287) enforces
  verified qualification and blocks alternate activation paths can the
  enabled latency checkpoint move. No shared workflow or deployment
  enforcement changes here. Require exact-revision results for every mode
  on Windows and Linux, invalidate stale results, and require separate
  environment/audience authorization. No trial or live action is approved.
- Apply the 2026-12-21 turn budget decision (R9): change only the turn
  assertion to 3 ms in the existing paired test, keep the 0.1 ms frame
  limit, methodology and persisted format, and requalify T065 against it.
  Before first activation @marvinbuss requires production-representative
  qualification of both budgets; CI doubles do not satisfy it.
- For T065, release each finished model run instead of leaving it to the
  garbage collector ([R10](research.md#r10-release-finished-model-runs)).
  In `ConversationExecutor`, clear the SDK's unused sandbox cleanup hook when
  a completed run is dropped. Add a regression test that the run is freed
  without a collection. Change no budget, test method, garbage collector
  setting, stored format or SDK version.

## Technical Context

- Python 3.15, FastAPI, Pydantic, asyncio, Azure Cosmos DB for NoSQL, Azure
  Identity, HTTPX, OpenTelemetry, Container Apps and Azure Monitor. Reuse
  locked environments, pytest/jsonschema and pinned Terraform. No new
  service, model, package or exporter.
- Qualify 50 voice and 50 text sessions lasting 50 s, balanced across two
  replicas. Replace one of each per second. Four waiting/running cycles and
  a final goodbye per text session must fit ≤20 combined record writes per
  rolling second. Seven cycles exercise overload separately (R3). Use
  five matched runs per mode (median paired p95 increase ≤3 ms/turn and
  ≤0.1 ms/frame; R9), list p95 <1 s, seven-day hourly aggregate p95
  <2 s and zero drops in healthy qualification. No change to admission policy, load-based
  scaling, model quotas or the five-slot `int`. No new telephony, model
  calls or tokens.
- Measure operations, bytes and RU per conversation against SC-010, including
  short and reopened conversations. Verify regional RU/s, query fan-out,
  storage, backup, log quotas and throttling before production.

### Write path

```mermaid
sequenceDiagram
    accTitle: Record writes outside the call path
    accDescr: A local recorder submits snapshots. Workers write or count drops without blocking the conversation.
    participant C as Text or voice executor
    participant R as Metadata recorder
    participant Q as Bounded buffer
    participant W as Runtime worker
    participant D as Runtime Cosmos
    participant M as Monitor
    C->>R: Admitted text or voice ready
    R-)Q: Create
    C->>R: Handover, tool, interrupt or turn result
    R-)Q: Immediate text transition or resume, due checkpoint or final
    alt Buffer full
        Q-)M: Drop checkpoint before final and count
    else Accepted
        W->>Q: Take next snapshot
        W->>D: Conditional create or replace
        alt Failed after bounded retry
            W-)M: Failure and counted drop
        else Committed
            W-)M: Written
        end
    end
```

Start and drain in `ConversationRuntime.running`. Do not make readiness,
admission, authority cleanup or model reachability depend on records.
No awaited store operation, logging I/O, full serialization or spawned
task per event on the call path. Disabled observer is a no-op. Bound each
replica to 256 pending snapshots including delayed work and four in flight.
Coalesce only superseded periodic checkpoints for the same contribution.
Enqueue each text running/waiting transition immediately, including failed
turns, without waiting for the periodic timer. Preserve per-id order.
Schedule liveness updates earliest expiry first, carrying the earliest
deadline to any prerequisite at the head of that id's queue. Allow time
for paced dispatch, the write budget and propagation to both replicas.
Prefer finals among otherwise equal work; evict periodic checkpoints first
under pressure and count losses. Supersession is not a drop.

For steady and overload tests pace each replica at ≤10 write attempts per
rolling second, including sweep writes and retries. Measure the combined
rate independently. Count actual writes once by kind per SC-010, reporting
retries separately as well. Test synchronized 100-start and 100-end bursts
separately (drain each within 20 s with zero healthy drops). Measure input
demand, backlog and time through visibility, not just commit. A 20 s queue
age limit is an outer bound, not permission to miss an earlier deadline.
Fail healthy qualification if reads or sweeps cannot see the next evidence
before the previous 30 s expiry, even if the write committed. From dispatch
allow two seconds total for reads, conditional writes and at most one
retry including jitter and Retry-After; disable nested SDK retries.
Drain finals within shutdown budget respecting liveness deadlines, count
discards and join workers before clients close. During outages allow a probe write every five seconds
while due; resume within 30 s, never replay discarded work. Isolate record
concurrency and connection pools from history and admission.

Only new admissions may create. Queue a continuation behind any known
pending create. On a miss the worker rechecks off-path using the same
two-second budget and single retry, not a fresh retry loop. If found,
apply normal lifecycle rules once. Positive evidence such as observed
expiry yields only the missing-record metric. Otherwise at deadline
count one unresolved drop per affected turn and fail healthy qualification.
Neither case permits a replacement, history import or shared record receipt (R3).

### Text ordering and qualification after review

Use the [internal order contract](contracts/text-order.md) for saved and
unsaved predecessors. Carry an opaque, bounded order in the existing
conditional admission operation and a sticky goodbye in the existing
conditional history save. Neither waits for a record. The worker verifies
uncertain history with a primary-replica metadata projection, never a
second ordinary session read (R7). The Python worker owns every decision;
Terraform deploys only the read-only Cosmos projection on `text-conversations`.
Use the isolated recorder connection pool, existing runtime permissions
and the original dispatch deadline. No new principals, grants or API fields.

```mermaid
sequenceDiagram
    accTitle: Cross-replica text ordering
    accDescr: The caller proceeds without waiting for recording. Workers verify freshness and reconcile predecessors before the only goodbye commit.
    participant T as Text turn
    participant A as Admission
    participant H as History
    participant W as Record worker
    participant R as Records
    T->>A: Existing reservation with bounded order
    T-)W: Submit running immediately
    opt Uncertain history
        W->>H: Primary metadata only
    end
    T->>H: Existing successful save with order and sticky goodbye
    T-)W: Submit result without waiting
    W->>R: Read retained state and predecessor evidence
    alt Earlier contributions reconciled
        W->>R: Conditional terminal commit once
    else Late, missing or unprovable
        W->>W: Count once without mutation
    end
```

Merge historical community answers independently of last-turn facts and
correct the current reopened interval even when its first turn commits
second. In the seven-cycle run drive matched enabled/disabled WebSocket
handlers with the synthetic provider and test-only admission. Derive lost
logical work from offered work and observed completions, not from recorder
counters. Keep four-cycle, burst, saturation, latency and recovery gates.

### Read path

```mermaid
sequenceDiagram
    accTitle: Management reads through the runtime only
    accDescr: The runtime checks workload identity before validation and storage. Reads exclude expired records and never return partial results on failure.
    participant M as Management server
    participant A as Runtime API
    participant I as Workload verifier
    participant D as Runtime Cosmos
    M->>A: HTTPS GET with workload token
    A->>I: require_runtime
    alt Not authorized
        A-->>M: 401 or 403
    else Authorized
        A->>A: Validate inputs and deadline
        alt Invalid
            A-->>M: 400
        else Valid
            A->>D: Point read or parameterized projection
            D-->>A: Candidates or failure
            A->>A: Expiry, effective state, filter and reduce
            A-->>M: List, detail, aggregates or live, or fixed error
        end
    end
```

Register static paths before `/{id}`. Reuse HTTPS and verified management
workload checks from `api/status.py` **before** parsing filters or looking
up ids. Reject duplicates, unknown keys and malformed inputs without
FastAPI's 422/input echo. One five-second deadline includes authentication,
all pages and serialization. Limit to four concurrent queries per replica,
yield between batches of ≤100 and cancel on disconnect. Fail closed on
saturation, invalid stored data or dependency failure. No partial 200.

Use a single UTC evaluation instant, `kind=record`, indexed predicates and
effective lifecycle before outcome filtering. Use the [retained-match
rule](data-model.md#read-projections) before paging: for a susceptible
filter also check for possible omissions over the full range, not just the
returned rows. Use a bounded existence query or stream candidates within
the same deadline. Recheck expiry before release;
recompute or fail closed if expiry invalidates totals. For list collect
page size + 1 matches. Resume strictly below the last returned key. Encode
version, UTC start, id and SHA-256 of canonical range/filters/page size in
bounded base64url JSON. Check shape, bounds, digest and position in range.
This is untrusted position data, not authorization or an SDK token. Always
reapply filters. No snapshot guarantee across requests.

Stream all pages for live and aggregates. Initialize zero UTC buckets
including clipped edges. Increment bucket and range accumulators once per
match. Keep only summaries for live. Bound serialized responses at 4 MiB;
verify declared loads fit. Test nearest-rank percentiles on synthetic
distributions, no timing data in 1.0.0. Management reuses status-client
token acquisition and trusted HTTPS base, bounds size/time, rejects
redirects and validates bodies against the contract. No browser routes.
Preserve `GET /v1/status` and its reachability cache; read durable pairs
concurrently with probes under a separate one-second timeout, falling back
per model to local status. Select the newest known timestamp/outcome pair
per model. Flush the latest pending pair at the first eligible minute even
when traffic stops. Only committed updates survive restart (R5). A cold
replica may briefly read an older committed pair under Session consistency;
status converges on later reads, and ETag-conditioned writes cannot replace
a newer pair (2026-12-22 decision, R5). No permission or consistency change.

### Operations

For authorized activation only, provision `conversation-records` and role per R2; existing private endpoint,
TLS, Azure encryption and runtime region. Pass positive production/test
TTLs (7,776,000 / 2,592,000 seconds) through environment inputs and
`CALLER_RECORD_PRODUCTION_TTL_SECONDS`, `CALLER_RECORD_TEST_TTL_SECONDS`.
History and evaluation TTLs never change. Roll back consumers first, disable
metadata on the compatible runtime, drain writes and preserve data, TTL,
grants and existing resources. Block any destructive plan or incompatible
reader. Do not switch runtime revisions if safe preservation is unproven.

Extend route and telemetry allowlists with templates, never actual ids.
Emit `conversation_record.write` and `conversation_record.read` with UTC
timestamp, severity, service, environment, outcome, sanitized correlation
and trace/span context captured at source, fixed reason and latency.
No request objects in queued work. Count written, failed, dropped,
saturation, latency, dependency errors and post-goodbye turns (by origin
only). Count confirmed missing continuations separately, once per turn
without ids, not as drops. Emit `reason_code=dropped` once per loss, not per transient attempt.
In the existing 15-minute query evaluated every five minutes count distinct
five-minute bins with runtime write drops; alert above one bin. Use the
configured operations owner, action group and monitoring runbook link.

### Record lifecycle

```mermaid
stateDiagram-v2
    accTitle: One conversation id across eligible text reopens
    accDescr: Idle or restart ends may reopen for text only. Goodbye is terminal. Writes reset record retention independently of other data.
    [*] --> active: text admission or voice ready
    active --> active: periodic checkpoint or running/waiting transition
    active --> ended: text goodbye or idle
    active --> ended: stopped, inactivity, time_limit or ended_by_server
    active --> ended: voice error or lost client
    active --> ended: runtime restart
    ended --> active: text only after idle or restart
    ended --> ended: after goodbye count late turn only
    ended --> [*]: TTL
```

## Constitution Check

The v7 disabled-increment exception applies only with demonstrated inactivity.
Independent PR reviews remain mandatory. Security/privacy, infrastructure
and operations owners must record any deferred design reviews on the
resulting revision before first activation or an affected live operation,
whichever is earlier. These are obligations, not completed tests.

| Principles | Design and verification |
| --- | --- |
| I, IV, V, XVI | Existing managed Azure and Python services. Reject new event service (extra failure boundary), history content reuse and synchronous record writes (latency); alternatives in R1–R7. |
| II, XV | Strict metadata allowlist, container-scoped identity, no owner or secrets. Test hostile filters, forged origins, error leakage and stale writers. CI secret/dependency checks and release triage required. Not a write tool or audit. |
| III, VII | Publish accessible diagrams, monitoring, cost, privacy, recovery and rollback in maintained docs. Test event correlation and alert logic; prove delivery before production. |
| VI, VIII | Bounded execution, SC-003–010, mock infrastructure tests, reviewed Terraform plan before apply. Same remote locked state. Require deployed load, failure, quota and cost evidence before production. |
| IX–XIV | Test first across applications and infrastructure; XII retired. Only #118 artifacts here. Human gates, independent reviews, convergence and green CI before human merge. |
| XVII, XVIII | No new frontend journey or agent behavior. Assert unchanged caller events off/on/failing. No manual Test Lab or evaluation requirement for recording alone. |

## Project Structure

### Documentation (this feature)

```text
specs/118-conversation-records/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 task breakdown
```

### Source Code (repository root)
```text
code/backend/src/caller_runtime/   domain, services, adapters, api, composition, telemetry
code/backend/tests/                unit, integration, contract, load
code/management/management_app/adapters/   server-side read client
code/management/tests/contract/    consumer contract
code/contracts/                    conversation-records.openapi.json, README.md
code/infra/terraform/              modules/data-store, modules/monitoring, app_environment
code/infra/environments/int/       reviewed inputs
code/tools/tests/                  settings and Cosmos parity
docs/                              architecture, conversation-endpoints, security, capacity, runbooks
```
