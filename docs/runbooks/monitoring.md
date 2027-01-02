# Both-Service Monitoring

## Feature 002 Application Alerts

Both services classify bounded metadata-only `test.alert` events locally. This is separate
from the environment alerts below, which the deployment configures in the workspace. Two of
those read these events: `dependency failures` fires on the reason `dependency_failures`, and
`model failures` on `model_broken` and `service_unavailable`.

| Fixed Reason | Trigger | Accountable Response |
|--------------|---------|----------------------|
| `cleanup_uncertain` | Unconfirmed cleanup strictly beyond ten seconds, using the earliest observed cleanup start | Repository runtime maintainer and reviewed environment owner inspect Strong authority/attempt watermarks and exact resource-specific proof. Since feature 008 the sweep releases such a slot 20 s after its fence; a slot still held after 30 s is a defect (see [slow slot release](#slow-slot-release)). |
| `dependency_failures` | Three consecutive dependency-unavailable observations within sixty seconds; a success resets the streak | Owning service maintainer checks the reviewed dependency/identity/configuration boundary; do not retry an uncertain business attempt. |
| `latency_high` | Backend first-text p95 exceeds two seconds with at least twenty samples within five minutes | Runtime maintainer reviews bounded timing counts and declared action waits; backend timing is not physical audible latency. |
| `model_broken` | Runtime only: three failures of one model in a row within sixty seconds, with no success between them. `test.model.broken` names the model. While it stays broken, no second event follows | Runtime maintainer checks the deployment of this model in the Foundry account: its state, its quota and the error codes in `test.model.failure` or `test.live.failure`. New conversations already use the other model, if there is one. |
| `service_unavailable` | Runtime only: a conversation ended because no model was available. One event for each such conversation | Runtime maintainer acts at once if there are several: callers can't be served. Check both models of the kind that failed, and the Foundry account. |

Each event retains the closed service/environment/outcome/UTC/correlation/trace fields, mode
and fixed reason, never session/actor labels, prompts, payloads, audio, transcript or credentials.
Cleanup lifecycle/latency/proof observations share one generated correlation. Five pending
cleanup records/timers, three failure timestamps per mode and 512 timing samples per mode
bound memory. Known elapsed cleanup time cannot renew the alert timer; confirmed cleanup
cancels its tracker. Lifecycle shutdown cancels owned timers and no late observation recreates
them. Threshold/correlation/privacy/reset/eviction tests use controlled clocks, not long waits.

The repository maintainers own application triage; the reviewed environment owner must name
the actual on-call recipient and approved delivery route before live acceptance. Follow
[configuration recovery](configuration.md) and
[published-test cleanup](../configuration-guide.md#published-browser-console).
Recovery requires independently verified settlement/disposal and applicable authenticated
Live closure evidence. Never force-clear, adopt, replay or treat a timeout/lease/TCP close as
release. Alert metadata cannot grant business authority.

An explicitly supplied nonblocking telemetry sink receives only a detached copy of the
allowlisted event; sink errors do not echo private details or change application ownership.
Default sinks are absent and local logs alone do not prove delivery. Tests with controlled
sinks prove classification and explicit local lifecycle binding only. Actual approved-sink
delivery, accountable recipient/response and affected T062/T086/T087 acceptance remain
unverified; do not label them passed.

The runtime composition accepts `create_app(alert_sink=...)`; reviewed management
resources accept `ManagementResources.test_alert_sink`. Supply only an already reviewed
synchronous bounded nonblocking enqueue callback. No callback may perform blocking network
I/O on the event path; an async function is not this callback contract. The resource provider
owns any external delivery worker/queue and its disposal. A full queue may reject an enqueue;
the app contains the error, retains its bounded local event and neither retries nor claims
notification delivery. Local tests use one-item queues and verify correlation, detached
metadata, queue-full containment and no post-shutdown invocation in both service lifecycles.
These ports create no collector, endpoint, credential discovery or default worker, and their
presence does not complete the actual delivery/recipient/recovery gate.

## Diagnostic Events

Eleven warning-level events name why a test session failed or, for `test.live.second_attempt`, `test.model.replaced`
and `test.model.broken`, why a start needed another attempt or another model, or which model new conversations avoid. They use the same structured schema as the other events (UTC timestamp, severity
`WARNING`, service, environment, event, outcome, correlation, trace and span ids, mode). The outcome is `failure`;
only `test.live.second_attempt` can have `success`. They add only a class name, a fixed code or bounded numbers. A class or code outside the closed
shape `[A-Za-z][A-Za-z0-9_]{0,63}` is dropped rather than logged. `test.clock.refused` carries no mode, because it
doesn't belong to one session. They never carry content, and they do not
feed the `test.alert` classification.

| Event | Service | Fields | Read it when |
|-------|---------|--------|--------------|
| `test.admission.failure` | Runtime | `error_class`, `error_code` | A session start failed: for example `authority_unavailable` names a stalled authority read. A refused start (`manager_busy`, `capacity_unavailable`) also logs `test.admission` with reason `denied`; repeated `manager_busy` for one manager after its test ended points at a held slot (see [scaling](scaling.md)) |
| `test.live.failure` | Runtime | `error_class`, `error_code` | A voice start failed before GPT-Live confirmed a session (`test.admission.failure` then says `live_unavailable`), or GPT-Live did not confirm the close when the session ended (`test.cleanup` `cleanup_pending`). For a start, `error_code` names the stage (`identity`, `connect`, `send_start`, `await_started`, `bind`), an HTTP status of the connect (`connect_http_429`), a rejected first event (`changed_live_configuration`) or the provider's error code (`provider_rate_limit_exceeded`). For a close it is the rejected event's code (`unsupported_live_event`, `live_provider_error`) or `close_send`, `close_await_closed` or `close_confirm`, with the socket's close code when the provider dropped it (`close_await_closed_ws_1006`). An unconfirmed close no longer holds the slot: after 5 s the runtime closes the socket itself and releases the slot as unconfirmed (`test.cleanup` reason `unconfirmed`, `test.slot` `failure` `live_unconfirmed`; see [slot release](scaling.md#slot-release-after-a-failure)). GPT-Live can also end a running voice test (`test.session.failure` `live_unavailable`): `error_code` is then the rejected event's code, `read` or `read_ws_<close code>` for a lost socket, or `closed_<reason>` when the provider closed the session (`closed_expired`). If sending to GPT-Live fails, `error_code` is `send` or `send_ws_<close code>`. This applies to every voice call, and a session names it only once. A broken connection can leave two entries: one for the send and one for the read. For the simulated caller of a voice test, `cause` in `evaluation.caller_voice` says why its side failed (see [conversation endpoints](../conversation-endpoints.md)) |
| `test.live.second_attempt` | Runtime | `error_class`, `error_code` | GPT-Live refused a voice start, or its connection broke before the session began, and the runtime tried once more after one second. The outcome says whether the start then worked (`success`) or not (`failure`, also for a start that was cancelled). Class and code name the first failure, with the same codes as a start in `test.live.failure`; if every attempt fails, `test.live.failure` names the last one. If the environment has another voice model, a third attempt with it can follow: then the outcome here is `failure`, and `test.model.replaced` follows. Many of these entries mean that the voice model is unreliable, even if every call began. The entry is also the only record that the end of the first attempt wasn't confirmed: the runtime closed its connection, and no `live_unconfirmed` entry follows for that attempt. A refused sign-in, an invalid answer and a start without enough time left get no second attempt and no such entry |
| `test.model.replaced` | Runtime | `error_class`, `error_code` | Another model took the place of one that failed. `voice_failed`: the voice model of the environment refused two starts of a call, and the runtime tried the other voice model once, without a pause. The class names the failure of the second attempt. If the other model fails too, `test.live.failure` names its failure, and the call does not begin. Without another voice model this code never appears. `strong_failed` and `fast_failed`: this text model failed or had no first word after 6 seconds, and the other one got the same request once. The class names the failure, `TimeoutError` after 6 seconds. `voice_avoided`, `other_voice_avoided`, `strong_avoided` and `fast_avoided`: this model counts as broken, so the other one was asked first. Such an entry has no class |
| `test.model.broken` | Runtime | `error_code` | A model failed three times in a row within 60 seconds. The code names it: `voice` (the voice model of the environment), `other_voice`, `strong` or `fast`. For the next 60 seconds, new calls and the next messages of text conversations ask the other model first and this one last. Then one conversation tries it again: a success ends this state, and a failure starts the 60 seconds again without a new entry. If both models of a kind are broken, the usual order applies. The runtime forgets this state when it restarts. The alarm `model failures` fires too |
| `test.model.failure` | Runtime | `error_class`, `error_code` | A model call failed (`test.work.failure` then usually says `model_unavailable`). `error_code` is the provider's HTTP status with its error code when it answered (`http_503`, `http_400_content_filter`), a fixed code of the runtime (`model_response_limit`), or else the stage that failed: `identity` (token), `admission` (recording or dispatching the attempt) or `request` (no answer, for example `APIConnectionError`). Without a provider answer the attempt settles 60 s after the request started, or is cancelled when the test's close spends its 10 s budget (see [scaling](scaling.md)) |
| `test.work.failure` | Runtime | `error_class`, `error_code` | A text or speech work item failed: for example `model_unavailable` names a failed model call. `model_unavailable`, `work_deadline_exceeded`, `work_busy` and `progress_unavailable` (an agent called `report_progress`, which agents don't have, in text or voice) end only that item; other codes end the session. In the first seconds of a voice session, `work_deadline_exceeded` can mean that the greeting's model request outlasted the caller's request; `work_busy` means that another model request still ran |
| `test.speech.unobserved` | Runtime | `end_ms`, `since_first_frame_ms`, `since_last_frame_ms` | A call that the runtime seemed not to hear. The entry appears at most twice per call, once for each case. If `since_last_frame_ms` is missing or over 10000, the caller's words did not count, because no caller audio was forwarded in the last 10 s: no request, no renewed idle limit and no interruption. Otherwise the words counted, and the entry only says that GPT-Live's clock (`end_ms`) was more than 2 % plus 10 s ahead of `since_first_frame_ms`. That clock also moves forward with every text the runtime appends, so this is normal in longer calls |
| `test.session.failure` | Runtime | `error_class`, `error_code`; for `playback_credit_exhausted` also `pending_bytes`, `since_played_ms`, `since_client_ms` | An error ended a running voice session, which the browser shows as "Unavailable": for example `live_unavailable` names a failed Live segment and `speech_transition_unavailable` a failed agent change. `playback_credit_exhausted` means the browser acknowledged no played audio for 8 s; a small `since_client_ms` with a large `since_played_ms` points at the browser's playback (for example a Bluetooth headset switching profile), both large at the network or relay |
| `test.clock.refused` | Both | `error_code` | The system clock moved by more than the allowed skew against the clock that measures elapsed time, or that clock went back. `error_code` is `test_clock_unavailable` in the management app and `clock_unavailable` in the runtime. Open test sessions then end, and new ones can be refused until the clock has caught up; restart the app if they stay refused. A backward step within the allowed skew is tolerated and not logged. Small steps that together exceed it before the clock has caught up count as one larger step. One entry per refused step |
| `test.relay.failure` | Management | `error_class`, `error_code`, `received_close`, `sent_close`, `browser_close` | The browser saw "Unavailable" or "cleanup pending" after an unexpected relay close; `browser_close` 1008 with a code such as `invalid_test_generation` names a frame the relay refused |

A management start that fails with `store_unavailable` also logs one `management.startup.failure` line at
`ERROR` with `error_codes`: the fixed codes along the failure, outermost first, for example
`["management_composition_unavailable", "configuration_store_unavailable", "invalid_snapshot"]`. Anything
that is not a fixed code (a message or value) is left out.

With [summaries on](conversation-records.md#the-two-values), the runtime also logs one
`conversation_record.summary` for each attempt to write a short summary: `reason_code` `written` or `failed`, the
duration in `value` (`latency_ms`), `question_tokens` and `answer_tokens`. It has a correlation id and a trace of
its own, so nothing in it leads to the conversation, and it never has a cause, because that could quote the
conversation. A `failed` doesn't count in `caller.dependency.failures`. There is no entry if the person said
nothing, the conversation went on, or more than 256 conversations already waited.

Library request logs (Azure SDK HTTP lines with headers, `httpx`, the runtime's access log) are kept at warning
level, so the container logs hold the structured application events and library warnings only.

## Slot Release Events

Since feature 008 every failed test frees its slot within 30 s (see
[slot release](scaling.md#slot-release-after-a-failure)). `test.slot` and `test.cleanup` record it. They and
the other events of a running test carry no content:

| Event | Outcome and reason | Fields | Meaning |
|-------|--------------------|--------|---------|
| `test.slot` | `success`, `released` | `failure` (`live_start`, `live_connection`, `live_unconfirmed`, `model`, `state_store`, `browser`, `restart`, `cleanup`, `other`), `unconfirmed` (`true`/`false`), `by` (`close`, `sweep_fenced`, `sweep_owner`); measurement `slot_release_seconds` from the failure to the release | A failed test's slot was released |
| `test.check` | `success`, `recovered`; `failure`, `ended` | `cause` of the first bad check (`state_slow`, `state_refused`, `sign_in_unavailable`); `check_seconds` from the start of that check to the end of the disturbance | A check of a running voice call was slow or failed and had to be repeated (see [repeated checks](#repeated-checks)) |
| `test.cleanup` | `failure`, `unconfirmed` | `unconfirmed` (`live`, `model`, `live+model`) | A release used `released_unconfirmed` evidence: GPT-Live did not confirm the close within 5 s, or a model request was cancelled at the close deadline |
| `test.idle.question` | `success`, `asked`; `failure`, `unavailable` | `moment` (`true`/`false`): whether the caller had asked for a moment, so the question came after at least 60 s | A silent caller was asked whether they are still there (see [idle time](../conversation-endpoints.md#idle-time)). `unavailable`: GPT-Live did not take the question, so the call ends without it after another idle limit |
| `test.session.end` | `success` when the goodbye was heard, `failure` when not; reason `inactivity`, `time_limit` or `other` | `goodbye` (`delivered`, `fallback`, `not_delivered`), `cancelled_wait` (`true`/`false`); measurement `goodbye_seconds` from the start of `closing` to the end of the goodbye | The service ended a voice call after a goodbye (see [server-side end](../conversation-endpoints.md#server-side-end)). Many `fallback` or `not_delivered` mean the Goodbye agent is slow or GPT-Live did not speak in time |

### Repeated checks

Once per second, the runtime checks a voice call or a simulated caller against the stored state and the
sign-in service. A check that is slow or gets no answer doesn't end the call: the runtime repeats it until
one succeeds, or until the last success is 5 seconds ago. Each such disturbance writes one `test.check`
line with the correlation ID of the call:

- `recovered`: a check succeeded, and the call went on.
- `ended` (`ERROR`): the call ended during the disturbance. That doesn't say why: a caller can also hang up
  at that moment. If the disturbance was the reason, the `test.slot` line of the same call says
  `state_store`, also if the cause was the sign-in service.

`state_slow` means that the store gave no answer within the limit. `state_refused` is every other failed
read, also a broken connection or an unreadable answer. `sign_in_unavailable` means that the sign-in
service gave no answer. Single `recovered` lines need no action. If they become frequent, or if calls end
with `state_store`, check the store or the sign-in service at that time.

There is no line for a text conversation, for a start, or for a slow read that only the sound met. A
call that ends while its first slow check is still waiting for an answer has none either.

### Slow slot release

The `slow-slot-release` log alert fires when any `test.slot` has `slot_release_seconds` above 30 in the
15-minute window (evaluated every 5 minutes; owner: the runtime on-call). To respond:

1. Find the event and read `by` and `failure`:

   ```kusto
   ContainerAppConsoleLogs_CL
   | where Log_s has "slot_release_seconds"
   | extend entry = parse_json(Log_s)
   | where todouble(entry["value"]) > 30
   | project TimeGenerated, failure = tostring(entry["failure"]), by_ = tostring(entry["by"]), seconds = todouble(entry["value"])
   ```

2. `by` `sweep_owner` points at a replica that stopped writing heartbeats (restart, crash, a long store
   outage); check the `replicas` and `restarts` alerts. `by` `sweep_fenced` means the close could not release the
   slot (store outage or a failure during cleanup); check `test.cleanup` and `test.admission.failure` around it.
3. Check that no slot is still held: run `python -m caller_runtime.recovery` (preview) in the runtime container.
   A slot it lists is a defect: report it with the session's events (see
   [instance loss](scaling.md#instance-loss-and-dependency-failure)).

### Waits

Every voice delegation records how its wait ended (feature 008, see
[waits](../conversation-endpoints.md#waits)). The event carries no cue, transcript or answer text.

| Event | Outcome and reason | Fields | Meaning |
|-------|--------------------|--------|---------|
| `test.wait` | `success` for `answer`, `cancelled` and `closing`; `failure` for `failed` and `budget` | `remarks` (`0` to `10`), `first_remark_seconds` (only when a remark was spoken); measurement `wait_seconds` from the delegation to the end | A voice wait ended: at the answer, a failure, a cancellation, the 30 s work budget or the start of a server-side end |

There is no waiting sound: the instruction was removed after the listening check of feature 008
(research R11), so the caller hears silence between remarks.

**SC-004 (the caller hears that the work goes on).** The first remark comes after 2.5 seconds (or,
when GPT-Live said something itself after the request, 4 seconds after those words) and later
ones after 5, 6, 7 and then 8 seconds without a word:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.wait"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.wait"
| summarize n = count(), p90_first_remark = percentile(todouble(entry["first_remark_seconds"]), 90),
    remarks = avg(todouble(entry["remarks"])) by reason = tostring(entry["reason_code"])
```

`p90_first_remark` at about 6 seconds is normal when GPT-Live often says something itself first.
Clearly higher values mean remarks are held back by speech (long caller turns or long GPT-Live
sentences) or the runtime is overloaded. Many `budget` ends point at slow agents or
tools (compare `test.latency` `work_seconds`); many `failed` ends at the model or the
capabilities (compare `test.work.failure`).

### Turn timing

Every answered, interrupted or failed turn is logged once, also when no client asked for its timing
(feature 125, see [turn timing](../conversation-endpoints.md#turn-timing)). The events carry fixed
words, yes/no values and durations only.

| Event | Service | Outcome and reason | Fields | Meaning |
|-------|---------|--------------------|--------|---------|
| `test.turn` | Runtime | `success` for `completed` and `interrupted`; `failure` for `failed` | `kind`; `delegated`, `estimated`; the whole time in `value` with `measurement` `turn_seconds`; `start_seconds`, `agents_seconds`, `answer_seconds` as fields of their own; `handover`, and for voice `early`, `written_seconds`, `rest_wait_seconds`, `pause_seconds` (below) | Where the time went: before the agents, in them and after them. A failed or interrupted turn has the time so far. Seconds stop at 600 |
| `test.turn_timing.dropped` | Management | none | the mode | The console received a timing event it couldn't validate and dropped it. The conversation went on. In a call of a simulated caller, the turn then counts as one without a time |

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.turn"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.turn"
| where tostring(entry["measurement"]) == "turn_seconds"
| summarize n = count(), p90_turn = percentile(todouble(entry["value"]), 90),
    p90_start = percentile(todouble(entry["start_seconds"]), 90),
    p90_agents = percentile(todouble(entry["agents_seconds"]), 90),
    p90_answer = percentile(todouble(entry["answer_seconds"]), 90)
    by kind = tostring(entry["kind"]), delegated = tostring(entry["delegated"]),
    reason = tostring(entry["reason_code"])
```

In voice the first sentence of an answer is spoken while the agent still writes, and the answer
begins with its first spoken word. `start_seconds` plus `agents_seconds` is the time at which the
voice got it. These fields show what that saves (features 587 and 675):

| Field | Meaning |
|-------|---------|
| `handover` | At least one handover was applied in this turn |
| `early` | The voice got the first sentence before the agent had finished |
| `written_seconds` | From the caller's last words until the agent had finished the answer; missing if it never did |
| `rest_wait_seconds` | From the finished answer until the voice got the rest of an early answer; missing if there was no rest or it was never given. A second attempt doesn't change it |
| `pause_seconds` | The silence before the rest of an early answer: the longest one between the moment the voice got the rest and the first sound after its words were noticed. Missing if there was no silence of at least 0.2 seconds. It can also be a natural pause between two sentences, so a short value alone doesn't mean that the agent was slow |

Lines from before the change that added a field don't have it. That means unknown, not zero.

To find the cause of a long pause, add `written_seconds` and `rest_wait_seconds`. The sum is when the
voice got the rest, counted from the caller's last words. Compare it with `turn_seconds`, the first
spoken word:

| When the voice got the rest | Who caused the pause |
|-----------------------------|----------------------|
| Before or soon after the first word | GPT-Live: it had the rest in time and went on late |
| Much later, and `rest_wait_seconds` is small | The agent wrote slowly |
| Much later, and `rest_wait_seconds` is large | The runtime held the finished rest back |

A rest that is finished before the first word waits for that word. That wait causes no pause.

The runtime recognizes the rest only by its words, and words of the caller end the measurement. So
`pause_seconds` can be too short. Compare it with a few recordings before you rely on it.

To compare with earlier calls, use `turn_seconds`, the `value` of `test.turn`. Don't use
`work_seconds` of `test.latency` for that: since feature 587 it includes the time in which the
runtime watches whether the rest of an early answer is spoken. It can therefore be several seconds
longer although the caller didn't wait for it.

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.turn"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.turn" and tostring(entry["kind"]) == "voice"
| where tostring(entry["reason_code"]) == "completed" and tostring(entry["delegated"]) == "true"
| summarize n = count(), p50_turn = percentile(todouble(entry["value"]), 50),
    p90_turn = percentile(todouble(entry["value"]), 90),
    p90_written = percentile(todouble(entry["written_seconds"]), 90),
    p90_rest_wait = percentile(todouble(entry["rest_wait_seconds"]), 90),
    p90_pause = percentile(todouble(entry["pause_seconds"]), 90)
    by early = tostring(entry["early"]), handover = tostring(entry["handover"])
```

`test.turn_timing.dropped` points at a runtime and a console from different versions.

## Load of the runtime

While at least one conversation runs, the runtime writes `runtime.load` every 30 seconds. Without a
conversation there is no such line, and a short conversation between two lines leaves none. The line
has no content and no ID of a person, conversation, run or technical caller.

| Field | Meaning |
|-------|---------|
| `conversations` | How many of the five places are in use when the line is written. A simulated call takes two |
| `processor_percent` | The app's processor time in the last 30 seconds. 100 is all that the app may use |
| `processor_limit_known` | Whether the app could read from its container how much it may use. If `false`, 100 is one whole processor |
| `memory_mib` | The app's memory in MiB; missing if the system doesn't tell it |
| `longest_delay_seconds` | How late the event loop was at most in the last 30 seconds. All conversations share it, so each of them waited that long |

Read the values together:

- `processor_percent` near 100 means that the app has no processor time left.
- A long delay with a low `processor_percent` means that one step held up all conversations.
- Memory that stays higher after each run points at something that isn't released.

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "runtime.load"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "runtime.load"
| project TimeGenerated, conversations = toint(entry["conversations"]),
    processor = todouble(entry["processor_percent"]), known = tostring(entry["processor_limit_known"]),
    memory = toint(entry["memory_mib"]), delay = todouble(entry["longest_delay_seconds"])
| order by TimeGenerated asc
```

A run can hold two calls at the same time, so entries of both can have the same second. Don't tell the
calls apart by their time. `runtime.load` counts all conversations of the runtime, not those of one run.

### Missing log lines

The runtime writes its log in a thread, so a blocked output of the container never holds up a
conversation. Up to 4,096 lines wait in their order. If more come, the new ones are dropped, and one
line says how many are missing:

```json
{"event": "log.dropped", "severity": "WARNING", "outcome": "failure", "count": "12"}
```

It stands where the lines are missing. At a normal end, the runtime writes the waiting lines for at
most two seconds. Alarms that read the log can miss what was dropped.

## Frontend and Status Events

The management frontend and the status checks add these events (feature 005). Apart from the numbers in
`live.read`, every field and value comes from a closed set in the services' `observability.py`; a value
outside it is refused, so no name, account, prompt, setting value, host or token can reach the log.
Failures are logged at `WARNING` (management) or `ERROR` (runtime), except where the table says otherwise.

| Event | Service | Fields | Read it when |
|-------|---------|--------|--------------|
| `ui.page_view` | Management | `page`, `outcome` (`shown`, `login`, `no_access`, `role_required`) | Users report they cannot reach a page: `role_required` and `no_access` show a role gap |
| `auth.sign_in` | Management | `outcome`, `reason` (`none`, `invalid_response`, `unavailable`, `capacity`) | Sign-in failures rise: `invalid_response` points at the identity provider answer, `capacity` at the session store |
| `auth.session_extend` | Management | `outcome` | "Stay signed in" fails: the session or the sign-in token ended |
| `configuration.rule_refused` | Management | `outcome` (`refused`), `rule`, `item_kind` | Editors hit a graph rule repeatedly: the rule name shows which one |
| `conversations.read` | Management | `outcome` (`success`, `failure`), `duration_ms`, `rows` (only when a read of rows succeeds), `filters` (names of `channel`, `outcome`, `community`, `revision`, `agent`, `tool`, `id`, `time`, never their values) | Users report "Conversations unavailable", a missing number or a slow Conversations page: `failure` means the page could not read the records, or that a newer read of the same person ended this one. A few of them are normal when someone has several tabs or changes filters quickly. Failures are also normal while records are [switched off](conversation-records.md#switch-off) |
| `conversations.detail` | Management | `outcome` (`success`, `failure`), `duration_ms` | Users report "Timeline unavailable" on the Conversations page: `failure` means the page could not read that one record. A record that no longer exists counts as `success` |
| `conversations.export` | Management | `outcome` (`success`, `failure`), `duration_ms` (includes waiting for another export), `count` (conversations in the file, only when a file was sent) | Users report "Export failed" on the Conversations page: `failure` means a read, the audit record or the time limit of 60 seconds failed. Too many matches, more than 10 MB, no match, and leaving the page count as `success` without a `count`. A refused export writes no event |
| `conversations.insights` | Management | `rule` (`interruptions`, `moves`), `outcome` (`success`, `failure`, `skipped`), `duration_ms`, `findings` (their number, before the three largest are chosen) | Users report "Insights unavailable" on the Conversations page: `failure` means the records could not be read, `skipped` means the rule had more to read than fits in 60 seconds. One event per rule and calculation, at most once an hour unless one fails, a new revision is published or someone selects **Retry**; kept results and refused users write none |
| `status.check` | Management | `outcome`, `text`, `voice` (`reachable`, `unreachable`, `unknown`) | The Status page shows the runtime or a model unreachable |
| `overview.kpis` | Management | `range` (`1h`, `24h`, `7d`), `outcome`, `duration` (`under_1s`, `1s_to_5s`, `over_5s`) | The Overview says "Metrics unavailable": failures point at the runtime's [conversation records](conversation-records.md). One event per read of a range; kept results and refused users write none, and no count is logged. Failures are also normal while records are [switched off](conversation-records.md#switch-off) |
| `overview.traffic` | Management | The same fields and values as `overview.kpis` | The Overview says "Traffic data unavailable" or "Routing data unavailable" although the counts could be read: the published revision with the names of the communities could not be read in 5 seconds, or voice and text of an interval don't add up to its total. One event per page load or refresh; refused users write none, and no name or count is logged |
| `reflex_event_refused` | Management | `outcome` (`failure`) | A page stops reacting: the app refused an event that it doesn't know or whose values don't fit. A few right after an update come from pages that are still open. Many point at an error in a page or at changed messages (see [Malformed socket events](../security.md#malformed-socket-events)) |
| `browser_error_reported` | Management | `outcome` (`failure`) | A page failed in someone's browser. The entry never says what the browser reported, because that text can be anything (see [Errors from the browser](../security.md#errors-from-the-browser)). Many after an update point at an error in a page: open the page and read the browser's console |
| `status.probe` | Runtime | `outcome`, `measurement` (`text_probe_seconds` or `voice_probe_seconds`), `value` | A model is unreachable: a failure means the token or the TLS connection to the model host did not succeed within 2 seconds |
| `live.read` | Management | `outcome`, `duration_ms` and, on success, the counts `total`, `voice`, `text` | The Overview says "Live data unavailable". It is logged only when the outcome changes, a failure at `ERROR`: the last entry shows whether the runtime's live read or the published names can be read now. Failures are also normal while records are [switched off](conversation-records.md#switch-off) |

### Interpreting page views

Group `ui.page_view` by `page` and `outcome`. The shipped shell uses `dashboard`,
`communities`, `settings`, `test` and `status`. The [isolated v2 candidate](../management-frontend.md#console-v2-candidate)
uses `overview`, `studio`, `channels`, `test` and `status` respectively. Both recognize `login`.
A bookmark replacement records the destination, not a second view for the alias. Unknown IDs
produce no page event. Never add raw URLs, account, tenant, environment labels or badges to this event.

For `login`, check the session and sign-in events first. For `no_access`, check whether either
role is assigned. For `role_required`, compare the destination with the
[role table](../management-frontend.md#pages-routes-and-roles), including the tester-only policy.
Do not widen grants to fix a route mismatch. If the image, routes or reviewed fingerprint
disagree, stop promotion. Keep the working version serving or restore the previous
[image, settings and fingerprint together](../environments.md#console-v2-display-settings).
Recheck legacy sign-in, allowed and denied bookmarks, titles and page IDs.

## Greeting, Spoken Parts and Progress Events

The modality-aware conversation (feature 006) adds these runtime events. They use the same
structured schema (`event`, `outcome`, `reason_code`, `kind` = `voice` or `text`, and for timings
`measurement` and `value`) and never carry greeting, answer, note or progress text.

| Event | Outcome | `reason_code` | `measurement` | Emitted when |
|-------|---------|---------------|---------------|--------------|
| `test.greeting` | success | `ready` | `greeting_seconds` | The first greeting output arrived within 5 s of ready (voice: first output audio; text: first text delta) |
| `test.greeting` | success | `fallback` | `greeting_seconds` | Text only: the fixed fallback greeting was sent |
| `test.greeting` | failure | `deadline` | `greeting_seconds` (time of first audio, or 5.0 if none) | Voice: no greeting audio within 5 s, the request was cancelled. Text: the greeting arrived late |
| `test.greeting` | success | `skipped` | none | Voice only: the caller spoke or a delegation arrived before the greeting |
| `test.speech_parts` | success | `ready` | `parts`, `dropped_parts` | A spoken reply needed more than one part, or parts were dropped |
| `test.delivery` | success | `caller_spoke`, `no_words` | none | Voice only: nobody heard an answer (feature 542) or its rest after an early first sentence (feature 587), so it was sent once more. `no_words` means no word of GPT-Live within 4 seconds. If words come later but before the second attempt, the answer counts as heard and there is no event |
| `test.delivery` | failure | `caller_spoke`, `no_words`, `newer_request`, `closing`, `budget` | none | Voice only: an answer, or its rest after an early first sentence, was not delivered. For a rest, `caller_spoke` can also mean that the caller said "stop". The reason says why it was lost, or why it wasn't sent again |
| `test.progress` | failure | `fallback_line` | none | Voice only: the work failed and the fixed failure line was spoken |

**SC-001 (voice greeting on time).** At least 90 % of voice sessions where the caller stays silent
hear the greeting within 5 seconds. The events land in `ContainerAppConsoleLogs_CL` as one JSON
line in `Log_s`:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.greeting"
| extend entry = parse_json(Log_s)
| where tostring(entry.event) == "test.greeting" and tostring(entry.kind) == "voice"
    and tostring(entry.reason_code) != "skipped"
| summarize total = count(),
    on_time = countif(tostring(entry.outcome) == "success" and todouble(entry.value) <= 5.0)
| extend rate = todouble(on_time) / total
```

It passes with `total >= 20` and `rate >= 0.9`. Many `deadline` failures point at Welcome-agent
latency (compare `test.latency`); many `fallback` events in text point at the same.

## Handover, Delegation and History Events

The shared conversation history (feature 007) adds `test.handover` and `test.history` and new
fields on `test.delegation` and `test.latency`. Every event carries the session's correlation id
(`correlation_id`) and, inside a traced request, its `trace_id`. None carries messages,
transcripts, tool arguments or results, instructions, descriptions or configuration; the fields
are closed sets.

| Event | Outcome | `reason_code` | Fields | Emitted when |
|-------|---------|---------------|--------|--------------|
| `test.handover` | success | `applied` | `source_role`, `destination_role`, `path` | A handover was applied, the Welcome → Routing move (`path` = `lifecycle`) included |
| `test.handover` | failure | `refused_graph`, `refused_stale`, `refused_budget`, `refused_step_limit` | `source_role`, `destination_role`, `path` | A handover was refused when it was applied; the active agent stayed |
| `test.delegation` | success / failure | `ready` / `invalid_input` | `first_role`, `handled_role`, `handed_on` (`true`/`false`), `untranscribed` (`true`/`false`), `transcript_gap_seconds` (0 to 600, optional) | A voice delegation's work item ended: `ready` when the request had words and was passed on to the active agent, also when that agent asked back or the work failed after that. `invalid_input` when there were no words after the transcription wait and the voice assistant was told to ask the caller to repeat the request, or when the request failed before that. `first_role` handled it first, `handled_role` last; `untranscribed` means that words of the caller were still missing when the transcription wait ended: the last transcribed word ends more than 1.5 seconds before the handover, or the request has no transcribed word. `transcript_gap_seconds` is the time from the end of that word to the handover, 0 if the word ends later; it is left out if the request has no transcribed word |
| `test.history` | success | `ready` | `history_kib` | At every applied handover: the size of the history the destination continues with |
| `test.history` | success / failure | `condensed` / `limit` | `history_kib` | Condensing ran / the conversation ended at the limit |
| `test.latency` | success | `ready` | `path`; measurement `handover_seconds` | From the handoff to the destination's first output |
| `test.latency` | success | `ready` | measurement `transcription_wait_seconds` | The transcription wait of a voice delegation |
| `test.routing.offer` | success | `limited` | measurement `agents_left_out` (`0` to `200`) | Routing got a model request without this many of the agents it may hand over to, or an ordinary agent without the way back to the entry agent of its community (`1`), because the request would have become too large. `0`: an ordinary agent kept all its handovers, but not the text about what other communities do and the choice "not sure", which are left out first. Emitted again only when the number changes for the same agent. The event names no agent. If it comes often for Routing, link the entry agent to the agents of its community: an agent that is left out is then reached through the entry agent. That doesn't bring back a way back that is left out. There, shorten the prompts and descriptions of the agents, so that the request gets smaller |
| `test.switch` | success / failure | `ready` / `unavailable` | measurement `switch_seconds` | A person chose **Switch to text** in a call: whether the words were stored and the call ended, and how long it took. After a failure the call went on, or it ended during the switch, for example because the person chose **End** |
| `test.model.request` | success / failure | `ready`, `interrupted` / `unavailable`, `deadline` | `role`, `model` (`strong`, `fast`, `strong_for_fast`), `first` (`true`/`false`), `connection_reused` (`true`/`false`), `request_seconds`, `input_tokens`, `cached_tokens` | Each request of an agent to its text model ended, also for the greeting and the goodbye. `strong_for_fast`: the agent is set to "Fast", but the environment has no second model. `first`: the first request of this agent in the conversation. `interrupted`: the caller went on or the conversation ended. The two token fields are missing without an answer. A request that was never sent has no entry. The entry triggers no alert |

Roles are `welcome`, `routing`, `goodbye` and `ordinary`; `path` is `peer` (within a community),
`direct` (a community connection to the entry agent), `routing` (to or from Routing) or
`lifecycle`; `history_kib` is `<16`, `16-64`, `64-128`, `128-192` or `>=192`.

**Handover outcomes** by mode, outcome, reason and path, in 5-minute bins:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.handover"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.handover"
| summarize handovers = count() by bin(TimeGenerated, 5m), mode = tostring(entry["kind"]),
    outcome = tostring(entry["outcome"]), reason = tostring(entry["reason_code"]),
    path = tostring(entry["path"])
```

**SC-005 (answer after a handover).** The latency by path; record p50 and p90 in
[capacity](../capacity.md). There is no pass threshold for them:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "handover_seconds"
| extend entry = parse_json(Log_s)
| where tostring(entry["measurement"]) == "handover_seconds"
| summarize p50 = percentile(todouble(entry["value"]), 50),
    p90 = percentile(todouble(entry["value"]), 90), n = count()
    by path = tostring(entry["path"]), mode = tostring(entry["kind"])
```

The target is met when no acceptance run ends with `work_deadline_exceeded` (shown on the Test page)
and no handover was refused for the budget:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.handover"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.handover" and tostring(entry["reason_code"]) == "refused_budget"
| summarize refused_budget = count()
```

**SC-009 (every handover and delegation observed).** After the acceptance runs, the counts match
the handovers and voice delegations recorded in the review checklist, and `max_delay_s` is at
most 300:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.handover" or Log_s has "test.delegation"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) in ("test.handover", "test.delegation")
| extend delay_s = datetime_diff("second", ingestion_time(), todatetime(entry["timestamp"]))
| summarize events = count(), max_delay_s = max(delay_s)
    by event = tostring(entry["event"]), mode = tostring(entry["kind"])
```

**P4 (transcription wait).** After the first deployment and at least 20 voice delegations:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.delegation" or Log_s has "transcription_wait_seconds"
| extend entry = parse_json(Log_s)
| extend wait = iff(tostring(entry["measurement"]) == "transcription_wait_seconds",
    todouble(entry["value"]), real(null)),
    gap = todouble(entry["transcript_gap_seconds"])
| summarize delegations = countif(tostring(entry["event"]) == "test.delegation"),
    untranscribed = countif(tostring(entry["event"]) == "test.delegation"
        and tostring(entry["untranscribed"]) == "true"),
    wait_p50 = percentile(wait, 50), wait_p90 = percentile(wait, 90),
    gap_p50 = percentile(gap, 50), gap_p90 = percentile(gap, 90)
| extend untranscribed_share = todouble(untranscribed) / delegations
```

If `untranscribed_share` is above 0.1, raise `CALLER_TRANSCRIPTION_WAIT_SECONDS` within 0–2 s, but only if some waits end between 0 and the configured value (the transcript caught up while waiting). On int none did, so a longer wait only delayed the work and int uses 0 s ([R15](../../specs/007-shared-conversation-history/research.md#p4-results-int-t086)).

Since feature 715 a request counts as untranscribed only if the gap is above 1.5 seconds. Before, any gap counted, also the short silence before every handover, so don't compare shares from before and after that change. To check the limit, compare `gap_p90` with 1.5: complete requests should stay clearly below it. If agents still ask for the rest of complete requests, or miss that a caller was cut off, look at `transcript_gap_seconds` of those calls and change `TRANSCRIPT_GAP_SECONDS` in `services/conversation.py`.

**The two text models (feature 605).** Which model answered, how long it took and how much of the
instructions it reused:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.model.request"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.model.request" and tostring(entry["reason_code"]) == "ready"
| summarize n = count(), p50 = percentile(todouble(entry["request_seconds"]), 50),
    p90 = percentile(todouble(entry["request_seconds"]), 90),
    read = sum(tolong(entry["input_tokens"])), reused = sum(tolong(entry["cached_tokens"]))
    by model = tostring(entry["model"]), role = tostring(entry["role"]),
    first = tostring(entry["first"]), mode = tostring(entry["kind"])
| extend reused_share = todouble(reused) / read
```

- `request_seconds` runs from the moment the request is ready to the end of the answer, or to the
  moment when the runtime stopped waiting. It also contains a wait for a connection, opening a new
  one, and the write of the admission: the runtime records each request in its shared state before
  it sends it.
- Compare `first` = `true` with `first` = `false`: a later request repeats what the agent's
  earlier one contained, so its `reused_share` should be higher. The request for the first answer
  also asks the agent to say that it is an AI. That stands at the end of the instructions, so the
  next request can reuse only what comes before it.
- `cached_tokens` = `0` can mean that the request was shorter than 1,024 tokens (the service reuses
  nothing below that), that the service no longer had the beginning, or that it reports no number.

**Is the wait for an open connection worth it?** A request that directly follows another one waits
up to 50 ms for its connection (`CONNECTION_WAIT_SECONDS` in `adapters/foundry_text.py`). Only the
first handover of a conversation shows whether that helps, so the query takes the first request of
the agent that Routing hands over to, and leaves out every later agent:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "test.model.request"
| extend entry = parse_json(Log_s)
| where tostring(entry["event"]) == "test.model.request" and tostring(entry["first"]) == "true"
    and tostring(entry["role"]) == "ordinary"
| extend at = todatetime(entry["timestamp"]), connection_reused = tostring(entry["connection_reused"])
| summarize arg_min(at, connection_reused)
    by conversation = tostring(entry["correlation_id"]), mode = tostring(entry["kind"])
| summarize conversations = count(), opened = countif(connection_reused == "false") by mode
```

- If `opened` is close to 0, the wait can stay. If it is about one for each conversation, the wait
  is in vain and can go.
- `first` is per agent, so it is also `true` for Routing and for every further agent. Routing's own
  first request follows the caller's words and not another request.
- Don't judge by later handovers. After a wait in vain a second connection is open, so they show
  `true` although they lost the 50 ms as well. For the same reason, `true` alone proves nothing.
- `false` is normal for the greeting of a text conversation, after an interruption and after more
  than 45 seconds without a request.
- `connection_reused` = `true` together with `reason_code` = `unavailable` can mean that the service
  closed a quiet connection just as the request was sent. If that happens often, shorten
  `IDLE_CONNECTION_SECONDS` in the same file.

### Handover failures

The `handover-failures` alert fires when more than 20 % of at least 10 handovers in the 15-minute
window were refused. Its owner is the runtime on-call.

1. Run the handover outcomes query above for the window and note the dominant `reason_code` and
   `path`.
2. `refused_graph`: agents ask for destinations the published graph does not allow. Compare the
   last publication with the one before, check that custom platform rules still contain the
   "Handover rules:" block (the Test page shows a notice when they do not), and that agent and
   routing descriptions are clear. Publish a correction or roll back to the earlier revision.
3. `refused_budget`: chains are too long for the work budget. Look for a
   loop between two agents (the same `path` repeating) and for slow model answers in
   `test.latency` (`handover_seconds`, `work_seconds`). Remove the loop in the graph or the
   prompts; do not raise the budget without a plan review.
   A loop that ends at the step limit isn't refused and doesn't raise this alert: the last agent
   answers, and the loop shows as repeated `applied` handovers of one conversation, mostly with the
   path `peer`. `refused_step_limit` is only a safety net; treat it as a runtime defect.
4. `refused_stale`: two changes raced in one session. A few are expected; many point at a runtime
   defect. Preserve the logs and open an incident.
5. Record the cause and the action in the incident; close the alert only after the failure share
   is back below 20 %.

## Conversation record drops

`alert-record-drops` exists together with the
[storage of conversation records](conversation-records.md#the-two-values), also while recording is off, and is
protected from destruction. It notifies the environment's
action group when **two or more distinct
five-minute UTC bins** in the last 15 minutes contain a runtime write drop. It evaluates
every five minutes. A burst in one bin does not trigger it. The configured `alerts.owner`
owns the incident and coordinates with the runtime on-call.
See the [conversation records runbook](conversation-records.md) for deployment settings,
read and status diagnostics, restore checks and rollback.

1. Check caller availability and `/v1/status` first. Recording is best effort: keep calls
   running. During a store outage, record reads can return `503 records_unavailable`.
   Treat missing counts and timelines for the affected period as incomplete, not zero.
2. Run this query in the environment workspace. Compare `dropped` with `written` and
   `failed` and check read latency. Count only `dropped` for loss: a failed write can
   also cause a drop. Successful retries, late turns after goodbye and confirmed missing
   continuations are not drops. An unresolved continuation at the deadline is a drop.

   ```kusto
   ContainerAppConsoleLogs_CL
   | where TimeGenerated >= ago(15m)
   | extend entry = parse_json(Log_s)
   | where tostring(entry.service) == "caller-runtime"
   | where tostring(entry.event) in ("conversation_record.write", "conversation_record.read")
   | summarize events = count(), p95_ms = percentile(todouble(entry.value), 95)
       by bin(TimeGenerated, 5m), operation = tostring(entry.event), reason = tostring(entry.reason_code)
   | order by TimeGenerated desc
   ```

3. Check Cosmos availability, throttling and latency, runtime identity access to
   `conversation-records`, private connectivity and recent deployment changes. For queue
   pressure, compare traffic and turn cadence with the write budget. Do not bypass the
   rate limit, grant operators database access or enable payload logging.
4. After recovery, verify new writes resume within 30 seconds under traffic without
   restarting. Confirm authenticated reads succeed and new conversations finish normally.
   Escalate if writes do not resume or callers are affected. Record the gap and corrective
   action, and verify drops stop across a full evaluation window. **Do not backfill**
   from transcripts, audio or text history, or replay calls to reconstruct records.

## Recording alerts

Operations owns the five severity-2 `alert-recording-*` rules when storage is bound.
They evaluate every five minutes through the environment action group. Follow the
[recordings runbook](recordings.md) for containment, evidence and recovery.

| Suffix | Trigger | First check |
|---|---|---|
| `capture` | Any `recording.failed` in 5 minutes | Bound, queue pressure, codec or private store failure |
| `overdue` | `recording.sweep` reports `lag_seconds` over 7,200 in 5 minutes | Oldest overdue start, lifecycle, delete grants and audit |
| `heartbeat` | No successful sweep in 2 hours | Management replicas, binding, scan failures and log ingestion |
| `audit` | Latest reason for a correlation is `audit_unavailable` and first failure at least 5 minutes ago (15-minute window) | Cosmos availability and pending outcomes |
| `pending` | Any owner erasure stalled for 5 minutes, or no successful durable check in 5 minutes | Check `recording.run_check`, audit connectivity, drain, version conflicts and checkpoint writes |

Compare `recording.started`, `recording.refused`, `recording.finished` and `recording.failed`
by outcome and fixed reason. Check `caller.recording.workers`, recording queue saturation and
`caller.recording.store.duration`, which includes repeated attempts and the pauses between
them. `recording.recovered` is one line for each storage fault that a recording survived: the
reason of the last failed attempt (`storage_timeout` or `storage_unavailable`) and
`duration_ms`, from the first failed attempt until storage had the write. It raises no alert;
many of them point to slow storage. `recording.played` covers audio ranges and peaks (reason
`peaks` on success); `recording.deleted` covers individual and system expiry actions;
`recording.run_deleted` reports counts and marks a pending owner checkpoint with
`owner_pending=1`, even on a first `503` without a prior `202`. These request events
aid diagnosis; their age does not determine whether an operation is still pending.

At startup and every minute, management checks durable pending owner audits independently
of the hourly sweep. `recording.run_check` reports only `stalled=1` or `0`. The latest
successful sample in 15 minutes drives the alert. A failed check cannot clear a stall.
The five-minute clock starts at reservation and resets only on a confirmed checkpoint or
count change, never on a retry alone. Separate refusals do not qualify. Progress or
completion clears that run at the next successful check; another stalled run keeps the
alert active. Missing or stale checks require investigation even if no requests arrived.

Compare stream saturation,
`caller.recording.duration` by operation and `caller.recording.sweep.lag`. First byte is not
proof of rendered audio. Correlate by opaque references, never by exporting raw paths, text,
waveforms or credentials. A quiet alert window does not prove erasure or audit completion.

## Environment alerts

Each environment deploys its monitoring with the `monitoring` module (see [Platform](platform.md)): a Log Analytics
workspace that receives the container app logs and metrics, a workspace-based Application Insights component,
one action group and the alerts below. Every alert carries an owner and an HTTPS runbook link in its description;
the module rejects an alert without both. The environment file sets the thresholds, the retention, the daily cap
and the action group's e-mail receivers.

```mermaid
flowchart LR
    Apps["Runtime and management apps"] --> Logs["Console logs and platform metrics"]
    Logs --> Workspace["Log Analytics workspace"]
    Workspace --> Query["Log-query alerts"]
    Apps --> Metrics["Container Apps platform metrics"]
    Metrics --> Platform["Metric alerts"]
    Query --> Group["Action group"]
    Platform --> Group
    Models["Cost of the models"] --> Budget["Optional monthly budget"]
    Budget -->|"80 % and 100 %"| Group
    Group --> Owner["Alert owner and runbook"]
```

| Alert | Source | Fires when | First response |
|-------|--------|------------|----------------|
| `5xx` per app | Platform metric `Requests`, status category 5xx | The total exceeds `alerts.http_5xx_count` | Read the app's recent console logs for the failing route; check the dependency named by the event; do not restart before preserving the evidence |
| `restarts` per app | Platform metric `RestartCount` | The total exceeds `alerts.restart_count` | Read the start reason code in the logs ([Application live mode](application-live-mode.md)); a loop of `settings_*` codes means a bad deployment, roll back |
| `replicas` per app | Platform metric `Replicas` | The minimum drops below 1 | The app is not running; the revision is unhealthy or the environment is failing; run the environment check and roll back if needed |
| `cpu` and `memory` per app | Platform metrics `CpuPercentage`, `MemoryPercentage` | The average exceeds `alerts.cpu_percent` or `alerts.memory_percent` | Check for a stuck session; the apps have one replica, so a sustained value means the container size needs review |
| `dependency failures` | Log query over `test.alert` with `reason_code=dependency_failures` ([application alerts](#feature-002-application-alerts)) | The first such event in 15 minutes | Find the event in the workspace; `service` names the app, and its `test.*` events with `reason_code=unavailable` just before name the failed step. Then check the dependency (data store, vault, Foundry account) and the private endpoint state |
| `model failures` | Log query over `test.alert` with `reason_code` `model_broken` or `service_unavailable` ([application alerts](#feature-002-application-alerts)) | The first such event in 15 minutes | The runtime maintainer finds the event in the workspace. `test.model.broken` names a broken model, and `test.model.failure` or `test.live.failure` just before names its error. Then check this model and its quota in the Foundry account. For `service_unavailable`, callers were turned away: check both models of that kind first |
| `handover-failures` | Log query over `test.handover` | More than 20 % of at least 10 handovers refused | Follow [Handover failures](#handover-failures) |
| `record-drops` | Runtime `conversation_record.write` with `reason_code=dropped` | More than one affected five-minute bin in 15 minutes | Follow [Conversation record drops](#conversation-record-drops) |
| `budget-models` (optional) | Azure budget on the actual cost of the account with the models | The cost of the month reaches 80 % and 100 % of `monthly_model_budget` | Look at the cost of the account in Azure and decide whether to switch [evaluation](evaluation.md) off; nothing stops by itself |

The log-query alerts match the structured event fields the applications write. A change to those fields needs
a change to the queries. For `dependency failures`, a test in each application applies the deployed query to a
line that the application really logged, so such a change fails there.

Alerts evaluate on the platform. Nothing here proves that a notification reached a person: after the first
deployment the owner fires the check's `alert-test` (`check_environment.py --test-alert`), confirms receipt and
records it in the [acceptance record](../acceptance/int-environment.md). Until then the alerts are configured, not
shown to deliver.

### Cost warning for the models

The budget counts only the account with the models. **It doesn't watch any other cost**, such as the container
apps, the logs or the storage of evaluation. It only informs and stops nothing. Azure updates the cost with a
delay of hours to a day, so an e-mail can arrive after the limit is passed.

**Switch on:**

1. Check once that Azure bills the subscription in euros. The amount is in the billing currency.
2. Check that the identity of the deployment may write budgets (`Microsoft.Consumption/budgets/write`;
   Contributor includes it). Without the right, the apply fails.
3. Add the amount to `app_environment.monitoring` in the environment file, for example
   `"monthly_model_budget": 50`, and deploy as in [Terraform delivery](terraform-delivery.md).
4. Look for one budget to add in the job summary of the plan. If it isn't there, the setting didn't arrive.
5. A few days after the models were used, compare the budget in Azure with the cost of the account. If the budget
   stays at 0, its filter doesn't match how Azure books the models.

A plan from the last day of a month may be refused when it is applied in the next one: plan again.

**Change or switch off:** Change the amount, or take the setting out, and deploy. Without the setting, the
deployment [deletes the budget](terraform-delivery.md). Do this before you go back to a version that
doesn't know the setting.

## Metric Contract

| Signal | Meaning and actual producer |
|--------|-----------------------------|
| `caller.requests` | Completed HTTP middleware responses, with fixed route/method/status-class dimensions |
| `caller.errors` | Subset of completed HTTP responses with status 500-599, not every rejected input |
| `caller.request.duration` | HTTP middleware response time in seconds; not streamed-body completion, WebSocket duration or speech latency |
| `caller.dependency.failures` | Generic readiness failures in both services; runtime record store failures; management gateway configuration/public-tool/MCP failure or deadline category at the failed stage |
| `caller.saturation` runtime | `record_queue` is the fraction of 256 pending slots in use per replica, excluding in-flight writes |
| `caller.records` runtime | `result` is `written`, `failed`, `dropped`, `missing` or `late`; only `late` has an `origin` label |
| `caller.record.duration` runtime | Seconds by operation (`read` or `write`), including queue time for writes. Structured events use `measurement=latency_ms` and `value` in milliseconds |
| `caller.saturation` management | Latest completed capability operation's original deadline budget consumed, not CPU, request concurrency or a fleet percentile |
| `caller.admissions` | Runtime admission outcomes (admitted, duplicate, unavailable); defined but no producer is wired in the current runtime |

Runtime request routes include `health`, `readiness`, `text`, `voice`, `status`, `record_list`,
`record_detail`, `record_aggregates` and `unmatched`. HTTP middleware does not
see WebSocket traffic, so voice sessions are not counted. Admission and cleanup behavior is observed through the
`test.alert` events above and the `test.*` telemetry events instead of metrics.

Request route/method/status-class, dependency/reason, saturation resource and outcome labels
come from closed enumerations. Unknown HTTP paths collapse to `unmatched`; raw paths, query
strings, identities, session/provider/agent/revision IDs, hostnames, correlations and exception
messages never become dimensions. Resource attributes contain only fixed service/environment
identity. Durations must be finite and within 0-3600 seconds, counts are bounded, and ratios
are finite 0-1 values. Exemplars are disabled, so trace identifiers do not enter metric points.
Audio, prompts, transcripts, transferred summaries/reasons, credentials and tool data are
excluded. These restrictions bound series cardinality without recording content to diagnose it.

## Explicit SDK Delta Collection

Each service owns a `DeltaExportReader` in its existing metrics module. It wraps the maintained
OpenTelemetry `PeriodicExportingMetricReader` with periodic collection disabled, accepting one
explicitly supplied, trusted `MetricExporter`. Pass the reader through the existing meter's
`reader` argument. No application setting constructs an exporter, selects a URL, discovers a
credential, or starts a collection worker. The default meter remains in-memory only, and there
is no public metrics endpoint or cloud activation through this interface.

Counters and histograms use SDK delta aggregation; scalar gauges retain latest-value semantics.
Tests inspect actual batches from successive collections and an idle collection, proving that
previous request counts and histogram observations are not added again. This proves local OTel
temporality, not how an Azure exporter maps points into AppMetrics. A new process starts new
SDK aggregation state; fleet/reset and source-attribution behavior still require qualification.

The trusted caller invokes `reader.force_flush()` outside realtime execution. True requires a
batch successfully accepted by the injected exporter, a successful exporter flush and no prior
failed export/flush. An empty initial collection returns false without marking data loss. The
installed SDK's periodic reader always returns true from its own flush method, so this wrapper
explicitly checks exporter state rather than mistaking that return value for delivery evidence.

Export exceptions, unsuccessful results and flush exceptions/failures set a sticky `reader.failed`
flag. Later successes do not erase the loss. The wrapper does not log exception text, queue,
persist, retry or replay failed deltas. A trusted caller must surface a fixed failure category
and preserve the incident; do not clear evidence by silently replacing the reader. Closing the
owning meter collects the final interval and disposes the exporter once. Shutdown exceptions
are contained but retain the same failure flag, which remains inspectable after closure.

Each delegated operation receives a finite positive timeout capped at 1000 ms. Exporters must
cooperatively honor it; this is not a hard thread-kill guarantee or one shared end-to-end budget.
Synchronous flush/shutdown must not run on the request or audio path. The reader creates no worker,
but a future cloud exporter could create its own threads, enrichment, logs, retries or disk
storage. Its actual identity, destination, privacy, timeout and cleanup behavior must be reviewed
and tested separately. Local synthetic exporter acceptance is not authenticated ingestion,
durable receipt, an action-group acknowledgment or a live monitoring acceptance result.

## Operating the alerts

1. Keep the owner and runbook link of every alert current in the environment file. The action group's receivers
   are the only notification path; an unmonitored mailbox defeats every alert.
2. Raise a threshold only with a recorded reason and a review of the plan. Never disable an alert to silence it
   without an incident record and replacement monitoring.
3. After a deployment, run the environment check with `--test-alert` and record the receipt.
4. Application-level events (`cleanup_uncertain`, `dependency_failures`, `latency_high`, `model_broken`,
   `service_unavailable`) are classified inside the services as described at the top of this guide and reach the
   workspace through the console logs. `cleanup_uncertain` and `latency_high` raise no environment alert; look them
   up in the logs. Latency has no alert,
   because no target is agreed for it. The first plan for `int` with this change (#618) contains one alarm changed
   (`dependency-failures`), one alarm deleted (`latency`) and nothing else from it.
5. Expect up to three e-mails for one failure: the log-query alerts look at the last 15 minutes every 5 minutes.
   More of them mean that the failure goes on.

## Local Verification

```powershell
uv run --directory code/backend --locked --no-sync pytest tests/unit/test_metrics.py tests/contract/test_health.py -q
uv run --directory code/management --locked --no-sync pytest tests/unit/test_metrics.py tests/contract/test_health.py tests/contract/test_capability_gateway.py -q
uv run --project code/tools --locked --no-sync python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked --no-sync python code/tools/scripts/verify_docs.py
```

The metric and reader tests inspect recorded points, label rejection, finite values, delta intervals, exporter
errors, sticky loss and final cleanup. The module's native Terraform tests mock the provider and assert the
workspace, the action group, the alert set, the owner and runbook requirement and the rejection of incomplete
input. They do not connect to Azure or show that a notification is delivered.
