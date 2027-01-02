# Text history runbook

The backend stores text conversations so a follow-up turn can continue where the last one ended,
on any backend instance. This is the only conversation content the platform persists, apart from test recordings. A voice
session stores nothing unless a person in Test Lab [goes on by text](#words-of-a-call); audio and
provider bodies always stay volatile. The endpoint
behavior is in [conversation endpoints](../conversation-endpoints.md) and the threat assessment
is in [security](../security.md#stored-text-conversation-history).

## What is stored

One item per conversation in the Cosmos container `text-conversations`, as history version 2:

| Field | Content |
|-------|---------|
| `id` | Conversation id (random, returned to the caller in the first `conversation` event) |
| `ownerKey` | Partition key, a digest of the signed permit's actor key; only this manager can address the item |
| `historyVersion` | `2`. A document without it was stored before this version and is never resumed (see below) |
| `entries` | The conversation's shared history in order, at most 2,048 entries and 256 KiB as model input, 64 KiB per entry: user text, agent answers (the greeting first), tool calls and their results, handovers with their outcome, and final or waiting progress |
| `activeAgentId`, `activeCommunityId` | The agent position to resume at, revalidated against the pinned revision |
| `pendingDestination` | The community a transfer through Routing is heading to, or `null`. The same value as `activeCommunityId` means that the agent wasn't sure: Routing chooses among the communities that this agent could have named |
| `savedOrder`, `goodbyeOrder` | Optional opaque order of the last recorded admission saved and the first successful goodbye. Missing on older items. Neither field is an acknowledgment of record storage. |
| `continuedFrom` | Only after a call: the id of the call that went on by text |
| `policyHash` | Only after a call: a fingerprint of the revision or draft of the call. A turn with another one fails with `conversation_not_found` |
| `createdAt`, `updatedAt` | UTC timestamps |
| `ttl` | At most 2,592,000 seconds (30 days, the default of the runtime); 86,400 seconds (1 day) in every deployed environment. Written on every update so expiry counts from the last turn |

Every agent that later continues the conversation sees all entries, including the tool results
of other agents and communities (feature 007). Prompts, layers, tool definitions, reasoning items,
tokens and provider bodies are never stored. The whole document is at most 512 KiB. The container
default expiry is `-1` so only items that carry their own `ttl` expire.

## Words of a call

When a person chooses **Switch to text** during a call, the backend stores the history of this call
as a new text conversation:

- **What:** the words of both speakers as text until the end of the call, also a sentence that was
  still unfinished, and the results of tools. Never audio.
- **From when:** from the moment the person presses the button. The words stay stored if the
  switch fails or if the call ends during it. Each try writes its own copy, and the
  page never gets the id of a failed one.
- **How long:** exactly as long as a text conversation, counted from the last turn. A failed try
  has no turn, so its time counts from the try. In every deployed environment that is 1 day.
  Backups can still hold the words until their retention ends, 7 days by default.
- **Who can go on:** only the person who talked, with the same revision or the unchanged draft.

A call without a switch stores nothing here.

## Conversations stored before version 2

Conversations stored before history version 2 are closed at the upgrade. A follow-up to one of
them starts a new conversation with a new id: the stream's first `conversation` event carries the
new id, the greeting follows, then the answer. The old document is never shown to an agent, is not
migrated and expires under its own `ttl`.

## Who can read it

Only the backend runtime identity accesses this container. In addition to item read, create
and replace, the recorder can execute `textOrder` within one partition using the existing
container grant. It never deletes or queries across partitions. The management service never reads it
and the browser never sees an owner key or stored entries. Requests address an item by owner key and
conversation id, so an unknown, expired or another manager's id all look the same to the caller.
Local key authentication is disabled on the account; access is by managed identity over a private
endpoint.

`textOrder` exists only together with the [storage of conversation records](conversation-records.md#the-two-values),
and the runtime calls it only while it records. Existing order markers survive ordinary saves without advancing.
This read-only procedure runs on the Cosmos primary, compares the supplied ETag and returns only that match
and bounded order markers. It cannot refresh expiry. Verify with a synthetic conversation and
a stale ETag when you [switch recording on](conversation-records.md#switch-on). A missing or
failing projection blocks uncertain recording, not
chat; restore the procedure and check recording losses. Do not replay history. Preserve the
procedure and stored evidence on rollback; stop if a plan would remove either.

## Retention and expiry

- Each conversation expires at most 30 days after its last turn, and after 1 day in every deployed
  environment (`text_history_ttl` in Terraform). Expiry is the only deletion path.
- Cosmos removes expired items in the background, and an expired item is not returned even before
  removal. A follow-up after expiry fails with `conversation_not_found` exactly like an unknown id.
- Backups are continuous; the account backup retention applies to stored text like any other
  item. Logical expiry is not a physical-erasure guarantee for backups.

## Emergency purge

Use only for a confirmed exposure or a legal request, with written approval from the security
owner and the service owner.

1. Identify the affected owner key from the permit actor key (never from conversation text) and
   record the request, approvers and time in the change record without copying any content.
2. Grant a named operator a temporary Cosmos data-plane role that allows delete on the single
   container. The runtime identity must never receive delete.
3. Delete the items in that owner's partition, then confirm a follow-up with an affected id fails
   with `conversation_not_found`.
4. Remove the temporary role assignment and record completion. Backups age out on their normal
   schedule.

## Failure and recovery

| Symptom | Behavior | Response |
|---------|----------|----------|
| Store unreachable or throttled | Follow-up requests fail closed with `history_unavailable` and no reply; a new conversation streams a reply and then ends with the same error as its last event, storing nothing | Restore the store or its private endpoint and role assignment; no data repair is needed |
| `/readyz` reports `history_store_unavailable` | The background check (about every 10 seconds) is failing or older than 30 seconds, so the instance leaves rotation | Check the history-store signals below, then the private endpoint and the runtime identity's role |
| Concurrent update on one conversation | `capacity_unavailable` with reason `work_busy` and the stored conversation unchanged | The caller retries the turn |
| Conversation exceeds 256 KiB | `limit_exceeded` with reason `conversation_context_limit` | Start a new conversation |
| Poisoned or unwanted conversation | Stored entries are only ever replayed as untrusted conversation, never as instructions; a handover or tool result cannot change an agent's tools or handovers | Start a new conversation; the old one expires after at most 30 days |
| Stored agent no longer allowed | The conversation restarts at Welcome with all entries kept and moves straight to Routing, without a new greeting | None |

## Signals and alert thresholds

Backend telemetry carries a content-free `history.store` event with outcome and `store_seconds`.
These are the thresholds to configure when alert delivery is approved. No alert definition is
created by feature 003, and the owner is the platform on-call named in the monitor configuration.

| Signal | Threshold | Response |
|--------|-----------|----------|
| History-store failure rate | Above 5% of `history.store` events for 5 minutes (warning); above 20% for 5 minutes (page) | Check Cosmos availability, throttling (429) and the private endpoint; confirm `/readyz` behavior on affected instances |
| History-store latency | p95 of `store_seconds` above 1 s for 5 minutes (the per-call budget is 2 s) | Check Cosmos autoscale ceiling and regional health; scale the ceiling only through the reviewed platform change |
| Readiness | Any instance reporting `history_store_unavailable` for more than 2 minutes | Treat as a store or identity fault, not an application fault |

Never copy conversation text into tickets, chat or logs while diagnosing. Use outcomes, counts and
durations only.
