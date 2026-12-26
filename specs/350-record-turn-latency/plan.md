# Implementation Plan: Conversation records · Latency of turns

**Branch**: `copilot/feature-conversation-records-latency` | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md)

**Input**: Issue #350, clarify round 1 (P350-C1) and the [plan guidance](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543) posted with the answers.

## Scope evidence

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, privacy, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: each record gets one small histogram for each kind of turn, filled from the turn timing of #125 and returned only to clients that ask; storing single turns, averaging percentiles and sending the values unasked were rejected (R1, R5 in research.md).

Checks: `ci.py check` and `ci.py test` pass, with new tests for percentiles against exact values, an empty kind of turn, old records, the largest record, many conversations and both release orders; `verify_docs.py` passes for the documents.

Impact: records hold up to 1 KiB more metadata, and very long records lose up to 1 KiB of single events earlier. The published contract goes from 1.0.0 to 1.1.0. Recording is off in every environment, so nothing is stored or returned yet. No new endpoint, index, setting, dependency, permission or infrastructure.

Rollout: runtime and console work in either order; the documents recommend the console first. Nothing is deployed or switched on by this pull request.

Success and failure checks: percentiles are at most 10 percent off, records without timing give empty values, and today's console gets today's answers; a stored value that breaks a rule makes the read fail with `503` instead of showing a wrong number.

Recovery: an older console needs nothing. An older runtime answers `503` for the detail and list of records with timing until they expire or the newer runtime is back, so go forward again. No such records exist while recording is off.

## Summary

A new runtime module, `domain/latency.py`, holds the fixed steps, adds up counts
and computes percentiles. The record gets one optional field. `TurnTiming`
already measures every turn; it now also hands the total of a completed turn to
the record's observer. The values travel with the writes that happen anyway.
The read API returns them when the request has `Prefer: turn-latency`, which the
console's record client always sends. See [decisions](research.md),
[data model](data-model.md), [contract](contracts/turn-latency.md) and
[validation](quickstart.md).

## Technical Context

**Language/Version**: Python 3.15 in both applications.

**Primary Dependencies**: FastAPI, Pydantic and httpx, all in use. No new dependency.

**Storage**: the existing Cosmos DB container for records. No new index or write.

**Testing**: pytest with the existing simulated store, voice service and agents.

**Target Platform**: Azure Container Apps on Linux; development on Windows and Linux.

**Project Type**: two web applications (`code/backend`, `code/management`).

**Performance Goals**: the existing limits of #118 for 7 days of records (list under 1 s, totals under 2 s at p95) still hold with timing in every record (SC-005).

**Constraints**: 32 KiB for each record, no I/O on the audio or streaming path, durations and counts only.

**Scale/Scope**: one new runtime module, small edits in existing files, one contract, two documents.

## Constitution Check

Checked before research and again after the design. No violations.

| Principle | Result |
| --- | --- |
| II Security | Pass. Same endpoints, identity and role. The header is compared with one fixed word and never logged. |
| III Documentation | Pass. Contract, contract list and endpoint document change in the same pull request. |
| IV, V Services and stack | Pass. Existing applications, store and libraries only. |
| VI Real-time | Pass. One addition in memory for each turn, after the turn is measured. |
| VII Logging | Pass. No new log entry or log field. |
| IX Test first | Pass. Every code task starts with tests that fail without the change. |
| X Enhanced design | A person must decide. See [Review deferral](#review-deferral). |
| XIII One pull request | Pass. No shared harness file and no other feature's directory changes. |
| XVI Simplicity | Pass. One module, one record field, one request header. |

### Review deferral

Records will keep how long callers waited, so privacy is affected. This plan
proposes to defer the independent **privacy** design review to
[#287](https://github.com/PerfectThymeTech/allegro/issues/287). It must be done
before recording is first switched on. The deferral takes effect only with the
approval.

- **Why it can wait:** recording is off in every environment. While it is off,
  there is no observer, so no value is collected, stored or returned.
- **Proof before merge:** tests show that a runtime with recording absent, off
  or misconfigured writes nothing and answers reads with `503` as today. This
  includes an upgrade and a rollback. The only checked-in environment, `int`,
  has `records_enabled: false`.
- **Undo:** revert this pull request. While recording is off, there is no data to
  clean up.
- **Owners:** the independent privacy owner reviews. The owner of the activation
  decision in #287 tracks the review there.
- **Not covered:** the reviews of this pull request.

If recording is already on somewhere when this is released, the review must be
finished first. #287 doesn't mention this review yet; the approver decides
whether it is the right place.

### Threats, failures and cost

| Topic | Assessment |
| --- | --- |
| Threat: waiting times reveal something about a caller | Only counts for each step are kept, without content or the time of a turn. The same workload identity reads them, and they expire with the record. |
| Threat: a harmful header | It is only compared with one fixed word. Everything else is ignored and never stored or logged. |
| Failure: a stored value is invalid | The read answers `503`, as for any other invalid record. |
| Failure: counting fails | The observer catches its own errors as today. The conversation goes on. |
| Cost | At most 949 bytes for each record and no extra request. Nothing while recording is off. |

## Design

### Runtime

1. **Histogram.** `domain/latency.py` has one table of 37 limits as literal
   numbers, version 1, and a small strict model: counts for each step and the
   number of estimated turns. It can add a turn, add two histograms, subtract an
   earlier state and report percentiles.
2. **Record.** `RecordSummary` in `domain/records.py` gets an optional `latency`.
   It is left out when empty, so older records keep their exact form. Totals read
   it with the summary columns, which are derived from this model.
   `adapters/record_repository.py` converts the stored lists as it does for
   `channels`.
3. **Size.** New event rows stop 1 KiB earlier than today. The check for stored
   records keeps today's limit, so full older records stay readable.
4. **Collecting.** `TurnTiming` calls one optional function with the total and
   the estimated mark of each `completed` turn, whether or not the client asked
   for timing. `services/conversation.py` connects it to the observer, which adds
   the turn in memory. `services/record_writer.py` adds the difference with the
   next write.
5. **Last voice turn.** When a client is lost or the call fails, `api/voice.py`
   ends the record before the timing. It now finishes the timing first, so that
   the last answered turn isn't lost.
6. **Reading.** `api/records.py` looks for `turn-latency` in `Prefer`.
   `services/record_queries.py` then adds `latency` to details and the list.
   `services/record_aggregates.py` adds up the histograms for each bucket, and
   the buckets for the whole period. `live` doesn't change.

### Console

`adapters/record_client.py` sends `Prefer: turn-latency` with every request and
reads the optional `latency` with strict models. A missing `latency` means that
the runtime can't report it. No screen uses the values yet.

### Contract

The full contract 1.1.0 is in
[`contracts/conversation-records.openapi.json`](contracts/conversation-records.openapi.json).
`code/contracts/conversation-records.openapi.json` becomes an exact copy. The
backend test that compares the two uses this directory instead of
`specs/118-conversation-records`, which stays unchanged.

## Project Structure

```text
specs/350-record-turn-latency/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md
├── contracts/turn-latency.md
├── contracts/conversation-records.openapi.json
└── tasks.md, questions.md, gates.md, checklists/requirements.md

code/backend/src/caller_runtime/
├── domain/latency.py                # new: steps, adding up, percentiles
├── domain/records.py                # optional field, room for it
├── adapters/record_repository.py
├── services/                        # turn_timing, conversation, record_writer,
│                                    # record_queries, record_aggregates
└── api/                             # records, voice

code/management/management_app/adapters/record_client.py
code/contracts/                      # conversation-records.openapi.json, README.md
docs/conversation-endpoints.md
```

**Structure Decision**: both applications stay as they are. Only the histogram is
a new source file, because the issue asks for its own module.

## Complexity Tracking

No constitution violations to justify.
