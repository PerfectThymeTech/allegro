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
agent on the path** (Routing, then the agent it chooses, since feature 587 directly the best-fitting
one of a community, then perhaps a colleague), inside the existing
work budget (20 s text, 30 s speech) and step limit (8). Each step's input is the shared history,
so the input size per turn grows with the conversation until condensing (above 192 KiB, one
extra bounded call of at most 2,048 output tokens) brings it below 128 KiB. A voice delegation
whose transcript misses words may wait up to `CALLER_TRANSCRIPTION_WAIT_SECONDS` (0.5 s by
default) for them; a complete one doesn't wait.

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

None of these calls for the dispatch step now. The check that rejected unclear voice requests is
gone ([#551](https://github.com/PerfectThymeTech/allegro/issues/551)): the active agent gets every
request with words and asks back itself, so the rejections are not measured again.

## Slot release, waits and goodbyes (feature 008)

Feature 008 adds writes to the test authority and a little model use per voice call:

| Source | Rate | Kind |
|--------|------|------|
| Owner heartbeat | One authority write every 10 s per replica while it holds at least one slot | Cosmos conditional replace (Strong) |
| Release sweep | One authority read every 5 s per replica; a write only when it releases a slot | Cosmos read, rare replace |
| Idle renewal while busy | One authority write every 10 s per voice session while a request, a greeting, a goodbye or output is in progress | Cosmos conditional replace |
| Idle renewal on caller speech | One authority write per caller turn (unchanged) | Cosmos conditional replace |
| Question to a silent caller | One or two authority writes per question, one question per silence; the call then holds its slot for about one more idle limit. During a requested moment (60 s), one more write before each idle limit | Cosmos conditional replace, GPT-Live commentary; no text-model call |
| Spoken remarks during a wait | The first after 2.5 s (4 s after words of GPT-Live), then after 5, 6, 7 and 8 s without a word, at most 10 per request | GPT-Live commentary (output audio only); no text-model call |
| Goodbye at a server-side end | One Goodbye-agent request per ended call (low reasoning effort, at most 256 output tokens, 5 s) | Text model |

At the five-slot limit with one replica this is about 0.1 heartbeat writes, 0.2 sweep reads and up to
0.5 idle-renewal writes per second, well within a serverless Cosmos container. A failed test frees its
slot within 30 s, so a broken session no longer blocks capacity until a manual recovery.

| Measurement | Declared | Local load test | int measurement |
|-------------|----------|-----------------|-----------------|
| Slot release after failures (SC-001) | Every slot of a failed test free within 30 s | 5 concurrent voice tests failing in five ways: every slot released, `slot_release_seconds` at most 30, no admission refusal, five new tests start | Pending (T100) |
| Waits and goodbyes at the limit | No extra refusal; every slot released | 5 concurrent voice tests waiting on held requests with remarks, all ended together by a server-side goodbye (`closing`): five `test.wait` `closing`, five `test.session.end`, every slot released, five new tests start | Pending (T101, T102) |

The local results come from `code/backend/tests/load/test_slot_release_capacity.py`.

## Conversation records (feature 118)

**Local qualification, 2026-12-15.** This tests the recorder, not admission capacity.
It does not raise the five-slot `int` limit, add telephony, change model quotas or
authorize production traffic. Follow the [quickstart](../specs/118-conversation-records/quickstart.md);
run [the load suite](../code/backend/tests/load/test_record_capacity.py) with pytest `-s`
to see the measurements. The full CI application test step discovers it under `tests/load`
without the quick-tier filter. Use the locked environments and synthetic data only.

### Write demand and cost

The actual writer used a shared conditional Cosmos double and virtual UTC/asyncio time
(10 ms steps). Each replica permits 256 pending snapshots, four in flight and at most
10 write attempts per rolling second. Each dispatch has two seconds including one possible
retry. Queue age is bounded at 20 seconds; earlier liveness deadlines take priority.
Shutdown drains for at most ten seconds. Combined peaks below merge both replicas'
timestamped attempts in every rolling `[t,t+1s)`, **including retries**.

| Workload | Nominal writes/s | Commits | Retries | Peak attempts/s | Max sampled backlog | Drops |
|---|---:|---:|---:|---:|---:|---:|
| Four cycles, 120 pairs | 16 | 1,920 | 2 | 16 | 0 | 0 |
| Seven cycles, 300 pairs (overload only) | 22 | 5,877 | 2 | 20 | 365 | 113 |

At steady state each replica carried 25 voice and 25 text sessions. Sessions lasted 50 s;
one voice and one text session were replaced per second, alternating replicas. Each replica
encountered one injected throttle. Backlog counts queued and in-flight work across both
replicas at one-second samples during steady traffic, not instantaneous occupancy.
Overload loss varies with scheduling and checkpoint coalescing. **Seven cycles do not
qualify** at the 20/s cap; both writers were empty within 22 simulated seconds
of stopping traffic (20 s queue age plus 2 s dispatch). The 5,879 attempts included
two throttles and no lost conditional writes in this run.

During that sustained overload, the text service drove the scheduled transitions
instead of adding traffic. All 2,400 synthetic turns matched recording-disabled
controls: the same event sequence, answer and one model submission per turn.
Each completed by the first one-second sample after its reply was released.
All 300 paired voice sessions ran the WebSocket handler, with test-only admission
and a synthetic Live segment. Only the enabled handler submitted each session
to the writer. The two sides matched on the ordered WebSocket stream (apart from
generated correlation IDs), including credits, transcripts, binary output, `ended`
with complete cleanup and a normal close. Each side forwarded 15,000 synthetic
capture frames (one per session-second), submitted 300 greetings and 15,000
delegated requests and streamed 15,300 replies. These checks do not measure
model latency or physical audio playback.
The separate full-queue latency test below does not measure sustained overload.

**Loss accounting.** The harness matches offered turns and checkpoints to committed
versions, not write attempts. A failed admission and its dependent snapshots count
once. A pending checkpoint replaced by a newer one is not lost. A completed sweep
that found newer evidence does not require a write. A separate race test submitted
two checkpoints: the second superseded the first and failed twice with 503. A
competing sweep lost to the normal final. The result was one loss, not three.
The harness compares these totals with the `caller.records` drop count read from
the in-memory OpenTelemetry reader.

- In the Windows run with integer clock ticks, 2,587 of 2,700 turns/sessions
  had their result committed during overload. Of 1,053 periodic offers, 282
  were superseded and 69 belonged to failed creates. All 702 remaining
  checkpoints committed. All 13 sweeps completed, one committing a change.
  The metric matched **113** lost turns/sessions, with no other losses.
- In each of five matched runs with 24 text turns and one voice session, the
  independently observed losses and the metric agreed: **0** healthy, **5**
  delayed (3 s), **4** failing (503) and **2** recovering. The separate
  prefilled queue lost **166** of 282 turns/sessions, including the preload.

| Per conversation, excluding retries | Successful writes | Cumulative committed bytes |
|---|---:|---:|
| Voice: create, checkpoints at +10/20/30/40 s, final | 6 | 7,330–7,352 |
| Text: create, wait at +2/14/26/38 s, run at +12/24/36/48 s, goodbye | 10 | 12,965–13,001 |
| Separate short text fixture: create, two reopens, three waits, three idle closures | 9 | 11,934 |

Bytes sum compact UTF-8 JSON versions including the double's timestamp and ETag, not
wire bytes or retained storage. The short fixture incurred one additional retry (10 attempts).
Budget one create per admission, one resume per reopen, one final per active interval,
at most one checkpoint per ten active seconds, one write per running/waiting transition and
one necessary extra waiting snapshot per interval if not already covered. No per-event
writes. Each document is bounded at 32 KiB. Model last calls are separate, at most one
write per model per replica per minute. Recording adds no model dispatch or tokens.

- **Visibility:** with 200 ms simulated propagation, maximum age from `lastCheckpointAt`
  to visibility was 10.31 s (including finals). No running evidence expired prematurely.
  Competing reads and sweeps also checked dispatch, commit and propagation delays separately:
  visibility must precede the previous 30 s deadline. The late-visibility control detected
  a restart despite timely commit. Waiting text uses its idle deadline instead.
- **Bursts:** 100 simultaneous creates peaked at 20/s and drained through commit in 5.4 s;
  100 simultaneous ends separately peaked at 20/s and drained in 5.4 s. Both were below
  the 20 s drain limit with no loss. Healthy sessions ended once per interval.

### Caller and read latency

**Current budget (amended 2026-12-21).** The median paired p95 increase must be at most
**3 ms/turn** and **0.1 ms/frame**, with five matched pairs per mode on each of Windows and
Linux for the exact revision ([decision and evidence](../specs/118-conversation-records/research.md#r9-turn-latency-budget-of-3-ms)).
Because a busy runner only adds time, the test repeats this measurement up to six times per
mode, prints every round and passes once one round meets both limits; caller parity, exact
losses and all other checks must hold in every round.
The methodology and stored format are unchanged. The results below are kept as recorded:
the dated results before 2026-12-21 were judged against the earlier 1 ms/turn limit. First
activation also needs production-representative evidence against both budgets.

**T065 after releasing completed model runs (2026-12-26): qualified on hosted Linux and Windows.**
Both hosted jobs ran the whole backend suite at `1cc03bb`, including the unchanged T065 test with
its 3 ms/turn and 0.1 ms/frame limits, exact losses and caller parity in all five modes:

| Platform | Backend suite | T065 |
|---|---|---|
| [Linux](https://github.com/PerfectThymeTech/allegro/actions/runs/51880289489/job/160398132706) | 1927 passed, none skipped | Passed |
| [Windows](https://github.com/PerfectThymeTech/allegro/actions/runs/51880977247/job/160400004739) | 1927 passed, none skipped | Passed |

The hosted jobs don't print the 25 paired differences of a passing run, so no hosted medians or
spreads are given here. Copilot accepted these runs without them, under @marvinbuss's standing
instruction ([decision](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-8083018980)).
The Windows job itself is red: its test step passed, but
`test_owned_command_reaps_workers_before_disposal[failure]` failed later, in the dependency audit
step. That failure also occurs on `main` ([#344](https://github.com/PerfectThymeTech/allegro/issues/344)).
These runs use test doubles, so they don't replace the production-representative evidence
needed before first activation.

**Local Linux measurements.**
Revision `8e83901` frees each completed model run at once instead of leaving it to the
garbage collector, whose pauses landed inside measured turns
([cause and comparison](../specs/118-conversation-records/research.md#r10-release-finished-model-runs)).
Five local runs used a shared four-CPU Linux host with CPython 3.15.2:

| Run | Result | Highest turn median (ms) | Turn pairs above 3 ms |
|---|---|---:|---|
| Full backend suite, nothing else running | Passed | 1.5485 | 0 of 25 |
| T065 only, whole suite collected, two runs | Passed | 1.9099 | 1 of 50 (4.6129, full queue) |
| T065 only | Passed | 1.6963 | 1 of 25 (6.2192, delayed) |
| Full backend suite while other checks ran | Failed: delayed, failed and full queue | 17.1385 | Not counted |

The failed run shared the host with a security scan and other commands, and its pairs ranged
from -26.7 to 59.8 ms. The same suite passed once it ran alone, so run T065 on an otherwise
idle host. The table shows the full suite running alone. Values are enabled minus disabled
p95 in seed order, with spread equal to maximum minus minimum.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 1.2697, 1.5539, 1.0982, 2.2046, 1.5485 | 1.5485 | 1.1065 |
| Healthy / frame | -0.0030, -0.0035, -0.0072, -0.0096, 0.0038 | -0.0035 | 0.0134 |
| Delayed 3 s / turn | 1.8993, 1.5451, 1.1154, 1.5193, 1.7008 | 1.5451 | 0.7838 |
| Delayed 3 s / frame | -0.0041, 0.0077, 0.0009, 0.0076, -0.0088 | 0.0009 | 0.0165 |
| Failed / turn | 1.8649, 1.6982, 1.0007, 1.2710, 1.5259 | 1.5259 | 0.8642 |
| Failed / frame | 0.0024, -0.0039, -0.0028, -0.0033, 0.0029 | -0.0028 | 0.0067 |
| Recovering / turn | 1.9242, 1.5982, 1.4204, 0.7997, 1.4234 | 1.4234 | 1.1245 |
| Recovering / frame | 0.0023, 0.0016, 0.0090, 0.0115, 0.0092 | 0.0090 | 0.0098 |
| Full queue / turn | 1.1328, 1.5368, 1.6387, 1.9410, 1.4435 | 1.5368 | 0.8082 |
| Full queue / frame | 0.0077, 0.0123, 0.0093, 0.0158, 0.0099 | 0.0099 | 0.0081 |

**T065, 2026-12-18: not qualified.** The [Ubuntu baseline at `7077972`](https://github.com/PerfectThymeTech/allegro/actions/runs/50301363257/job/155155907933)
missed all five turn limits. The Windows candidate freezes accumulated answer/work
facts at each snapshot, reuses unchanged facts and avoids scanning unexpired
release rows when appending a reservation. It still validates each authority
response, retains the original storage format and keeps every read and write.
The two runs below are on different hosts and revisions, **not** an A/B comparison.

**T065 post-main merge rerun (Linux, 2026-12-18): not qualified.** Revision
`7f24b9b` (including Constitution 7.0.0) reproduced all 25 caller pairs and exact
loss behavior. The local candidate missed every turn median: healthy 1.791864 ms,
delayed 2.267489 ms, failed 2.119633 ms, recovering 2.358057 ms and overloaded
2.560890 ms. Frame medians were 0.008606, 0.009297, 0.009096, 0.011542 and
0.007464 ms. This Linux result does not qualify T065 and does not replace the
required Windows and Linux matrix or the unchanged 1 ms/turn and 0.1 ms/frame
limits.

Each cell lists enabled minus disabled p95 in milliseconds in seed order, then
the median and range width. Each side used 24 composed text turns and 240 voice
frames. Windows used CPython 3.15.2 on the first 12 logical processors of a
shared host. The wide spreads preclude attributing a change in p95 to the patch.

| Mode / path | Ubuntu baseline: five deltas; median / spread | Windows candidate: five deltas; median / spread |
|---|---|---|
| Healthy / turn | 5.2460, 7.6541, 2.6397, -0.5127, 6.8642; 5.2460 / 8.1668 | 219.9848, 106.1749, 340.0804, -147.3173, 42.4901; 106.1749 / 487.3977 |
| Healthy / frame | 0.0006, 0.0049, 0.0022, 0.0009, -0.0015; 0.0009 / 0.0064 | 0.0990, 0.0438, 0.9286, -0.4516, 0.0266; 0.0438 / 1.3802 |
| Delayed 3 s / turn | 1.7853, 4.7528, 2.6489, -0.8537, 0.4247; 1.7853 / 5.6065 | 31.0915, 119.2446, -6.2836, -52.1119, -107.5237; -6.2836 / 226.7683 |
| Delayed 3 s / frame | 0.0014, 0.0095, 0.0011, 0.0011, -0.0028; 0.0011 / 0.0123 | 0.2312, 0.5787, 0.1726, -0.1889, -0.3170; 0.1726 / 0.8957 |
| Failed / turn | 4.4923, 3.1359, 0.9080, 1.2552, -8.0625; 1.2552 / 12.5548 | 2.4659, -131.4654, -6.5564, 79.0270, -30.1201; -6.5564 / 210.4924 |
| Failed / frame | 0.0070, 0.0035, -0.0020, 0.0001, -0.0053; 0.0001 / 0.0123 | 0.1842, -0.2944, 0.1990, 0.1239, 0.0228; 0.1239 / 0.4934 |
| Recovering / turn | 2.0968, 0.2501, 2.9887, 1.8372, 3.3456; 2.0968 / 3.0955 | -12.2462, 30.3312, 108.5895, 29.5745, -21.2962; 29.5745 / 129.8857 |
| Recovering / frame | 0.0001, 0.0023, 0.0052, 0.0045, 0.0116; 0.0045 / 0.0115 | -0.1895, 0.1134, -0.3812, -0.3978, -0.2028; -0.2028 / 0.5112 |
| Full queue / turn | 1.1913, 1.3408, 3.6978, 5.6803, 7.6196; 3.6978 / 6.4283 | 17.6324, 134.1432, 17.1297, -25.8078, -82.1768; 17.1297 / 216.3200 |
| Full queue / frame | 0.0082, 0.0091, 0.0095, 0.0107, 0.0091; 0.0091 / 0.0025 | 0.0835, 0.5314, 0.1620, 0.0845, -0.1267; 0.0845 / 0.6581 |

Windows missed 1 ms/turn in healthy, recovering and full-queue modes and
0.1 ms/frame in delayed and failed modes. All 25 pairs matched caller events,
model calls and independently counted losses (0, 12, 4, 1 and 169 respectively
in table order). The four- and seven-cycle peaks were 16 and 20 attempts/s,
with 0 and 113 losses. The overload matched 2,400 answers and 15,000 frames.

**Windows attribution, not qualification.** In a separate instrumented baseline
pair, each side returned 672 strong reads and 252 write responses inside the
24 turns. For continuations, median time in the authority double rose from
9.03 to 12.12 ms; conditional save including history preparation went from
2.67 to 2.93 ms. Queue selection, saturation and result reporting during the
turn took 0.07 ms with records enabled. These phase medians are not additive.

In 24 randomized JSON-only replays of the enabled synthetic payloads, the
median transport codec cost was 8.26 ms/turn. Omitting `releasedTurns` **only
in the isolated replay** saved a paired median 2.69 ms/turn (IQR 1.26–3.92);
omitting only `textOrder` saved 0.38 ms (IQR 0.04–1.66). Neither is optional
in the actual workload. In 40 randomized comparisons of candidate validation
and preparation on the same 252 recorded writes, the median saving was
0.50 ms/turn (IQR -0.71–2.17), with identical validated documents and byte
counts. These results do not establish a latency improvement or justify a
weaker consistency or retention guarantee.

**T065 after replay-map and lifecycle lookup reuse (Windows, 2026-12-17):
not qualified.** The [prior Ubuntu run at `a8a816fc`](https://github.com/PerfectThymeTech/allegro/actions/runs/50045951492/job/154279912019)
missed all five turn limits. The local run below used CPython 3.15.2 on
the first 12 logical processors of a shared Windows host. It retained the
same 25 pairs, 24 turns and 240 frames per side. Values are enabled minus
disabled p95 in seed order, with spread equal to maximum minus minimum.
Four turn medians exceeded 1 ms. All frame medians met 0.1 ms. The wide
spreads do not establish a reliable full-queue speedup.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 121.5630, -16.6253, 50.5344, 20.4049, 10.8114 | 20.4049 | 138.1883 |
| Healthy / frame | 0.1442, -0.0901, -0.0180, -0.1249, -0.0436 | -0.0436 | 0.2691 |
| Delayed 3 s / turn | -62.4363, 34.7291, 2.2660, 2.0305, 35.4684 | 2.2660 | 97.9047 |
| Delayed 3 s / frame | -0.0622, 0.1281, -0.0133, -0.0091, 0.0377 | -0.0091 | 0.1903 |
| Failed / turn | -27.3858, 8.8815, 93.3747, 27.0064, -54.9667 | 8.8815 | 148.3414 |
| Failed / frame | -0.0547, 0.0118, 0.1187, 0.0129, -0.1236 | 0.0118 | 0.2423 |
| Recovering / turn | -38.7091, 2.0101, 106.7935, 5.4043, 62.2939 | 5.4043 | 145.5026 |
| Recovering / frame | -0.0557, 0.0550, 0.1118, -0.0668, 0.0726 | 0.0550 | 0.1786 |
| Full queue / turn | 12.7797, -27.6914, 64.3769, -19.6348, -33.6276 | -19.6348 | 98.0045 |
| Full queue / frame | 0.0530, 0.0309, 0.1116, -0.0128, -0.0286 | 0.0309 | 0.1402 |

Caller behavior and independently counted losses matched in every pair
(0, 12, 4, 1 and 169 in table order). The four-cycle workload had zero
losses and the seven-cycle overload had 109; peaks were 16 and 20 attempts/s.

The previous implementation decoded the full graph 24 extra times per
24 recorded turns to check the goodbye role. The runtime now keeps the
validated lifecycle IDs, validates detached authority candidates without a
JSON round trip, and reuses unchanged nonce strings. In 60 randomized
replays of the same recorded and disabled authority traces, each side kept
685 reads including the initial miss and 252 conditional replacements.
All snapshots, ETags and emitted documents matched `a8a816fc`. Median
repository-only p95 fell from 18.45 to 15.42 ms with recording and from
15.22 to 12.81 ms without it. The median paired reduction in the difference
was just 0.23 ms (interquartile range -3.82 to 8.22 ms). Both paths benefited;
this is not evidence that recording meets the turn budget.

**T065 after admission snapshot reuse (Windows, 2026-12-16): not qualified.**
The [hosted baseline at `546b2057`](https://github.com/PerfectThymeTech/allegro/actions/runs/49892271776)
failed all five Windows turn cases and four on Ubuntu. The following
local Windows run measures the subsequent changes, not that hosted build.
It used the first 12 logical processors, the same 25 matched pairs and
unchanged timers and limits. Values are enabled minus disabled p95 in
seed order. All frame medians met 0.1 ms; no turn median met 1 ms.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 10.5016, 34.3067, 33.8207, 17.8487, 11.8574 | 17.8487 | 23.8051 |
| Healthy / frame | 0.0253, 0.0777, 0.0311, -0.0584, -0.0212 | 0.0253 | 0.1361 |
| Delayed 3 s / turn | 10.2284, 5.5409, 19.9555, 15.0412, 5.0553 | 10.2284 | 14.9002 |
| Delayed 3 s / frame | 0.0464, -0.0113, 0.0591, -0.0125, -0.0428 | -0.0113 | 0.1019 |
| Failed / turn | 7.4654, 32.7901, 10.1997, 3.2705, 6.6958 | 7.4654 | 29.5196 |
| Failed / frame | 0.0082, 0.1017, -0.0163, -0.0076, -0.0868 | -0.0076 | 0.1885 |
| Recovering / turn | 7.6473, 8.1161, 16.6496, 32.3499, 53.8850 | 16.6496 | 46.2377 |
| Recovering / frame | -0.0259, 0.0228, -0.0148, 0.0390, 0.1041 | 0.0228 | 0.1300 |
| Full queue / turn | 25.6835, -43.9222, 37.6842, 4.8759, 13.0239 | 13.0239 | 81.6064 |
| Full queue / frame | 0.1350, -0.0058, 0.0449, 0.0394, 0.0403 | 0.0403 | 0.1408 |

All 25 pairs matched caller output and model submissions. Independent
loss counts matched telemetry (0, 12, 4, 1 and 169 in table order). The
steady and seven-cycle peaks were 16 and 20 attempts/s, with 0 and 111
losses respectively. The controlled-cost regression passed.

Profiling identified repeated release-window work, record copies and
synchronous saturation updates. In 60 alternating local comparisons with
`546b2057`, appending to 23 releases saved a median 177.6 microseconds,
updating a last-value gauge saved 21.7 microseconds and creating a record
with one handover saved 23.1 microseconds. These are isolated operations,
not additive or evidence of a whole-turn improvement.

**Separate format experiment, not deployed or used in qualification.**
With 32-character keys and turn orders, a versioned delimited string
round-tripped the same keys, orders and UTC expiries in memory. The
`releasedTurns` field shrank from 2,785 to 2,098 bytes for 23 releases,
and from 12,067 to 9,070 for 100. In 60 alternating trials simulating
JSON encoding and decoding for 12 replacements and 24 reads, median
savings were 1.0915 and 4.2660 ms respectively, excluding conversion,
validation and network time. The current reader rejected both compact
samples. Keep the existing format: any change would first need compatible
readers across the runtime, recovery tools and rollback revisions, and
full qualification including validation. Waiting 22 seconds alone cannot
rewrite a stored document.

**Earlier Phase 14 requalification (Windows, 2026-12-16, T065): not qualified.**
This run kept all 25 real-path pairs described below on the first
12 logical processors of a shared host. The five values in each row are
enabled minus disabled p95, in seed order. All frame
medians passed 0.1 ms; **every turn median exceeded 1 ms**. No failed pair
was replaced or excluded.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 8.4819, 4.4850, -0.8474, 2.9521, 7.1586 | 4.4850 | 9.3293 |
| Healthy / frame | 0.0040, 0.0098, -0.0083, 0.0038, 0.0104 | 0.0040 | 0.0187 |
| Delayed 3 s / turn | 0.8400, 5.2909, 0.8572, 7.3096, 5.9257 | 5.2909 | 6.4696 |
| Delayed 3 s / frame | -0.0003, -0.0062, -0.0073, 0.0067, 0.0005 | -0.0003 | 0.0140 |
| Failed / turn | -2.7099, 7.5720, 4.2852, 0.0921, 7.5036 | 4.2852 | 10.2819 |
| Failed / frame | 0.0009, -0.0067, 0.0020, -0.0111, 0.0029 | 0.0009 | 0.0140 |
| Recovering / turn | 12.7135, 1.6507, -5.6621, 2.8772, -3.3016 | 1.6507 | 18.3756 |
| Recovering / frame | 0.0146, 0.0197, -0.0046, 0.0059, 0.0020 | 0.0059 | 0.0243 |
| Full queue / turn | 3.3072, -6.9236, 11.1310, -0.8494, 11.2294 | 3.3072 | 18.1530 |
| Full queue / frame | 0.0211, -0.0034, 0.0309, 0.0180, 0.0141 | 0.0180 | 0.0343 |

Caller parity and independently derived losses matched in every pair:
0 healthy, 12 delayed, 4 failed, 1 recovering and 169 with a full queue.
The separate seven-cycle case matched 2,400 text answers and 15,000
frames across 300 voice sessions, with 111 counted losses and 702 of
702 due checkpoints persisted. Four cycles committed 1,920 writes with
zero losses. Peaks were 20 and 16 attempts/s respectively.

Profiling 24 turns per side found 685 Strong reads and 252 conditional
authority writes on each side. History saves averaged 0.69 ms disabled
and 0.73 ms enabled in a separate diagnostic. The enabled writer spent
0.31 s across its workers under profiling, not necessarily within caller
timers. One full garbage collection took 109.8 ms during a turn. The
benchmark now collects prior runtimes before each side, leaving collection
enabled during all measurements. Earlier Phase 14 turn medians in table
order were 4.2966, 15.7626, 15.9085, 12.9973, -3.9429 ms after eliminating
duplicate save and authority work, then -1.8402, 8.4867, 24.5060, 4.7485,
16.0119 ms after typed slot updates and collection between runs.

In 60 alternating diagnostic pairs, 23 retained releases added 3,008
bytes to the same authority item. The median additional time for 12
conditional writes and 24 Strong reads fell from 1.6527 ms (interquartile
range 1.1483–2.3786 ms) to 0.9525 ms (0.2932–1.3676 ms) when reusing
the validated release window. This isolates one cost, **not** a passing
turn. Changed responses still require validation and all releases retain
their original lifetime.

**Local Linux paired diagnostic (2026-12-16, after admission snapshot reuse; not qualified).**
The existing paired test passed caller parity and exact loss reconciliation,
but failed all five turn-median assertions. All frame medians met the
0.1 ms target. The wide turn spreads and negative individual deltas show
substantial local scheduling noise; these measurements are diagnostic, not
platform qualification. No samples were excluded.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | -1.480197, 14.467276, 2.042738, 2.340007, 1.310741 | 2.042738 | 15.947473 |
| Healthy / frame | 0.001603, 0.002353, 0.003705, 0.004477, 0.001522 | 0.002353 | 0.002955 |
| Delayed 3 s / turn | 2.225055, 4.654868, 2.307710, 11.127525, 1.402560 | 2.307710 | 9.724965 |
| Delayed 3 s / frame | 0.001642, 0.000290, 0.000802, 0.001602, -0.001282 | 0.000802 | 0.002924 |
| Failed / turn | 1.698928, 8.322226, 2.480650, 3.392237, 4.781297 | 3.392237 | 6.623298 |
| Failed / frame | 0.000390, 0.002282, 0.000290, 0.000730, 0.000450 | 0.000450 | 0.001992 |
| Recovering / turn | 4.769008, 2.356011, 1.437102, 2.533054, 1.518717 | 2.356011 | 3.331906 |
| Recovering / frame | 0.003976, 0.003054, 0.002434, 0.002524, 0.003076 | 0.003054 | 0.001542 |
| Full queue / turn | 3.311819, 2.944580, 1.047573, 1.788438, 4.339742 | 2.944580 | 3.292169 |
| Full queue / frame | 0.005388, 0.003116, 0.008052, 0.003565, 0.005979 | 0.005388 | 0.004936 |

**Seven-day read requalification (Windows, 2026-12-16, T066): passed locally.**
The synthetic index contained 16,800 rows. All 100 first-page requests
returned 100 records and all 100 hourly aggregates returned 168 buckets of
100 records each. Page p95 was **32.08 ms** (standard deviation 7.56 ms);
aggregate p95 was **1,878.61 ms** (standard deviation 562.44 ms). This leaves
little margin below 2 s. The five-second request timeout was unchanged.
The run used the first 12 logical processors on a shared Windows host; the
other eight reported 100% utilization before the run.

Before the change, projected-row validation took 1.521 s of a 2.073 s
profiled reduction. The runtime now checks canonical UTC text before
parsing and compares the strict model's Python representation against the
normalized projection instead of reformatting every timestamp. The byte
limit, lifecycle validation, whole-row comparison and expiry checks still
apply. This result supersedes the local aggregate failure below, not the
separate caller timing result.

**Corrected caller boundaries (Windows, 2026-12-16): not qualified.** Earlier
paired runs below timed a stub text executor and no-op save, and parsed audio
without delivering it. They do not establish SC-003 for the real paths.
The corrected comparison times `TextConversationService.run` from before
admission through model execution, history save and cleanup. Each run uses
12 new conversations and 12 continuations with a goodbye handover (36
synthetic model submissions). Only recording-enabled turns reserve an order
and save the associated metadata. The 240 frame samples start at WebSocket
input enqueue and end after the synthetic provider accepts the PCM, not
after the simulated 50 ms pacing interval. Voice uses test-only admission.
The authority double exchanges JSON with Strong reads and conditional
writes; no live services participate.

The table shows all five enabled-minus-disabled p95 differences in seed
order (0–4), their median and max minus min. Timings use the real 100 ns
performance counter; only scheduling and storage deadlines use virtual
time. **All five turn medians exceeded 1 ms.** All frame medians met
0.1 ms. Negative samples and wide spreads show run-to-run variability;
no samples were discarded.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 24.1954, -65.9889, 47.0157, 25.0364, -49.0095 | 24.1954 | 113.0046 |
| Healthy / frame | -0.0026, -0.0536, 0.0944, 0.0595, -0.0970 | -0.0026 | 0.1914 |
| Delayed 3 s / turn | -14.3805, 19.4910, -12.5809, 7.1314, 5.1460 | 5.1460 | 33.8715 |
| Delayed 3 s / frame | -0.0431, -0.0520, 0.0007, 0.0169, -0.0185 | -0.0185 | 0.0689 |
| Failed / turn | 25.5011, 9.4795, 14.9024, 4.1264, 26.3178 | 14.9024 | 22.1914 |
| Failed / frame | -0.0001, 0.0105, 0.0210, 0.0041, 0.0243 | 0.0105 | 0.0244 |
| Recovering / turn | 23.1573, 15.3849, 22.5412, 6.7063, 9.5329 | 15.3849 | 16.4510 |
| Recovering / frame | 0.0121, 0.0147, 0.0296, 0.0093, 0.0188 | 0.0147 | 0.0203 |
| Full queue / turn | 5.9639, 11.6254, -14.0999, 5.3830, 7.4203 | 5.9639 | 25.7253 |
| Full queue / frame | -0.0119, 0.0316, -0.0028, 0.0249, 0.0040 | 0.0040 | 0.0435 |

Events, replies, submissions and completions matched in all 25 pairs.
Independently reconciled losses matched the metric in every run: 0 healthy,
12 delayed, 4 failed, 1 recovering and 169 with the full queue, including
lost model summaries. The separate seven-cycle overload matched 2,400 text
answers, 300 voice sessions and 15,000 frames with 109 losses and a peak of
20 attempts/s. Four-cycle steady load committed 1,920 writes with no loss.

The initial real-path pilots missed every turn target (medians 46.3796,
40.3038, 27.6338, 56.6268 and 45.4882 ms in table order). A 24-turn profile
showed 929 authority snapshots and 0.910 s cumulative in `deepcopy` across
the profiled workload. Reusing validation only for identical authority bytes
and ETag, and avoiding redundant serialization, still left turn medians of
3.1981, 8.3582, 4.7697, 4.6958 and 20.4553 ms with the contract double.
Replacing its deep-copied authority audit trail with JSON produced the
table above. These differences do not isolate a single cause.

The same local load suite measured 33.34 ms p95 (1.46 ms standard deviation)
for 100 first-page queries over 16,800 rows. An hourly aggregate returned
503, so there is no qualifying aggregate p95. Neither the earlier hosted
results nor this run demonstrate a pass for the revised suite.

#### Historical results

The earlier Linux baseline used the monotonic performance counter (1 ns reported resolution),
not the virtual store clock. Each row gives five paired p95 differences in milliseconds
(enabled minus disabled, seeds 0–4), median and spread (maximum minus minimum). Each run
sampled 24 text turns and 240 audio input frames with scheduling yields. Small differences
include scheduler noise. Missing samples or inadequate clock resolution fail the test.

| Mode / path | Paired differences (ms) | Median (ms) | Spread (ms) |
|---|---|---:|---:|
| Healthy / turn | 0.105365, 0.128979, 0.138213, 0.130041, 0.117373 | 0.128979 | 0.032848 |
| Healthy / frame | 0.002424, 0.002623, 0.002464, 0.002464, 0.002523 | 0.002464 | 0.000199 |
| Delayed 3 s / turn | 0.342374, 0.335433, 0.351727, 0.356405, 0.358879 | 0.351727 | 0.023446 |
| Delayed 3 s / frame | 0.001261, 0.001683, 0.001242, 0.001643, 0.001152 | 0.001261 | 0.000531 |
| Failed / turn | 0.109251, 0.106376, 0.110172, 0.116611, 0.104063 | 0.109251 | 0.012548 |
| Failed / frame | 0.001332, 0.001622, 0.001212, 0.001261, 0.001181 | 0.001261 | 0.000441 |
| Recovering / turn | 0.239192, 0.283236, 0.274453, 0.258050, 0.264890 | 0.264890 | 0.044044 |
| Recovering / frame | 0.003024, 0.002964, 0.003345, 0.002874, 0.003144 | 0.003024 | 0.000471 |
| Full queue / turn | 0.130533, 0.145694, 0.136231, 0.119446, 0.128630 | 0.130533 | 0.026248 |
| Full queue / frame | 0.012318, 0.012658, 0.012749, 0.012849, 0.012368 | 0.012658 | 0.000531 |

All baseline medians met the 1 ms/turn and 0.1 ms/frame limits. Caller events, answers and
simulated model submissions matched disabled runs. Writes resumed within 30 s of recovery. With the
store unavailable all four record reads returned a fixed 503 within five seconds, without
partial data; status still answered. Restart recovered committed model observations, not
necessarily newer local ones.

For 16,800 ended records (100/hour for seven days), 100 authenticated requests per shape
against a pre-sorted synthetic index measured **10.4 ms** p95 for a 100-row first page
(standard deviation 0.7 ms; target <1 s) and **620.5 ms** p95 for all 168 hourly buckets
(standard deviation 6.5 ms; target <2 s). This measures runtime processing, not Cosmos
index traversal or network time. Each replica admits four concurrent record reads and
limits responses to 4 MiB. See [range limits and errors](conversation-endpoints.md#conversation-record-reads).

**Windows requalification (2026-12-15), not a pass.** The revised suite used the
same limits, five matched runs and a 100 ns performance counter. All frame medians
met the target, but healthy, delayed and full-queue turns exceeded 1 ms.
The 100 first-page queries measured 86.5 ms p95 (17.3 ms standard deviation).
An aggregate request returned 503, so the required 100 successful responses
and aggregate p95 are missing.
Repeat both latency checks before claiming qualification.

| Mode | Turn median / spread (ms) | Frame median / spread (ms) |
|---|---:|---:|
| Healthy | 1.0339 / 0.9362 | 0.0132 / 0.0237 |
| Delayed 3 s | 1.1081 / 0.2528 | 0.0092 / 0.0072 |
| Failed | 0.3824 / 0.4123 | 0.0038 / 0.0197 |
| Recovering | 0.9406 / 0.3921 | 0.0183 / 0.0183 |
| Full queue | 1.2727 / 1.2396 | 0.0665 / 0.0624 |

**Linux requalification (local Python 3.15.2 Alpine container, 2026-12-15 UTC),
not a pass.** The same seven-cycle comparison and all five runs per failure
mode reproduced the Windows loss totals. The first-page p95 was 37.8 ms
(5.1 ms standard deviation). An aggregate returned 503 here too. Delayed and
recovering turn medians exceeded 1 ms. All frame medians passed.

| Mode | Turn median / spread (ms) | Frame median / spread (ms) |
|---|---:|---:|
| Healthy | 0.9582 / 1.6235 | 0.0151 / 0.2018 |
| Delayed 3 s | 1.3888 / 0.8485 | 0.0054 / 0.0083 |
| Failed | 0.9090 / 1.2351 | -0.0073 / 0.0685 |
| Recovering | 1.0068 / 1.3286 | 0.0212 / 0.1061 |
| Full queue | 0.3864 / 0.3939 | 0.0293 / 0.0060 |

**Isolated Linux requalification (2026-12-15, CPython 3.15.2; Linux only).** The
then-current harness passed five paired runs in each mode with the existing
limits but the incomplete timing boundaries described above. The earlier
Linux failures were not reproduced in this isolated run.
Paired p95 differences are enabled minus disabled; each cell is median / spread
(maximum minus minimum), in milliseconds.

| Mode | Turn median / spread | Frame median / spread |
|---|---:|---:|
| Healthy | 0.1094 / 0.0202 | 0.0019 / 0.0002 |
| Delayed 3 s | 0.2883 / 0.0227 | 0.0011 / 0.0004 |
| Failed | 0.1008 / 0.0185 | 0.0011 / 0.0006 |
| Recovering | 0.2228 / 0.0161 | 0.0025 / 0.0006 |
| Overloaded | 0.1028 / 0.0314 | 0.0093 / 0.0004 |

All turn and frame medians were below 1 ms and 0.1 ms respectively. Caller
events, answers and submissions matched in every paired run; independently
measured losses matched the metric in every run: 0 healthy, 5 delayed, 4
failed, 2 recovering and 166 in the separate prefilled-queue case. A delayed
path profile showed the measured work remained on the event loop's asynchronous
writer path; it did not identify a reproducible caller-path regression.

The seven-day test passed 100 first-page and 100 aggregate requests over all
16,800 rows, with all 168 hourly buckets correct. The 100-request p95 / standard
deviation were **10.6 / 0.7 ms** for the 100-record page and **508.1 / 6.0 ms**
for hourly aggregates. A diagnostic profile of one aggregate pass retained
strict row validation and round-trip checks; it took 0.816 s under profiling.
The earlier aggregate 503 was not reproduced, and the five-second read timeout
was not changed.

**Hosted caller requalification (2026-12-16, `5a1b402`).** The complete
backend suite passed on both [Windows Server 2022](https://github.com/PerfectThymeTech/allegro/actions/runs/49680255484/job/153028535166)
and [Ubuntu 24.04](https://github.com/PerfectThymeTech/allegro/actions/runs/49680255484/job/153028534880):
1,652 passed, no skips on each. This includes the five paired runs in each
mode, unchanged event and model submissions, exact loss accounting and the
1 ms turn / 0.1 ms frame limits. The Windows job was cancelled **after**
the backend finished; Ubuntu failed a later frontend audit. Neither job is
evidence of a green whole pipeline. Quiet pytest output records pass/fail,
not the individual passing samples.

**Local Windows diagnostic (`54649e3`), not a pass.** A profile of 100
synthetic turns found 80 ms cumulative in observation, including 40 ms
constructing initial records and 34 ms updating queue saturation.
These are profiled totals, not latency percentiles. The local machine
still missed the limits below. The failures did not reproduce on the
hosted runners; these observations do not establish a production cause.

| Mode | Turn median / spread (ms) | Frame median / spread (ms) |
|---|---:|---:|
| Healthy | 2.7458 / 1.8877 | 0.0888 / 0.3335 |
| Delayed 3 s | 4.9552 / 1.8185 | 0.0402 / 0.2904 |
| Failed | 2.7206 / 10.1355 | 0.0079 / 0.2451 |
| Recovering | 3.5290 / 2.4485 | 0.0944 / 0.1791 |
| Full queue | 3.7225 / 3.7699 | 0.1271 / 0.0893 |

All 300 paired WebSocket sessions, 15,000 frames and 2,400 text turns
matched. The metric matched 109 lost turns/sessions of 2,700. Of 1,054
checkpoint offers, 286 were superseded and 70 depended on failed creates;
all 698 due checkpoints committed. All 17 competing sweeps were no-ops.
The short two-reopen fixture now used 12,627 cumulative bytes over nine
commits, including the bounded prior idle interval for delayed corrections.

**Hosted read requalification.** The same two hosted backend runs passed
`test_seven_day_read_latency`: 100 successful 100-item pages and 100
successful hourly aggregates over 16,800 rows, with 100 conversations
in each hourly bucket. That establishes p95 below 1 s and 2 s respectively;
the logs do not retain the exact passing quantiles. No timeout, workload,
validation or result check was relaxed.

On the local Windows machine the full run still returned a 503 on an
aggregate; page p95 was 220.2 ms (37.2 ms standard deviation). A separate
diagnostic passed all 16,800 rows through the actual summary validation
and aggregate reducer in 3.87 s within the five-second budget, with all
168 bucket counts correct. Profiling 2,000 synthetic summary rows attributed
0.372 of 0.422 s to strict validation and round-trip checks. This makes a
deadline miss plausible under load, but the fixed 503 alone does not prove
its cause. Keep the local failure separate from the hosted CI result.

### Before production

Review the Terraform plan, privacy and effective grants. Repeat under deployed load,
including simultaneous management reads, model updates, replica scaling, failover and
throttling. Confirm regional serverless RU/s and storage quotas, partition fan-out, model
and socket headroom, log ingestion limits, propagation deadlines and end-to-end latency.
Measure per-conversation request units for reads, writes, retries and sweeps; add allocated
query, indexing, retained storage (90/30 days by default), backup and monitoring costs
at approved regional rates. These doubles supply **no RU or currency estimate**. Exercise
failure recovery, [alert delivery](runbooks/monitoring.md#conversation-record-drops) and
[rollback](runbooks/conversation-records.md#roll-back-or-restore) before release.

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
requests. Each recorder queues at most 6,144 frames and 3 MiB PCM, so that sound can wait
while a failed write is repeated for up to 30 seconds. Five recorders hold at most 15 MiB of
sound, about 19 MiB with its objects, before the encoders and the storage client. The sound can
stay in memory for the call and up to 15 s after it.
Each track stops at 28 MiB compressed or 600 s. Five-second paired windows yield about one append/s for five
continuous calls, plus starts and finalization (at most 122 logical writes per full call, under
96 MiB per object with headers and indexes). During a fault, repeated attempts come on top of
these writes for requests, throttling and cost. Overload stops recording, not the call.
The environment owner must price observed stored bytes per call × daily volume × retained
days (30 plus deletion lag), read/range, list, write (with repeated attempts) and delete
transactions, private endpoint
traffic, encoder and decoder CPU, audit RU including checkpoints, diagnostics and alert
ingestion. Include one cross-partition `call-audit` existence query per bound management
replica per minute (one scalar result at most, two-second deadline). Measure RU and latency
as the partition count grows. Check throttling, memory, model session quota and workspace
cap under load.
Recording adds no model requests or telephony allocation. Prices and deployed headroom are pending.

## Calls that one copy can carry (feature 735)

One command measures how many voice calls one copy of the runtime can carry, and what breaks first.
It needs no Azure. It starts the real runtime, with stand-ins for the voice model, the text model and
the database on the same computer, and holds each number of calls for two minutes. Every call has sound
in both directions, one request to the agents every ten seconds and one handover.

The command raises the limit of five calls for its own runtime only. In every environment the limit
stays at five, and no setting can change it.

Run it from the repository root, on a computer that does nothing else:

```bash
uv run --directory code/backend --no-sync python -m tests.load.capacity --calls 5 10 20 50 100
```

Each run is saved in `code/.local/capacity`. `--compare <file>` shows an earlier run next to the new
one. The runtime gets half a processor and 1 GB, like one copy in Azure. To measure another size, change
`PROCESSORS, MEMORY_MB` in [the command](../code/backend/tests/load/capacity/__main__.py) for that run,
and don't commit the change.

A number of calls is carried if all of this is true:

- No call is refused or ends too early, and each one has its handover.
- 99 % of the pieces of sound are at most 0.1 seconds late, in each direction.
- The runtime adds at most 0.5 seconds to 90 % of the answers. This is the time from a request until
  its answer, without the time in which a model works.

### With the repair of the slow database, 2 January 2027

**One copy carries 10 calls.** With 20, all calls hold, but the processor is used up, and the sound of the
callers comes up to 0.3 seconds late. So the processor is the next limit.

| Calls (held) | Processor | Sound in (ms) | Sound out (ms) | Added time (ms) | Reads / writes / repeated per second |
| --- | --- | --- | --- | --- | --- |
| 5 (5) | 0.15 | 1 / 1 / 2 | 1 / 2 / 2 | 109 / 159 / 1,990 | 6.6 / 2.3 / 0.0 |
| 10 (10) | 0.29 | 1 / 1 / 4 | 1 / 2 / 4 | 113 / 148 / 1,654 | 12.6 / 4.4 / 0.0 |
| 20 (20) | 0.48 | 19 / 279 / 330 | 15 / 59 / 99 | 226 / 1,934 / 3,037 | 24.5 / 8.7 / 0.0 |

Half a processor and 1 GB, two minutes each, one run, with the code of
[#768](https://github.com/PerfectThymeTech/allegro/pull/768). The results below are from before this repair. They
show why it was needed.
### Results before it with half a processor and 1 GB, 2 January 2027

**One copy carries 5 calls. With 10, the sound of the callers comes too late first, and with 20 no call
lasts until the end.** The processor isn't used up at that point.

| Calls (held) | Processor | Memory (MB) | Sound in (ms) | Sound out (ms) | Added time (ms) | Reads / writes / repeated per second | Lost calls | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 (5) | 0.16 | 210 | 1 / 1 / 27 | 1 / 2 / 12 | 276 / 346 / 2,264 | 13.4 / 2.8 / 0.1 | 0 | carried |
| 10 (10) | 0.30 | 216 | 1 / 22 / 102 | 1 / 3 / 67 | 290 / 401 / 1,830 | 26.9 / 5.8 / 0.5 | 0 | sound in |
| 20 (0) | 0.06 \* | 228 \* | 141 / 1,764 / 3,748 \* | 130 / 491 / 4,160 \* | none / none / none \* | 11.6 / 6.1 / 4.5 \* | 20 ended: work_busy | lost calls, sound in, sound out, added time |
| 50 (0) | 0.08 \* | 277 \* | 582 / 2,465 / 4,326 \* | none \* | none / none / none \* | 11.7 / 6.8 / 5.4 \* | 12 ended: authority_unavailable, 4 ended: model_unavailable, 34 ended: work_busy | lost calls, sound in, sound out, added time |
| 100 (0) | 0.08 \* | 269 \* | 914 / 2,226 / 7,096 \* | 929 / 2,242 / 5,422 \* | none / none / none \* | 13.4 / 8.4 / 6.9 \* | 15 ended: authority_unavailable, 21 ended: model_unavailable, 3 ended: runtime_unavailable, 2 ended: session_terminal, 58 ended: work_busy, 1 refused: runtime_unavailable | lost calls, sound in, sound out, added time |

\* Only from the calls that were left, so it can look too good.

- **Times** are half / 90 % / 99 % of all values. *Sound in* comes from the caller, *sound out* goes to
  the caller. *None* means that the answer or the sound never arrived.
- **With 10 calls** no call was lost. The sound of the callers was 102 ms late at 99 %, just above the
  limit of 100 ms.
- **`work_busy`** is the reason that a caller sees when too much of their sound waits in the runtime. A
  call ends when 64 pieces wait (`control_queue_full` in the log).
- **With 50 and 100 calls** some calls ended for other reasons too. Only the reasons are counted here;
  their causes haven't been looked into one by one.
- **Steps with lost calls can look faster** than smaller steps, for example in the processor, because a
  call that has ended needs nothing more.
- **99 % of the added time** includes the answer after a handover. The runtime waits for one second of
  silence there, on purpose.

**Where the numbers come from:** commit `fd652217`, on a computer with an AMD EPYC 7763, 4 processors,
16 GB and Linux 7.0. Only the runtime was limited. The stand-ins answer as slowly as the services did in
`int`:

| What | Time | Source |
| --- | --- | --- |
| Read of the database | 20 ms | A note in the tests, not a measurement |
| Write to the database | 30 ms, one in a hundred 140 ms | Measured in `int`, 30 December to 2 January |
| Answer of an agent | 1.6 s | Measured in `int`, [#674](https://github.com/PerfectThymeTech/allegro/issues/674) |
| Routing agent, for a handover | 1.3 s, for one call in ten 2.5 s | [Shared history and handovers](#shared-history-and-handovers-feature-007): 2.9 s and 4.1 s, less the answer |
| Greeting | 1 s | Measured in `int`: sound after 2.4 s, less the first words |
| First words of the voice | 1.4 s | Measured in `int`, [#587](https://github.com/PerfectThymeTech/allegro/issues/587) |

### Results before it with two processors and 1 GB, 2 January 2027

**A larger copy hardly carries more.** With two processors, 10 calls are carried, but only just, and with
20 again no call lasts until the end.

| Calls (held) | Processor | Memory (MB) | Sound in (ms) | Sound out (ms) | Added time (ms) | Reads / writes / repeated per second | Lost calls | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 (5) | 0.17 | 210 | 1 / 2 / 24 | 1 / 2 / 14 | 277 / 336 / 2,286 | 13.4 / 2.8 / 0.1 | 0 | carried |
| 10 (10) | 0.31 | 216 | 1 / 12 / 83 | 1 / 3 / 74 | 284 / 396 / 1,811 | 26.6 / 5.7 / 0.4 | 0 | carried |
| 20 (0) | 0.06 \* | 228 \* | 37 / 1,810 / 3,953 \* | 38 / 304 / 3,555 \* | none / none / none \* | 11.8 / 6.3 / 4.7 \* | 1 ended: model_unavailable, 19 ended: work_busy | lost calls, sound in, sound out, added time |
| 50 (0) | 0.12 \* | 286 \* | 994 / 3,080 / 3,293 \* | 6 / 3,520 / 3,520 \* | none / none / none \* | 15.3 / 9.9 / 8.4 \* | 5 ended: authority_unavailable, 45 ended: work_busy | lost calls, sound in, sound out, added time |
| 100 (0) | 0.07 \* | 269 \* | 1,790 / 4,486 / 4,490 \* | 8 / 10 / 10 \* | none / none / none \* | 12.6 / 2.1 / 1.0 \* | 13 ended: authority_unavailable, 48 ended: work_busy, 38 refused: authority_unavailable, 1 refused: runtime_unavailable | lost calls, sound in, added time |

\* Only from the calls that were left, so it can look too good.

- **The second processor wasn't needed.** With 10 calls, the runtime used 0.31 processors, against 0.30
  in the first table. That is far less than one whole processor, so this run can't show whether the
  runtime would use a second one.
- **The 10 calls are a close result.** The sound of the callers was 83 ms late at 99 %, against 102 ms
  with half a processor, and the limit is 100 ms. Each size was measured once, so the difference can be
  chance. Count on 5 calls.
- **From 20 calls on** the values depend on when each call ends, so don't compare them between the
  tables.

This run used the same computer and the same commit, `fd652217`. The only change was the number of
processors for the runtime.

### What to change first

1. **The sound must not wait for the database** ([#762](https://github.com/PerfectThymeTech/allegro/issues/762)).
   Each piece of sound checks the record that all calls share, and every write of any call in this copy
   makes the runtime read it again first. With 10 calls, 99 % of the callers' sound was up to 102 ms
   late. With 20, it was up to 3.7 s late, and all 20 calls ended with `work_busy`. The same issue covers
   calls that end when the database is slow: in a run of 30 seconds with a database that was 100 ms
   slower, 2 of 5 calls ended.
2. **Each call needs a record of its own** ([#767](https://github.com/PerfectThymeTech/allegro/issues/767)).
   Calls that write the shared record at the same time refuse each other's writes, and each refused write
   is repeated. That was 4 % of all writes with 5 calls, 9 % with 10 and 74 % with 20. A trial in which
   the sound no longer waited still lost all 20 calls, mostly through these conflicts.
3. **Then measure the processor again.** It wasn't the limit here: with two processors, all 20 calls
   were lost too. But it could be the next one: 5 calls used 0.16 processors and 10 used 0.30, so about
   0.03 for each call. If that stays the same, half a
   processor is used up at about 16 calls. This is an estimate, not a measurement.

The run with the slower database and the trial are short runs from the same day on another computer. To
repeat the first one, run the command above with `--calls 5 --seconds 30 --slower-database 0.1`.

### What these results can't show

- The models and the database are stand-ins. The results don't prove what Azure or the real models can
  carry.
- The connections to the stand-ins aren't encrypted, so the processor time for that is missing.
- A processor in Azure can be faster or slower than the one of this computer.
- A simulated caller keeps its sound while it waits for the runtime. The runtime accepts sound only at
  the speed of speech, so a caller who was delayed once stays late. A real browser drops the sound that
  it may not send, so there it is missing instead of late.

## Load of the Runtime

A simulated call takes two of the five places. A run with two calls at the same time takes four, so one
is always left for a person. While conversations run, the runtime logs its processor time, its memory and
the longest delay of its event loop every 30 seconds, as
[`runtime.load`](runbooks/monitoring.md#load-of-the-runtime). Entries of both calls can have the same
second. To see what more calls cost, [compare runs with one and two
calls](runbooks/evaluation.md#compare-runs-with-one-and-two-calls-at-the-same-time).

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
