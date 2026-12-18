# Capacity and Cost Qualification

## Statement for the `int` environment

The first internal test environment (see [Environments](environments.md)) has **no capacity target**. Each app runs
one replica, the data store is serverless, and the admission limits above (one active test per manager, five
occupied slots) bound the load a tester can create. The environment exists to prove that the deployed apps start,
authenticate, converse and recover; it is not sized or priced for traffic. Do not use any number from it as a
forecast for a production environment. The test console is a way to try a configuration, not a call-handling
feature, so it carries no throughput promise.

## Greeting (feature 006)

Each new text conversation and each new voice session makes **one extra bounded model call**: the
Welcome agent writes the greeting with low reasoning effort, at most 256 output tokens and no
tools. It runs after `ready`, outside the admission budget, so it never delays or refuses
admission. Voice cancels it at 5 seconds and speaks nothing late; text waits at most 4 seconds and
then sends the fixed fallback. At most one greeting request is in flight per session.

| Target | Declared | Local load test (synthetic latency up to 3 s) | int measurement |
|--------|----------|-----------------------------------------------|-----------------|
| Voice: first greeting audio after `ready` | 5 s for at least 90 % of silent sessions (SC-001) | 5 concurrent sessions at the 5-slot limit: all within 5 s | **Pass** (T091, 2026-11-19): 29 of 30 sessions within 5 s (96.7 %), p50 2.4 s, p90 3.0 s; the one miss was cancelled at 5.0 s (`deadline`) and nothing was spoken late. Query in [monitoring](runbooks/monitoring.md#greeting-spoken-parts-and-progress-events) |
| Text: greeting after the open request | 5 s | 5 concurrent conversations: all within 5 s | Pending |
| Slow or failing Welcome agent | Voice cancels and logs `deadline`; text streams the fallback | All 5 voice greetings cancelled, nothing spoken late, sessions still answer; all 5 text conversations got the fallback within 5 s | Pending |
| Slots and cleanup | Unchanged by greetings | No extra refusal; every slot released after the sessions end; no greeting request left in flight | Pending |

The local results come from `code/backend/tests/load/test_greeting_capacity.py`, which uses the
test doubles and a fixed latency list (0.3, 0.9, 1.5, 2.2 and 3.0 seconds). They prove the bounds
and the failure behavior, not model latency on int. The voice int measurement covers the voice
sessions on `int` from 2026-11-13 to 2026-11-19 (images up to `sha-d3aa69d`).

## Shared history and handovers (feature 007)

Every agent now continues from the whole conversation, and a handover costs **one model step per
agent on the path** (Routing, then an entry agent, then perhaps a colleague), inside the existing
work budget (20 s text, 30 s speech) and step limit (8). Each step's input is the shared history,
so the input size per turn grows with the conversation until condensing (above 192 KiB, one
extra bounded call of at most 2,048 output tokens) brings it below 128 KiB. A voice delegation
may wait up to `CALLER_TRANSCRIPTION_WAIT_SECONDS` (0.5 s by default) for its transcript.

| Measurement | Declared | Local load test | int measurement |
|-------------|----------|-----------------|-----------------|
| Answer after a handover (SC-005 target) | Starts within the work budget: no `work_deadline_exceeded`, no `refused_budget` | 5 concurrent voice sessions at the 5-slot limit, each with three handovers, one refused handover, one condensing and one slow transcript: every answer within the budget, no `refused_budget` | Met: 67 handovers in the acceptance runs, all applied; no `work_deadline_exceeded`, no `refused_budget` |
| Handover delay per path and modality (SC-005) | Recorded, no threshold: p50 and p90 of `handover_seconds` by `path` and `kind` | Measured with the doubles only (no model latency) | Voice: routing 2.89 / 4.11 s (n = 14, max 6.89), direct 2.25 / 2.34 s (n = 2), peer 1.74 / 2.35 s (n = 3), lifecycle 1.14 / 1.88 s (n = 2). Text: routing 2.83 / 3.37 s (n = 13), direct 2.50 / 3.22 s (n = 4), peer 2.66 / 2.84 s (n = 2) |
| Input size per turn | Recorded: `test.history` `history_kib` range at each handover | Below 16 KiB in the load test | Below 16 KiB at all 67 handovers; model input per call p50 974 / p90 1,440 tokens (voice), 920 / 1,116 tokens (text), at most 1,662 |
| Cost per conversation | Recorded: `input_tokens` and `output_tokens` of `test.usage` per conversation, handovers and condensing included | Not measured (doubles) | About 7,800 input and 250 output tokens per voice conversation (15 conversations, 125 calls), plus 63 s of GPT-Live audio on average (12 confirmed closes); about 6,600 input and 280 output tokens per text conversation (12 conversations, 87 calls). No condensing ran. Token counts only, no prices |
| Slots and Live attempts | Unchanged: one slot and one Live attempt per voice session, released after verified cleanup | No extra admission refusal; every slot released; one `session.start` per session | One Live attempt per session. Two of 15 voice sessions held their slot after Stop because GPT-Live did not confirm the close; released by recovery, automatic with #65 |

The local results come from `code/backend/tests/load/test_handover_capacity.py`. The queries are
in [monitoring](runbooks/monitoring.md#handover-delegation-and-history-events). The int
measurements come from the acceptance runs on 2026-11-26, 09:04–12:00 UTC, images
`sha-54b2201` (p50 / p90).

**Follow-up criteria for a dispatch step (option A of R1).** Measured in the acceptance runs
(T087, [review](../specs/007-shared-conversation-history/checklists/review.md)):

- the added handover delay per path and modality: 1.1–2.9 s at p50 and up to 4.1 s at p90 per
  path (table above); the slowest single handover took 6.9 s (voice, routing);
- wrong destinations and repeated questions: none in the 16 runs possible on int (A6 needs a
  reviewed tool); one text repeat of A1 stayed with Billing Desk instead of handing over;
- voice requests rejected as unclear: 10 of 32 delegations (`invalid_input`), 7 of them with the
  caller's transcript still incomplete after the 0.5 s wait (the 2 s wait of #62 was not yet
  applied).

None of these calls for the dispatch step now; the unclear voice requests are re-measured with the
2 s wait.

## Slot release, waits and goodbyes (feature 008)

Feature 008 adds writes to the test authority and a little model use per voice call:

| Source | Rate | Kind |
|--------|------|------|
| Owner heartbeat | One authority write every 10 s per replica while it holds at least one slot | Cosmos conditional replace (Strong) |
| Release sweep | One authority read every 5 s per replica; a write only when it releases a slot | Cosmos read, rare replace |
| Idle renewal while busy | One authority write every 10 s per voice session while a request, a greeting, a goodbye or output is in progress | Cosmos conditional replace |
| Idle renewal on caller speech | One authority write per caller turn (unchanged) | Cosmos conditional replace |
| Spoken remarks during a wait | The first after 2.5 s, then one every 10 s, at most 10 per request | GPT-Live commentary (output audio only); no text-model call |
| Goodbye at a server-side end | One Goodbye-agent request per ended call (low reasoning effort, at most 256 output tokens, 5 s) | Text model |

At the five-slot limit with one replica this is about 0.1 heartbeat writes, 0.2 sweep reads and up to
0.5 idle-renewal writes per second, well within a serverless Cosmos container. A failed test frees its
slot within 30 s, so a broken session no longer blocks capacity until a manual recovery.

| Measurement | Declared | Local load test | int measurement |
|-------------|----------|-----------------|-----------------|
| Slot release after failures (SC-001) | Every slot of a failed test free within 30 s | 5 concurrent voice tests failing in five ways: every slot released, `slot_release_seconds` at most 30, no admission refusal, five new tests start | Pending (T100) |
| Waits and goodbyes at the limit | No extra refusal; every slot released | 5 concurrent voice tests waiting on held requests with remarks, all ended together by a server-side goodbye (`closing`): five `test.wait` `closing`, five `test.session.end`, every slot released, five new tests start | Pending (T101, T102) |

The local results come from `code/backend/tests/load/test_slot_release_capacity.py`.

## Test voice recordings (feature 122)

These are incremental checks against unrecorded tests at the existing five-slot limit,
not a production capacity promise.

### Local evidence, 2026-12-15

Linux, Chrome, synthetic PCM, in-process applications and storage doubles. The tests
assert bounds, not exact timing distributions. **Neither result qualifies deployed `int`.**

| Check | Observed result |
|---|---|
| [Playback render probe](../code/management/tests/browser/test_recording_playback.py) | 21/21 starts rendered their first sample within 2 s. Caller, assistant and mix each started at 0, 5 and 10 s with silence and 20 ms later with tone. All 9 audible starts produced nonzero output within the same 2 s. All 9 short gaps preserved 480 samples; three additional seeks at 2,920 ms preserved 50,400 silent samples (2.1 s) before the next tone. A deliberately delayed mixed start missed both deadlines as expected; it is a negative control, not a normal start. |
| [Five-slot comparison](../code/backend/tests/load/test_recording_capacity.py) | One unrecorded and one recorded batch of five actors with the same simulated greeting delays. Nearest-rank p95 from `ready` to first received audio frame differed by at most 10%. Each batch delivered 40/40 frames in each direction (0 percentage-point loss difference). This measures the wire, not speaker output. |
| Failure and recovery | Five blocked finalizers held recording capacity while ten more calls proceeded unrecorded. Five storage failures did not prevent call completion; the next five recorded again. All 17 local capacity and [fault tests](../code/backend/tests/integration/test_recording_failures.py) passed. |

### Authorized deployment measurements — pending

After protected deployment, Operations verifies the images, permissions, quotas, audit and
alerts. The test lead runs the [qualification protocol](../specs/122-test-voice-recordings/quickstart.md)
using synthetic input only. Record date, region, image digests, revision, devices, model,
network, attempts, timeouts and failures alongside the aggregates below. Do not retain clips.

- **SC-003 — pending.** For each track and mix at early, interruption and late offsets, use
  silent and audible starts. On one client clock time uncached initiation to the first sample
  actually rendered (including zero), and separately to audible output. Require every first
  sample within 2 s and, for audible starts, nonzero output within those same 2 s. Report
  counts, failures and maxima separately. Inspect the expected tone position after silence
  longer than 2 s. HTTP first byte, decoded buffers and idle device time do not count.
- **SC-004 — pending.** Alternate ten batches per condition (off/on), five distinct actors
  at once, 50 calls per condition. Hold inputs and environment fixed. Measure `ready` to
  first audible greeting on each client. Report both nearest-rank p95 values and require
  `abs(on / off - 1) ≤ 0.10`. Per direction report missing/expected frames excluding intentional
  silence and cancellations; the absolute difference must not exceed 0.1 percentage points.
  Report failed starts too. Stop on privacy, slot or audit failures; delete the recordings,
  verify absence and audit, and [disable capture](runbooks/recordings.md) on regression.

### Resource and cost checks

Each replica permits five recording workers including finalizers and five management media
requests. Each recorder queues at most 512 frames and 256 KiB PCM; each track stops at
28 MiB compressed or 600 s. Five-second paired windows yield about one append/s for five
continuous calls, plus starts and finalization (at most 122 writes per full call, under
96 MiB per object with headers and indexes). Overload stops recording, not the call.
The environment owner must price observed stored bytes per call × daily volume × retained
days (30 plus deletion lag), read/range, list, write and delete transactions, private endpoint
traffic, encoder and decoder CPU, audit RU including checkpoints, diagnostics and alert
ingestion. Include one cross-partition `call-audit` existence query per bound management
replica per minute (one scalar result at most, two-second deadline). Measure RU and latency
as the partition count grows. Check throttling, memory, model session quota and workspace
cap under load.
Recording adds no model requests or telephony allocation. Prices and deployed headroom are pending.

## Current State

Actual model cost per turn and per Live voice second, Cosmos RU demand, deployed instance and
session ceilings and safe admission limits are **pending live measurement**. No invented cost,
region, legal retention or quota default is accepted. Local control runs with synthetic latencies
are not production capacity or a billing estimate.

| Required measurement | State | Release obligation |
|----------------------|-------|--------------------|
| Text model cost per turn | Pending | Actual approved Foundry deployment usage and cost |
| Live voice cost per second and context-window usage | Pending | Approved GPT-Live usage records (`voice_seconds` snapshots are control evidence only) |
| Cosmos RU per authority and history read/write, throttling and retention | Pending | Owned-container Strong authority operations and failure behavior under measured load |
| Text history storage growth | Pending | Measured item size and the 30-day expiry effect on the `text-conversations` container |
| Instance and long-lived socket limits | Pending | Measured voice sessions per instance against the authority's five occupied slots |
| Voice and text turn latency and admission | Pending | Approved live samples, not HTTP means or virtual timing |
| Monitoring and log ingestion budgets | Pending | Approved daily cap, actual ingestion, retention and on-call delivery |

Admission allows one active test per manager and at most five occupied slots in the shared
authority item; an ambiguous write keeps a slot occupied until cleanup is verified. See
[conversation endpoints](conversation-endpoints.md) and [text history](runbooks/text-history.md).

Measure only after separately authorized qualification and live execution. Record approved
environment, image and review references and safe aggregate results without conversation
content, credentials or invented prices. Missing measurements block release but do not prevent
local deterministic development. [Live environment status](acceptance/live-environment.md) and
[release gates](acceptance/release-gates.md) remain the authoritative pending classifications.
