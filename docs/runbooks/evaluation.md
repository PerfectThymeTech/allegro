# Evaluation storage, retention and recovery

Evaluation on-call owns the API, maintenance, audit delivery and deletion evidence.
Platform operations owns the network, storage and alert routing. The directory administrator
owns [role changes](terraform-delivery.md). Escalate suspected caller data to the privacy
owner immediately. Never put content, tokens, object addresses or keys in a ticket.
This procedure does not authorize a deployment, role assignment, live test or real data.

## Respond to an alert

Use the environment, UTC window, event name, outcome, correlation ID and available trace ID.
Check `/healthz` for process liveness and `/readyz` for Cosmos control, records, audit and
Blob availability. Invalid policy or signing configuration prevents startup. Do not open
public access or switch to a storage key to troubleshoot.

| Alert routed to evaluation on-call | Trigger | First response |
| --- | --- | --- |
| Purge | Any `evaluation.purge.failure` or `evaluation.purge.late` | Page immediately. Check oldest original deadline, storage availability and scheduled executions. |
| Heartbeat | No `evaluation.scheduled.heartbeat` in five minutes | Page immediately. Check job start, image, identity, exit status and log ingestion. An API heartbeat is not a substitute. |
| Audit | Any `evaluation.dependency.audit` | Page immediately. Check create permissions, pending intents and projection recovery. Do not bypass audit. |
| Failures | API errors or dependency failures above 1% of requests in five minutes | Separate store, audit and Blob events; check timeouts, throttling and private DNS. |
| Latency | p95 above two seconds over five minutes | Check metadata requests, payload pressure, throttling and available replicas. |
| Capacity | Above 80% of item or count limits, 20 GiB logical partition or 5 PiB storage budget | Pause growth and preserve headroom for audit and cleanup. Check quotas with platform operations. |

The capacity check uses hourly account bytes and per-container Cosmos usage as a
conservative bound on a partition. Verify actual partition headroom and the current
subscription limit before increasing capacity. Never drop audit or reset timestamps.

## Delete and verify

1. Eligible synthetic and non-personal data remains until deleted. An editor deletes an
   asset or dataset version by ID. A draft owner can discard a draft. Check the tombstone,
   version number, counts and one metadata-only outcome. A hidden list item is not proof.
2. Restricted originals are inaccessible immediately. At first storage plus 89 days,
   block pins and retain only structured expiry information. The original clock survives
   staging, copying and retries. No run, lease or outage extends the day-90 deadline.
3. Verify removal through the service's cleanup and inventory checks, including staged
   text, transcripts, audio, copies and legacy results. Ordinary shared objects survive
   until their last eligible reference is gone; expiry applies across references. Require
   confirmed absence, not a timeout, failed authorization or an unavailable container.
   Check that versions, snapshots, backups and soft delete have not retained originals.
4. Retain only the opaque entity/version IDs, correlation, timestamps, counts, deadline,
   verified outcome and audit reference. Escalate any unverified deletion immediately;
   if the deadline is threatened, notify privacy and platform owners and keep the incident
   open until inventory and audit agree.

## Recover from an outage

The API starts a primary pass on startup and wakes on changes and deadlines. The separate
job runs the same image with `purge` every five minutes, even if the API is unavailable.
Check both identities' container grants, endpoint DNS and vault key rotation. Restore the
private path first. Keep real access denied and stop new writes if audit cannot recover.
Under incident change control, restart the compatible job and watch it reclaim abandoned
staging, resume pending deletions and drain the durable audit outbox. Check that a retry
neither duplicates audit events nor resurrects content. Verify the next scheduled heartbeat
and repeat the inventory check before reopening writes. Never restore expired data from
a snapshot or treat the age-based Blob lifecycle policy as proof of removal.

## Separately authorized release checks

1. After [offline checks](../testing.md#evaluation-foundation), review the protected
   [Terraform plan](terraform-delivery.md) against the commit, environment and artifact
   hash. Reject public ingress, shared keys, geo-replication, recoverable Blob copies,
   store replacement, unscoped grants, CI data access or AI dependencies. Verify Sweden
   Central, private DNS, service identities, management-only signing key access and the
   action group. Apply only a separately approved saved plan.
2. With a reviewed image digest and management still unbound, verify private resolution
   and identity access from each workload. Confirm the API and job share the digest but
   not identities. Verify alert delivery, liveness and readiness. Use synthetic fixtures
   to measure bounded uploads, audit lag, p95 metadata latency and deletion throughput
   under throttling. A full 2,000-case audio version can reach 57.6 GB. Verify a stalled
   primary, failed deletion, restart and independent recovery within the original deadline.
3. Only after those checks, review the new management fingerprint and enable
   [the client binding](../environments.md#private-evaluation-settings). Rehearse a
   version pin, replay and deletion. For rotation, retain the old public key under
   `evaluation_previous_public_keys`, change `key_id`, review the new fingerprint and
   remove the old key only after old replicas and outstanding assertions are gone.
4. Roll back management first, with its matching fingerprint and binding. Then revert
   the API and job to a compatible reviewed digest. Keep the stores, manifests,
   deletion state and a working purge schedule. Do not remove the digest to roll back,
   restore a model-enabled build or re-enable access to restricted inputs.

Record synthetic evidence separately from any provider qualification. T033 has **not**
passed; [#252](https://github.com/PerfectThymeTech/allegro/issues/252) owns that work.
