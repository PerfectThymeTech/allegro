# Scaling, Limits and Recovery

## Scope and Qualification State

This runbook describes how the conversation runtime bounds admission, work and cleanup, and what an
operator does when an instance restarts or a dependency fails. It documents implemented local
behavior only. Real capacity, cost, Cosmos RU demand and provider limits are **pending live
measurement** (see [capacity](../capacity.md)); no default is invented. The call-era capacity,
owner-routing and planned-drain controls were removed with feature 003. See also
[conversation endpoints](../conversation-endpoints.md), [monitoring](monitoring.md),
[text history](text-history.md) and [private platform boundaries](platform-security.md).

```mermaid
flowchart TD
    Request[Text turn or voice start] --> Verify[Verify workload credential and signed permit]
    Verify --> Admit{Admission authority: one active test per manager, at most five slots}
    Admit -->|denied| Refuse[Fixed public error, nothing started]
    Admit -->|admitted| Run[Run within original deadlines and bounded queues]
    Run --> Close[Close: voice closure receipt, work disposed, text stored]
    Close --> Verify2{Cleanup evidence verified}
    Verify2 -->|yes| Release[Slot released]
    Verify2 -->|no or unknown| Hold[Slot stays occupied, no force-clear]
```

## Limits

| Limit | Value | Behavior at the limit |
|-------|-------|-----------------------|
| Active tests per manager | 1 | A second start is refused with `manager_busy` |
| Occupied slots in the authority item | 5, including slots with uncertain cleanup | Further starts are refused with `capacity_unavailable` |
| Admission deadline | 10 s from the signed permit | A late start is refused; the permit cannot extend it |
| Work item budget | 20 s per accepted text item (all model rounds of the turn, within the relay's 35 s per turn); 30 s per speech delegation (`RuntimeOptions.speech_work_seconds`, 10–60 s); at most one running and one pending | Excess work is refused, never queued without bound. After 2.5 s, or 4 s after words of GPT-Live, a speech caller hears a short remark in the language of the conversation. A work item that fails on its own (`model_unavailable`, `work_deadline_exceeded`, `work_busy`, `progress_unavailable`) reports `work_unavailable`, the caller hears "I could not finish that, please try again.", and the session stays open |
| Model request past its budget | The caller stops waiting; the request finishes in the background for at most 60 s from its start | A completed, incomplete or failed response or a provider refusal settles the attempt and the late reply is discarded; past 60 s the request is cut and settles once its client is confirmed closed. A request that failed without a definite provider outcome (no answer within its limit, a 5xx, a broken connection) is closed and settled at once, so that the other model can be asked; only if that close takes longer than 2 s does it settle 60 s after its start. One that was never sent settles at once. New model work in that session gets `work_busy` until then, except a speech delegation during the greeting's request: it waits for that request within its own budget and fails with `work_deadline_exceeded` if the budget runs out first. Cleanup that waited on it is retried when it finishes |
| Session lifetime and idle time | 600 s and 120 s since the last accepted user text or verified speech | A voice call ends; silence does not extend either. It asks a silent caller once whether they are still there and ends after another idle limit without a word, so it holds its slot for about two idle limits. If the caller asked for a moment, the question comes after at least 60 s: with a limit of 30 s, the call then holds its slot for about 90 s (see [idle time](../conversation-endpoints.md#idle-time)). A text conversation doesn't end: it holds a slot only while a message is answered, pauses after the idle time and goes on with the next message, until its [text history](text-history.md) expires |
| Cleanup | At most 10 s per close; volatile context cleared within 300 s | What GPT-Live or a model request did not confirm by then is closed or cancelled locally and the slot is released as `released_unconfirmed` (see [slot release](#slot-release-after-a-failure)) |
| Conversation context | 256 KiB (text turn over the limit gets HTTP 413 before streaming) | The turn fails; context is never trimmed silently |
| Voice frames | Control 8 KiB, PCM 1,920 bytes, one 64-message writer queue, Live frames 256 KiB | The frame or session is refused with the shared close codes |
| Text history | At most 30 days after the last turn, 1 day in every deployed environment; owner-keyed | Expires through item `ttl`; see [text history](text-history.md) |

The limits are enforced per request or session from signed data and the single authority item;
they are not CPU or fleet measurements. Add instances only after measuring real demand: slots are
global in the authority item, so extra instances do not raise the five-slot ceiling.

## Replicas in an environment

Each deployed app runs exactly **one replica** (minimum and maximum are both one). The reason is the session
model above: a voice session is one WebSocket owned by one instance, an instance restart loses its sessions
anyway, and the five slots are global in the authority item, so extra replicas do not raise capacity. A single
replica also keeps the test environment cheap and its behavior easy to reason about. A restart, a revision change
or a failed replica ends active sessions; the `replicas` alert fires when the count drops below one (see
[monitoring](monitoring.md)). The test console that uses these limits is a test tool for configurations, not a
call-handling feature, so the environment states no capacity target (Constitution Principle VI; see
[capacity](../capacity.md)).

## Voice Session Behavior

A voice session is one WebSocket owned by one backend instance. Admission is checked before the
upgrade completes; every later step (audio, delegation, context) passes an admission gate that
refuses a fenced, expired or stale-generation session before any dispatch. A slow or failed check ends the
call only when no check has succeeded for 5 seconds; a confirmed refusal ends it at once. Frames, queues and
credits are bounded in both directions. Timeouts end the session instead of waiting. Closing is
ordered: output is fenced first, the Live session closes and returns its closure receipt, owned
work is disposed, and only then does independent verification release the slot.

Shutdown fences new work and closes every session through the same ordered close, bounded to ten
seconds. There is
no reconnect: a dropped socket or a faulted provider session ends the test and the manager starts a
new one. The close always ends within 10 s and frees the slot: what the provider did not confirm
is closed or cancelled locally and recorded as unconfirmed (see
[slot release](#slot-release-after-a-failure)). The runtime ends a voice test after 10 s without any
frame from the browser, which streams capture audio and pings.

A voice start makes one Live attempt. If GPT-Live refuses it or its connection breaks before the
session begins, the runtime closes that connection, settles the attempt as unconfirmed and makes one
more, within the same 10 s (`test.live.second_attempt`, see
[diagnostic events](monitoring.md#diagnostic-events)). If that fails in the same way and the
environment has another voice model, that model gets one attempt, still within the 10 s
(`test.model.replaced`). While the first voice model counts as broken, the order is reversed: the
other model gets the two attempts and the broken one the last. So a voice start makes at most three attempts, and only one is open at a
time. Since feature 007 an agent change keeps the Live
session and its generation, so the slot holds one Live closure to settle at the end, whatever the
number of handovers. The Test page's "Mute input" and "Mute output" switches act only in the
browser (capture stops, playback is silenced); they send nothing to the runtime and change no
slot, generation or Live session.

## Slot release after a failure

Since feature 008 a failed test frees its slot within 30 s of the failure, without an operator
(FR-015). Four bounded mechanisms each cover one path:

1. **Bounded close with an unconfirmed release.** The close keeps its 10 s deadline. GPT-Live gets
   at most 5 s to confirm `session.closed`; then the runtime closes the socket itself (GPT-Live
   ends a session whose socket closes). A model request still running when the close's budget is
   spent is cancelled locally. The open attempts are settled with a `released-unconfirmed-`
   reference and the slot is released with cleanup evidence `released_unconfirmed`, which names
   what was not confirmed (`live`, `model`). `test.cleanup` records reason `unconfirmed`.
2. **Fenced but not released.** Fencing records `fencedAt`. Every replica sweeps the authority
   every 5 s and releases any slot fenced at least 20 s ago, and any slot of its own whose session
   ended locally 20 s ago when the store was unavailable during the close.
3. **Owner gone** (restart, deployment, crash). Each replica writes a heartbeat
   (`owners: {ownerId: seenAt}`) every 10 s while it holds a slot; every write it makes refreshes
   it too. Any replica's sweep fences and releases the slots of an owner not seen for 20 s. The
   runtime runs one replica, so after a restart the new replica releases the old one's slots. A
   graceful shutdown (SIGTERM) fences and closes within 10 s through mechanism 1.
4. **Faster failure detection.** The GPT-Live socket pings every 10 s (timeout 5 s). The voice
   endpoint treats 10 s without any client frame as a lost browser connection.

| Failure | Detected | Released by | Worst case |
|---------|----------|-------------|------------|
| Voice start fails | at once | close (1) | ≤ 10 s |
| GPT-Live connection lost or failing | ≤ 15 s (ping) or at once (read error) | close (1) | ≤ 25 s |
| End not confirmed by GPT-Live | 5 s after `session.close` | close (1) | ≤ 10 s |
| Model call fails | at once | close (1) | ≤ 10 s |
| State storage or the sign-in service gives no answer for less than 5 s | not a failure of a voice call: it goes on (`test.check` `recovered`). A text conversation ends only if its last confirmed state is 5 s old | — | — |
| No check succeeds for 5 s: state storage or the sign-in service | 5 to 6 s after the last successful check | close (1); if the fence or release write fails, the sweep (2) once the store is back | ≤ 25 s after the store is back |
| A write to the state storage that the call needs fails | at once, or when the time limit of the write is over | close (1); if the fence or release write fails, the sweep (2) once the store is back | ≤ 25 s after the store is back |
| Browser connection lost | at once (close) or ≤ 10 s (silence) | close (1) | ≤ 20 s |
| Restart or deployment | SIGTERM | shutdown close (1); otherwise heartbeat (3) | ≤ 10 s; ≤ 25 s after the last heartbeat |
| Failure during cleanup | at once | sweep (2) | ≤ 25 s |

A released slot is gone from the authority: any later write by the failed session fails with
`session_stale`, and its local fence stops new work. The limits are unchanged: one test per
manager, five slots. A slot whose capability (tool) attempt is still open is left alone, because a
tool call cannot be cancelled; it is released once the call settles. Each release after a failure
logs `test.slot` with the failure category, `by` (`close`, `sweep_fenced`, `sweep_owner`) and
`slot_release_seconds`; the [slow slot release](monitoring.md#slow-slot-release) alert fires above
30 s.

```mermaid
stateDiagram-v2
    [*] --> starting: reserve (permit)
    starting --> active: ready
    starting --> ending: start failed
    active --> active: idle limit, the caller is asked or has a requested moment
    active --> closing: next idle limit without a word / time limit / other server reason
    active --> ending: tester stops / failure / restart / broken connection
    closing --> ending: goodbye delivered, or closeBy reached
    closing --> ending: failure during the goodbye
    ending --> cleanup_pending: evidence written
    ending --> [*]: released (verified or released_unconfirmed)
    cleanup_pending --> [*]: released
```

In `ending`, `fencedAt` is set and the sweep releases any slot fenced 20 s ago. An owner whose
heartbeat is older than 20 s has its `active` slots fenced and released by the sweep.

## Instance Loss and Dependency Failure

| Situation | Behavior | Operator action |
|-----------|----------|-----------------|
| Instance restarts mid-session | The session and its volatile context are gone. The new replica's sweep fences and releases the old replica's slots 20 s after its last heartbeat (`test.slot` `by` `sweep_owner`, `failure` `restart`) | None. Never delete the item, force-clear a slot or replay work. |
| A slot is still held after a failed test (`manager_busy`, shown as "Another test is active or an earlier test is still being cleaned up", more than 30 s after the failure) | Should not happen since feature 008: the close or the sweep releases every failed test's slot within 30 s. The [slow slot release](monitoring.md#slow-slot-release) alert or a `test.admission.failure` with `error_code` `manager_busy` shows it | Treat it as a defect and report it with the `test.slot`, `test.cleanup` and `test.live.failure` events of the session. With the owner's approval, run `python -m caller_runtime.recovery` inside the runtime container to preview, then `--apply`. It applies the sweep rules (fenced 20 s ago, owner not seen for 20 s) plus the old rule (fenced and expired at least 5 minutes ago), settles open model or Live attempts with a `released-unconfirmed-` reference and releases with `released_unconfirmed` evidence. It never deletes the authority item, never touches a slot whose owner is alive and that is not fenced, and running it twice changes nothing. |
| Authority store unavailable or conflicting | Starts fail with `authority_unavailable` or `authority_conflict`. Running calls end with `authority_unavailable` when no check has succeeded for 5 seconds; nothing is assumed released | Find the cause in [`test.check`](monitoring.md#repeated-checks) and restore the store; do not bypass admission |
| Sign-in service gives no answer | Running voice calls and simulated callers end with `authority_unavailable` when no check has succeeded for 5 seconds | `test.check` says `sign_in_unavailable`: check the sign-in service and the network path to it |
| History store unavailable | `/readyz` returns 503 `history_store_unavailable`; text requests fail with `history_unavailable` and answer nothing without context | Restore the store; voice is unaffected |
| Model, Live or management gateway unavailable | The turn or session fails with a fixed public code and cleanup runs | Check the dependency and identity; do not retry an uncertain business action |
| Configuration refresh fails | Existing sessions keep their pinned revision; new starts revalidate the current publication inside the admission deadline | See [configuration updates](configuration-updates.md) |

## Pause and Rollback

Remove the instance from the load balancer by failing readiness or scale it down after active
sessions end or their deadlines pass; a shutdown closes and releases its sessions within 10 s, and
the sweep releases anything left 20 s after the last heartbeat. Roll back by deploying the previous
image; text history and configuration are versioned independently and are not rewritten by a
rollout.

### Runtime rollback across authority 1.1.0

The runtime reads authority schema 1.0.0 and 1.1.0 and writes 1.1.0. A runtime from before
feature 008 cannot read 1.1.0, so rolling the runtime back past feature 008 needs one manual
data-plane step. Constitution 2.3.0 (Principle VIII) allows it because it is documented here, has
an owner and is verified.

- **Owner**: the platform owner.
- **Preconditions**: no test is active. In the portal (below), the item's `slots` list is empty.
- **Manual step** (Azure portal): the Cosmos DB account of the environment → Data Explorer → the
  authority container `call-sessions` → the item with id and partition key
  `browser-test-authority-v1` → Delete.
- **Deploy** the older runtime image through the release workflow. It recreates the item empty at
  start.
- **Verify**: start one voice and one text test on the Test page; both reach ready and stop with
  cleanup complete.

The step is also listed as an administrative step in
[Terraform delivery](terraform-delivery.md#administrative-steps).

## Verification

```powershell
uv run --directory code/backend --locked --no-sync pytest tests/unit/test_admission.py tests/unit/test_recovery.py tests/integration/test_conversation.py tests/integration/test_slot_release_failures.py tests/load/test_slot_release_capacity.py -q
uv run --project code/tools --locked --no-sync python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked --no-sync python code/tools/scripts/verify_docs.py
```

These controlled-double tests prove the bounds and ordering above; they do not qualify real Cosmos
consistency, provider behavior, instance loss or measured capacity. Those remain gated by
[live environment status](../acceptance/live-environment.md) and [release gates](../acceptance/release-gates.md).
