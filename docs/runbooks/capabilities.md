# Public Capability Admission and Recovery

## Qualification Boundary

This is the operator guide for the locally qualified US5 implementation. T087/T088 local
evidence and the unresolved intermittent editor export risk are recorded in
[US5 evidence](../acceptance/us5.md).
It is not permission to mount live routes, supply credentials, provision resources or call tools.
Caller identity-verification, customer-data lookups and business-change confirmation workflows
remain out of scope. A capability is public/read-only or is denied, even when assigned.

## Service and Identity Boundaries

Management owns configuration, current permission authority, admission metadata and external
execution. Runtime uses only authenticated contracts and never opens management's private
Cosmos container. Explicit API composition supplies the gateway, repository, runtime identity,
manager identity and metadata telemetry; the foundation mounts neither endpoint by default.
The capability router also requires the management audit service and an explicitly reviewed
audit-retention duration. The guarded management request fingerprints that duration together
with the identity/resource/review scope; no default duration grants production approval.

`POST /v1/runtime/capabilities/execute` requires the distinct runtime audience, the configured
application role, `idtyp=app`, no delegated scope, and an administrator-approved `azp` client ID.
Tenant/issuer/RS256/key/time validation is shared with the existing verifier. Browser cookies,
manager tokens, wrong clients and alternate audiences cannot authorize execution. Runtime's
explicit credential port requests `api://<runtime-audience>/.default`; there is no credential
discovery or fallback in the client. Qualify actual Azure-issued claims before live deployment.

`PUT /v1/security/revocations` uses existing manager authentication and browser CSRF protections,
not runtime permissions. `If-Match` must name the current authority ETag. No tenant selector or
permission-grant endpoint was added. Each request adds its blocks to those that are stored. No
publication adds or removes one, so publishing a tool again doesn't lift a security decision.
`GET /v1/security/revocations` reads the blocks and `POST /v1/security/revocations/lift` lifts the named
ones, with the same sign-in and protections. See [Security Blocks](#security-blocks).

Turning a tool off, removing it or changing it stores no block. The published revision alone refuses
its calls from the next one on, and publishing the tool again allows it again. **Off** is therefore not
a security measure: any editor can undo it. A security decision needs a block.

## Security Blocks

A block refuses every call of a tool, a connection, or one action of a tool for one agent, whatever is
published. Only managers can read, set and lift blocks. Blocks that earlier releases stored when somebody
turned off, removed or changed a tool count as security blocks too. The record doesn't say where a block
came from, so check with the person responsible for security before you lift one.

### What decides about a tool call

```mermaid
flowchart TD
  Editor[Editor publishes a revision] --> Published[(Published revision)]
  Manager[Manager sets or lifts a block] --> Blocks[(Security blocks)]
  Call[Agent calls a tool] --> Readable{Permission record readable?}
  Readable -->|No| Refused[Call refused]
  Readable -->|Yes| Blocked{Tool, connection or action blocked?}
  Blocks -.-> Blocked
  Blocked -->|Yes| Refused
  Blocked -->|No| Started{Allowed by the revision the conversation started with?}
  Started -->|No| Refused
  Started -->|Yes| Now{Allowed by the published revision?}
  Published -.-> Now
  Now -->|No| Refused
  Now -->|Yes| Console{Server from the console?}
  Console -->|No| Catalog{In the reviewed catalog, and input valid?}
  Console -->|Yes| Setting{Servers from the console on, public address, tool allowed, and input valid?}
  Catalog -->|No| Refused
  Catalog -->|Yes| Runs[Call admitted]
  Setting -->|No| Refused
  Setting -->|Yes| Admitted[Call admitted]
  Admitted --> Same{Does the server still offer the tool as it was allowed?}
  Same -->|No| Refused
  Same -->|Yes| Asked[Tool called]
```

The order in the diagram is for reading. A call must pass every check. If a block or a publication is
stored between the checks and the admission, all checks run again. The last check needs the server, so it runs
after the admission and before the tool is called.

### Servers from the console

If the [setting](../configuration-guide.md#mcp-servers-from-the-console) is on, editors can add public MCP servers,
and the published version permits their tools instead of the reviewed catalog. Before each call, the gateway asks
the server for its tools. If the description, the inputs or the mark of the tool differ from what the editor
allowed, or the tool is gone, the call is refused with 403 and the tool isn't called. The other tools of the
server still work. An editor allows the tool again and publishes. A conversation that began before that keeps its
version, so its calls of this tool are refused until it ends.

To stop a server or a tool:

| How | Who | What happens |
| --- | --- | --- |
| Block the connection or the tool | Manager | Its calls and tries are refused from the next one on. It stays blocked if an editor removes the server and adds it again |
| Publish a version without it | Editor | Its calls are refused from the next one on. An editor can undo it |
| Remove `CALLER_MCP_SERVERS` and deploy | Operator | No server from the console is listed, tried or called. The published version stays usable |

A block names the `connectionId` or `toolId` of the published version. Both are calculated from the exact address,
and the tool also from its name. **A block doesn't cover another path or another name of the same server:** an
editor can add that as another server. Block it too, or turn the setting off.

**Before you go back to an older release:** an image that doesn't know version 2.7.0 of the configuration can't read
a version with such a server. Publish a version without these servers first, and check that it is live.

### Read, set and lift blocks from the browser

There is no page for this. Sign in to the console as a manager, open the browser's developer tools on that
page and run these lines in the console. Replace the example ID with the ID of the tool.

```javascript
const path = "/v1/security/revocations";
const read = async () => {
  const answer = await fetch(path);
  return {status: answer.status, version: answer.headers.get("ETag"), blocks: await answer.json()};
};
const change = async (method, url, version, blocks) => {
  const {csrf} = await (await fetch("/auth/session")).json();
  const answer = await fetch(url, {
    method,
    headers: {"Content-Type": "application/json", "If-Match": version, "X-CSRF-Token": csrf},
    body: JSON.stringify(blocks)
  });
  return {status: answer.status, audit: answer.headers.get("X-Audit-Status"), body: await answer.json()};
};

let current = await read();
current.blocks;

// Set a block:
await change("PUT", path, current.version,
  {disabledToolIds: ["order-lookup"], disabledConnectionIds: [], revokedAssignments: []});

// Lift it. Read again first, because each change gives the record a new version:
current = await read();
await change("POST", path + "/lift", current.version,
  {disabledToolIds: ["order-lookup"], disabledConnectionIds: [], revokedAssignments: []});
```

All three lists are required. An assignment is
`{"agentId": "billing", "toolId": "public-search", "actionName": "search"}`. A lift removes exactly the named
blocks. If one of them isn't stored, or no block is named, nothing changes and the answer is 422.

| Answer | What to do |
| --- | --- |
| 200, audit `recorded` | Done. The next call follows the change |
| 200, audit `pending` | The change is stored and works. Don't repeat it. Only the copy of its audit record is still due: note `policyVersion` and see [Recoverable Security Audit](#recoverable-security-audit) |
| 412 | Somebody changed or published something, or a call was admitted. Read again, check the blocks and repeat |
| 503 or 504 | The change may have been stored. Read again first, and repeat it only if the blocks didn't change |

After a lift, the call works only if the published revision allows it. A lift never turns a tool on.

### Before you go back to an earlier image

An image from before this change can neither lift blocks nor read the audit record of a lift, and it stores
blocks again when somebody publishes. No call is allowed by that, but tools can be blocked again.

1. Stop lifting blocks.
2. Check that no audit record is pending. An answer with audit `pending` shows one, but after a 503 or 504
   there can be one as well. Only the store tells for sure. Somebody with read access to the data of the container
   `configuration` runs this query in its partition `default`, in the Data Explorer of the Azure portal and from a
   host that reaches the private endpoint:

   ```sql
   SELECT c.id, c.record.action, c.record.timestamp FROM c
   WHERE c.recordType = 'security-audit-outbox-v1' AND c.ttl = -1
   ```

   No result means that every record is delivered.
3. **If the query finds a record, or can't be run, stop here and don't go back.** Ask the owner of security, who
   decides how to go on. The console tries to deliver a record only once, right after its change. The next change
   delivers only its own record, a restart delivers none, and there is no command for it. Don't repeat the change,
   and don't edit or delete the record. It stays stored: see
   [Recoverable Security Audit](#recoverable-security-audit). An earlier image can't read the record of a lift and
   leaves it as it is.
4. Go back. Until this version runs again, blocks can't be lifted. Afterwards read the blocks and lift those
   that only came from publishing.

## Request and Result Contracts

Execution JSON contains `requestId`, `sessionId`, `agentId`, `agentEpoch`, `pinnedRevisionId`,
`toolId`, `actionId`, `inputs` and aware UTC `deadlineAt`. Body limit is 64 KiB. Unknown/duplicate
fields, invalid references and invalid JSON fail safely without reflecting submitted content.
The effective action deadline is at most ten seconds and never later than the submitted one.

The SDK wrapper binds session/agent/epoch/revision/action in trusted closures, not model arguments.
It validates the physical-owner epoch before dispatch and after the gateway response. A stale
or foreign response is discarded. The managed-identity client uses one fixed HTTPS origin,
normal TLS verification, no environment proxy, no redirects and bounded response bytes.

A successful response contains matching request/session/agent/epoch references and `result`.
Management returns only independently approved, intersected top-level scalar fields, at most
64 KiB, after recognized-secret scanning. Nested unrestricted objects and raw server errors
are not returned. A tool of a server from the console always returns one text, `result`, of at most 16,000
characters, and `note` if something is missing or the tool reported an error. Approved field names alone are not evidence that arbitrary content is public;
the reviewed server implementation remains an explicit trust assumption.

Errors use fixed `application/problem+json` fields, never inputs or exception text: 401 missing
identity, 403 denied authority/grant, 412 stale policy ETag, 413 oversized body, 422 invalid input,
428 missing precondition, 503 dependency/unknown authority and 504 expired deadline. SDK tools
return a fixed unavailable result rather than exposing credential or provider exceptions.

## Ordering and Persistence

```mermaid
sequenceDiagram
    participant Runtime as Bound SDK wrapper
    participant Gateway as Management gateway
    participant Authority as Strong configuration partition
    participant Manager
    participant Tool as Reviewed public tool or server from the console
    Runtime->>Gateway: Stable request and pinned references, original deadline
    Gateway->>Authority: Read current authority and immutable/current grants
    Gateway->>Gateway: Intersect pinned, current and independent review or what an editor allowed
    Manager->>Authority: Conditional revocation
    Gateway->>Authority: Conditional authority increment plus admission create
    alt Revocation committed first
        Authority-->>Gateway: Stale ETag
        Gateway->>Authority: Re-read current authority before retry
        Gateway-->>Runtime: Denied, no external action
    else Admission committed first
        Authority-->>Gateway: Metadata-only admission
        opt Server from the console
            Gateway->>Tool: List the tools
            Tool-->>Gateway: What it offers now
            Note over Gateway,Runtime: If the tool differs, denied, and the tool isn't called
        end
        Gateway->>Tool: Execute the public read
        Tool-->>Gateway: Untrusted response
        Gateway-->>Runtime: Approved public fields only
        Runtime->>Runtime: Reject obsolete epoch before using result
    end
```

The authority has fixed ID `security-authority`, organization `default`, policy version,
disabled tools/connections, revoked exact assignments, admission sequence, UTC actor/time and
server ETag. It is capped at 128 KiB. Admission increments its sequence, not the policy version;
setting or lifting blocks advances policy version. Neither changes the active configuration pointer. A publication
changes neither the blocks nor the policy version. It still replaces the authority, so its ETag changes
and a call that was checked against the previous revision is checked again before it is admitted.

Cosmos uses an explicitly injected management container, organization partition `default` and
Strong point reads. One transactional batch conditionally replaces authority and creates safe
admission metadata. Publication already changes revision/pointer/permission data atomically in
this partition. SDK write retries are disabled. Failed or ambiguous admission never authorizes
external execution; do not infer success from a timed-out write. Local locks and Cosmos doubles
do not establish live durability. Metadata retention requires approved environment policy.

Admission records contain opaque IDs, agent epoch, sequence, policy version, actor and UTC time,
never arguments, results, credentials, prompts or transcripts. Current authority cannot be served
from the ordinary configuration cache. An already admitted in-flight public read may finish
after revocation; every new attempt, including retry, needs a fresh conditional admission.
Gateway attempts are bounded to three, retain the request ID/deadline, and reauthorize each time.
No new grant can expand an active call's pinned assignments.

## Recoverable Security Audit

Setting or lifting blocks creates an immutable `audit-security-<policyVersion>` outbox item
in the same Strong `default`-partition transaction as the conditional authority update. Later
revocations, admissions and publications cannot overwrite that event's actor/time/action/outcome.
It contains only the allowlisted audit model, never capability inputs/results, prompts, credentials or
conversation content. The record of a lift (`security.lift`, `block_lifted`) also names the lifted tools,
connections and assignments by their identifiers in `lifted_blocks`, because the authority no longer holds
them. The record of setting blocks (`security.revoke`) doesn't name them. Audit failure cannot
revert or replay the committed permission change.

The API reads the immutable record, copies it idempotently into the management-owned audit
container, then conditionally acknowledges the outbox. Cloud audit writes explicitly include
the UTC `dayBucket` matching the declared `/dayBucket` partition key and the reviewed per-item
TTL. On a duplicate ID the adapter performs a Strong same-day point read and compares exact
metadata; a changed actor, action, timestamp or retention policy is not idempotent success.
SDK write retries remain disabled and duplicate verification shares the original two-second
audit operation budget.

Pending outbox rows retain `ttl=-1` so uncertain audit delivery cannot expire their evidence.
Only after a confirmed audit copy may a trusted recovery caller invoke
`acknowledge_revocation_audit(id, retention_seconds=reviewed_duration)`. It changes only retention
under the outbox ETag, never immutable event metadata or current authority. The approved duration
is an integral 3600-2147483647 seconds, bound to the reviewed host request. Repeating the same
acknowledgement performs no replacement and cannot renew TTL; another duration requires an
independent retention/migration review. Pending rows require monitored, reviewed recovery and
capacity planning, not automatic deletion. Item TTL does not establish backup deletion or legal
retention compliance.

Setting and lifting return the committed policy version and ETag with
`X-Audit-Status: recorded` only after copying and acknowledging metadata. `pending` means the
permission change is already committed and its immutable source remains recoverable. Recovery
uses `read_revocation_audit(id)` and `AuditService.recover_security(record)`, then acknowledges
retention after the copy is confirmed; it never resubmits the change. A failed or canceled
reply may still have committed: inspect authoritative metadata before taking any action.
The original API ten-second budget includes recovery; two seconds are reserved after mutation.

```mermaid
sequenceDiagram
  participant Manager as Authorized manager
  participant API as Management security API
  participant Config as Strong configuration partition
  participant Audit as Management audit container
  Manager->>API: Conditional authenticated change (set or lift blocks)
  API->>Config: Atomic authority update and immutable audit-outbox create (a lift names its blocks)
  Config-->>API: Committed policy version and ETag
  API->>Config: Read exact immutable event
  API->>Audit: Idempotent metadata append with UTC day and reviewed TTL
  alt Copy confirmed
    API->>Config: Conditional retention acknowledgement
    API-->>Manager: 200 with audit recorded
  else Copy or acknowledgement unavailable
    API-->>Manager: 200 with audit pending
    Note over API,Config: Recover metadata, never replay the permission change
  end
```

Rejected execution/revocation authentication, authorization, payload, size and precondition
checks emit content-free audit records. Only a verified principal supplies an actor; otherwise
the actor is `anonymous`/unverified. A pinned revision is included only when read and confirmed
by the gateway repository. Guessed request/session/agent/tool/revision values and rejected
payloads are never copied. Audit outages preserve the original denial, dispatch no new effect,
expose no exception text and report audit `pending`; they are not successful audit delivery.

Before approved use against an existing audit store, independently inventory its partitioning
and retention. Older code could omit `dayBucket`; undefined-partition legacy rows are not
silently treated as migrated or verified by the new adapter. Review a migration or prove an
approved empty target, preserving audit history and unresolved outbox records. This change does
not perform cloud inventory, migration or qualification; T131/T134/T136/T137 own those separate
host, environment and real-durability gates. Foundation startup remains credential-free.

## Reviewed Onboarding and Network Controls

Supply `ApprovedCapabilities` from an independently reviewed server-side registry, never from
manager JSON, model output, discovery results or server annotations. The only exception is a
[server from the console](#servers-from-the-console), which needs no entry there. Review exact tool/action,
public/read-only implementation, bounded input schemas, scalar public output fields, endpoint
references, credential aliases and operating owner. Reject invalid/external schema references.
Pinned and current constraints must both accept inputs. Welcome/Routing/Goodbye have no tools.

Destination references resolve through explicit administrator-owned HTTPS URLs. Caller inputs
cannot select URLs. User-info, fragments, non-443 ports, non-HTTPS and nonpublic literal IPs are
rejected; runtime tool HTTP resolves all addresses, rejects any non-global answer, pins a public
IP and retains the approved hostname for Host and TLS verification. Redirects are rejected before
any follow-up request. Proxy inheritance and HTTP transport retries are disabled. Private MCP
destinations are not supported by this conservative initial transport.

Public direct adapters send a reviewed action/input envelope. MCP uses the maintained locked
Python SDK over the same pinned HTTP boundary, explicit protected credential-reference resolution,
bounded bodies and at most four catalog pages. Discovery confirms one already-approved action;
extra tools, read-only hints and server-selected schemas never extend grants. Remote logging
notifications are discarded. No arbitrary MCP server is attached directly to an SDK agent.

## Failure Recovery

- For 403 of a server from the console, also check the setting and whether the server still offers the tool as it
  was allowed: open the server in **Manage tools and connections**.
- For 403, check pinned assignment, current enabled tool/connection, exact revocation and independent
  review using opaque references only. If the published revision refuses the call, publish the tool
  again; a stored block remains until a manager [lifts it](#security-blocks). Do not alter prompts to bypass a denial.
- For 412, reload current authority. A manager must review before resubmitting; the gateway may
  retry admission only after fresh authorization, within the original deadline.
- For 422, check the approved input/constraint schema. Do not log submitted arguments.
- For 503/504, report uncertainty. Do not retry with a renewed deadline or bypass management using
  a cached grant/direct client. An unavailable authority denies new actions.
- After a failed call the conversation goes on, and the agent says that it got no answer (see
  [When a call gives no result](../conversation-endpoints.md#tools-of-servers-from-the-console)):
  - **A tool that only reads:** the runtime closes the attempt as `no-answer-<id>`, and the next call is a
    new attempt with its own request ID and deadline. If the store can't close it, the next call isn't
    sent, and the runtime tries again to close it.
  - **A tool that changes something:** the attempt stays open. Every later tool call of this conversation is
    refused with `capability_outcome_unknown` before anything is sent. Find out at the tool itself whether
    the change was made. A new conversation can use tools again. Today no such tool is allowed.
- For unexpected redirects, DNS answers, oversized bodies, missing reviewed MCP tools or malformed
  results, deny and investigate the approved endpoint out of band using safe metadata.
- For stale runtime epoch, drop the result. Never redirect it to another call or a replacement agent.

Use only fixed error codes, policy/sequence/epoch and opaque correlation/request/session/revision
references for investigation. Application spans/events exclude arguments/results and exception
details. Live identities, TLS/network policy, production server behavior, audit retention and
residency require separately approved qualification. Tests do not certify compliance or legal scope.

The editor's normal production export has intermittently timed out during root prerender.
The final uninstrumented complete management suite passed, but no permanent export fix is
claimed. If the timeout recurs, retain the failed result and safe build log, fail the regression
gate and investigate. Do not silently retry inside the test, increase bounds, switch rendering
profiles or use isolated browser success as a substitute for a complete regression run.
