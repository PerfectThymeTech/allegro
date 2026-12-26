# Implementation Plan: Console v2 · Turn timing telemetry

**Branch**: `copilot/feature-console-v2-timing-telemetry` | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md)

**Input**: Issue #125, clarify round 1 (P125-C1), the [plan guidance](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8088887632) posted with the answers, and [Q10](spec.md#clarifications) (P125-A3).

## Scope evidence

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: one in-memory collector in the runtime sees every moment of a turn, and one optional setting per conversation asks for the result; deriving times from the log, measuring in the browser and a new endpoint were rejected (R1 to R3 in research.md).

Checks: `ci.py check` and `ci.py test` pass, with new tests for each kind of turn, the size limit, planted words, clients that don't ask and Console v2 switched off; `verify_docs.py` passes for the documents.

Impact: every turn adds one content-free log entry as soon as the runtime is deployed. The event itself stays off until Console v2 is switched on. No stored data, permission, deployment setting, infrastructure or dependency changes.

Rollout: deploy the runtime first, then the console. The event starts only with Console v2, after the independent reviews in #299. Nothing is deployed or switched on by this pull request.

Success and failure checks: phases match known delays, sums add up, no planted word leaves the runtime, and today's console sends and receives the same messages; a dropped event shows as `test.turn_timing.dropped` in the console's log.

Recovery: select the legacy console, which stops asking for new tests, or redeploy the previous console before the previous runtime. Nothing is stored, so there is nothing to migrate.

## Summary

A new runtime module, `services/turn_timing.py`, holds the moments of the
running turn and turns them into phases. The conversation service and both
endpoints only report moments to it. When a turn ends, it logs `test.turn`.
If the client asked, it also returns the content of one `turn.timing` event.
The console asks for it only in Console v2, checks the event against one
strict model, and passes it to the browser. See [decisions](research.md),
[data model](data-model.md), [contract](contracts/turn-timing.md) and
[validation](quickstart.md).

## Technical Context

**Language/Version**: Python 3.15 for both applications; a few lines of the console's existing JavaScript.

**Primary Dependencies**: FastAPI, Reflex and Pydantic, all already in use. No new dependency.

**Storage**: none. A turn's values live in memory until it ends.

**Testing**: pytest with the existing simulated voice service and test agents, and Chromium for the browser check.

**Target Platform**: Azure Container Apps on Linux; development on Windows and Linux.

**Project Type**: two web applications (`code/backend`, `code/management`).

**Performance Goals**: at most 3 ms per turn and 0.1 ms per audio frame at p95 (SC-003).

**Constraints**: event-loop clock only, no I/O on the audio or streaming path, 32 phases, 4 KiB.

**Scale/Scope**: one new runtime module, small edits in existing files, three documents.

## Constitution Check

Checked before research and again after the design. No violations. The
high-risk track fits because the change adds a new event to a public interface
and that event describes a conversation.

| Principle | Result |
| --- | --- |
| II Security | Pass. The console treats the event as untrusted: strict model, size limit, drop and log without values. |
| III Documentation | Pass. The diagrams, event tables and the outdated budget change in the same pull request. |
| IV, V Services and stack | Pass. Existing applications, libraries and connections only. |
| VI Real-time | Pass. Counters in memory. The event uses the existing outbound queue. |
| VII Logging | Pass. `test.turn` uses the existing closed list of names, words and numbers. |
| IX Test first | Pass. Every task starts with tests that fail without the change. |
| X Enhanced design | A person must decide. See [Review deferral](#review-deferral). |
| XIII One pull request | Pass. No shared harness file changes. |
| XVI Simplicity | Pass. One module, one optional field, one event, one log entry. |

### Review deferral

The spec marks security and privacy as affected, because a new event about a
conversation reaches the browser. This plan proposes to defer the independent
security and privacy design reviews of **the event** to
[#299](https://github.com/PerfectThymeTech/allegro/issues/299), before Console
v2 is switched on. The [reply to Q10](https://github.com/PerfectThymeTech/allegro/pull/364#issuecomment-8089402622)
announces this decision. It takes effect with the approval.

- **Why it can wait:** the event is off everywhere. The console asks for it
  only with `management_shell = "v2"`, which is `legacy` by default and
  allowed only in `int`.
- **Proof before merge:** tests show that the console sends no `settings`
  with the shell absent or `legacy`, for text and voice, that an invalid shell
  is refused, and that a client that doesn't ask gets the same messages as
  today. This includes an upgrade and a rollback. The checked-in environment
  files select no v2 shell.
- **Undo:** select the legacy console. Nothing needs cleaning up.
- **Owners:** the independent security and privacy owners review. The Test Lab
  page owner tracks both decisions in #299.
- **Not covered:** the `test.turn` log entry starts with the next runtime
  deployment, whether or not v2 is on. It adds only fixed words, yes/no values
  and durations to the log.

#299 also checks in `int` that delegations arrive soon after the moment they
refer to (research R5). This pull request doesn't measure real turns.

If v2 is already on in an environment when this is released, the reviews must
be finished first. Reviews of this pull request are not deferred.

## Design

### Runtime

1. **Asking.** `ConnectionSettings` in `api/connection.py` gets one optional
   field, `turnTiming`. Both endpoints already parse `settings`, but discard
   the result; they now keep it. Any other key is still refused.
2. **Collector.** `services/turn_timing.py` has one collector per conversation.
   It uses the event loop's clock. It computes phases, applies the size limit
   and calls the existing `Telemetry.event`.
3. **Work moments** in `services/conversation.py`: work accepted, agent step
   started and ended, tool call started and ended with success or failure,
   handover result, first text of the final step, answer handed over, failed.
4. **Text.** `api/text.py` passes the arrival time of the request. The event
   goes out directly before `text.completed`. `services/text_conversation.py`
   reports failures and lost clients.
5. **Voice.** `api/voice.py` reports caller words with their position, audible
   answer audio when it is received and when it is sent, delegations, and the
   end of the test. `PlaybackQueue` carries the receive time in place of its
   `loud` flag, so both times belong to the same frame.
6. **Limit.** The step limit `8` in `services/delegation.py` becomes the named
   constant `MAX_WORK_STEPS`. Its value doesn't change.

### Console

1. `compose_request` gets a `turn_timing` argument. When it is on, it sends
   `{"turnTiming": true}`. Any other setting is still refused.
2. `composition.py` passes `turn_timing=registry.v2` to `TestSessionClient`,
   which also gives it to the text relay.
3. `models/test_session.py` gets the strict `TurnTiming` model.
4. Both relays pass a valid event on. They drop an invalid one and log
   `test.turn_timing.dropped` with the mode only. If the console didn't ask,
   they treat the event as today: as an unknown message.
5. `live_audio_js.py` accepts `turn.timing` and does nothing with it until #141.

### Late caller words

The voice service reports caller words late, often after the delegation. The
collector therefore sorts them by position on the voice service's timeline,
not by arrival. It places that timeline on the runtime's clock with the
message that arrived with the least delay (research R5). [The data model](data-model.md#voice-turn) has the rules.

## Project Structure

```text
specs/125-turn-timing-telemetry/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/turn-timing.md
└── tasks.md, questions.md, gates.md, checklists/requirements.md

code/backend/src/caller_runtime/
├── services/turn_timing.py          # new: collector, phases, size limit
├── services/{conversation,text_conversation,delegation}.py
├── api/{connection,text,voice}.py
└── observability.py                 # test.turn

code/management/management_app/
├── adapters/{backend_connection,text_relay,test_session_client}.py
├── models/test_session.py           # TurnTiming
├── components/live_audio_js.py
├── composition.py
└── observability.py                 # test.turn_timing.dropped

docs/{conversation-endpoints,architecture}.md
docs/runbooks/monitoring.md
```

**Structure Decision**: The two existing applications stay as they are. Only
the collector is a new source file, because the issue asks for its own module.

## Complexity Tracking

No constitution violations to justify.
