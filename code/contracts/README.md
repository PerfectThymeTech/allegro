# Foundation Contracts

Current maintained guidance is the root [configuration guide](../../docs/configuration-guide.md),
[architecture](../../docs/architecture.md) and [setup](../../docs/development-setup.md). Feature contracts
remain under `specs/`; historical results retain their original scope and qualification gaps.

`foundation.openapi.json` is the implementation-owned copy of the accepted health interface
under `specs/001-call-center-agents/contracts/`. Its initial contract version is 1.0.0.

Both applications must satisfy its liveness/readiness schemas. A local ready response does
not certify live call handling or management configuration capability. Neither application
may expose credentials, external endpoint details, or raw dependency errors through probes.

Contract changes require review of the design source, both application consumers, contract
tests and documentation in the same change. Breaking changes require an explicit version
and compatibility decision; do not silently diverge the implementation-owned copy.

## Configuration V2

Feature-002 application alert events use fixed `test.alert` reasons `cleanup_uncertain`,
`dependency_failures` and `latency_high`, with bounded service-owned windows and no content.
They are not production telephone-call counters or proof of approved sink delivery. See
[monitoring and evidence-only recovery](../../docs/runbooks/monitoring.md#feature-002-application-alerts).

[configuration.schema.json](configuration.schema.json) is generated from the management-owned
[revision model](../management/management_app/models/configuration.py). It describes complete
schema `2.0.0` publications: global protected roles, ordinary community membership, directed
ordinary-agent and community connections, reviewed capabilities and presentation-only layout.
Schema `2.1.0` adds `routable` and `conversationSettings`. Schema `2.2.0` adds the optional
modality texts in `conversationSettings` (`voiceInstructions`, `voicePlatformRules`,
`voiceGlobalPrompt`, `textPlatformRules`, `textGlobalPrompt`), the optional `quietHandover`
flag and the optional per-agent `voiceAddition` and `textAddition`. An absent field means the
shipped default: management never writes a default into a stored revision, and it writes
`2.2.0` only when a revision carries at least one of these fields. The runtime projection always
carries all six settings and both additions, resolved before `policyHash` is computed. Schema
`2.3.0` (feature 007) adds the optional agent `description` (at most 1 KiB of UTF-8, refused with
`configuration_text_too_large` at `agents[N].description`) and the optional
`conversationSettings.announceAgentChanges` flag; management writes `2.3.0` only when one of them
is present, and tester projections carry neither. Schema `2.4.0` (feature 604) adds the optional
`conversationSettings.aiIntroduction`, an editor's own words for saying that Allegro is an AI: one
line of 1 to 120 characters without `⟦` or `⟧`. Management writes `2.4.0` only when it is present,
refuses words that don't say it with `introduction_unclear`, and leaves the field out of tester
projections. Schema `2.5.0` (feature 605) adds the optional
agent field `model` with the only value `fast`: the agent uses the fast text model of the
environment, if there is one. Every other value is refused, also `null`; management writes `2.5.0`
only when an agent has the field, and tester projections don't carry it. Schema `2.6.0`
(feature 606) adds two optional fields of `conversationSettings`:
`expectedLanguage`, the English name of the language that calls start in, and `languageVoices`,
1 to 20 voices by language, such as `{"German": "nuri"}`. Management writes `2.6.0` only when one
of them is present, and tester projections carry neither. A new choice, also of the general
`voice`, must be in the voice catalog; the runtime checks only the form and falls back when a voice
is gone. Schema `2.7.0` (feature 723) adds MCP servers that an editor added in the console. Such a
connection has an `address` instead of `credentialRef`, never both and never neither, and its
`connectionId` and `approvedEndpointRef` are calculated from the address. Each of its actions has
`allowed` with the `description` that the editor saw, `readOnly` if the server said so, `allowedBy`
and `allowedAt`. Management writes `2.7.0` only when a connection has an address. The runtime gets
the `description` of each action, but neither the address nor the person. Schema `2.8.0` (feature 733) adds two optional fields of
`conversationSettings`: `pronunciations`, 1 to 50 names with how they are said, such as
`{"word": "Nuvia", "sayAs": "NOO-fia", "language": "German"}`, and `speakingStyle`, one line of 1 to
300 characters. `word` has 1 to 40 characters and `sayAs` 1 to 60, each on one line; without
`language` the entry counts for every call. Management writes `2.8.0` only when one of them is
present, and tester projections carry neither.
`allowedContextFields` stays in relationships
and community connections as stored but filters nothing. Both services accept `2.0.0`, `2.1.0`,
`2.2.0`, `2.3.0`, `2.4.0`, `2.5.0`, `2.6.0`, `2.7.0` and `2.8.0`; unknown fields are refused. The optional `publication.releaseNote` (1 to
1,000 characters) says why a revision was published. It is written only when there is a note,
doesn't change `schemaVersion` or either hash, and never reaches the runtime or testers. An
earlier console refuses a revision that has it: see
[going back](../../docs/runbooks/configuration-updates.md#going-back-to-a-console-without-release-notes).
The optional `publication.origin` names the environment and number of the exported version that
a revision came from and whether its content differs (`changed`). The same rules apply to it: see
[going back](../../docs/runbooks/configuration-updates.md#going-back-to-a-console-without-origins).
Changing platform
rules or voice instructions needs the `X-Caller-Confirm-Platform-Rules: confirmed` header
(`platform_rules_unconfirmed` otherwise), and a text over its limit is refused with
`configuration_text_too_large` and the field's `path`.
The fresh-start contract rejects schema 1; there is no compatibility translation or reset.
The independent health contract above stays at its existing version.

Authenticated managers use `GET/PUT /v2/configuration`. Workloads use the separate bearer-only
`GET /v2/runtime/configuration`; manager cookies do not grant runtime access. The runtime also
reads the content that a signed test permit names, from `GET /v2/runtime/test-revisions/{id}`
(only with Console v2), with the same identity and the same document shape. Removed v1
configuration paths are not aliases. Existing capability/revocation APIs remain v1. A bootstrap
contains protected roles only, not a fabricated business community or permission to converse.

Manager responses preserve the complete publication and its strong active-pointer ETag.
Mutation requires one exact `If-Match`: missing is 428, malformed/wildcard/weak is 422, stale is
409. A failed write retains the earlier publication; audit pending acknowledges a committed
write and requires reconciliation, not mutation replay. Authentication, validation, publication
and bounded audit/denial work share the original ten-second request deadline.

Management verifies the full canonical `graphHash` before either serialization. Runtime
receives provenance and that verified hash, but no layout or MCP `credentialRef`. Its separate
`policyHash` covers the canonical projected policy only. The runtime verifies `policyHash`;
it cannot reconstruct the full hash from missing fields. Matching authenticated ETag reads
return bodyless 304. New runtime admission requires a validated publication younger than
30 seconds and an enabled eligible business community. A 304 revalidates only the exact current
snapshot from request acceptance time; retained stale snapshots never grant new admission.

Problems use `application/problem+json`, a sanitized bounded correlation ID and fixed codes:
`authentication_required`, `permission_denied`, `configuration_conflict`,
`configuration_too_large`, `invalid_configuration`, `invalid_snapshot_request`,
`precondition_required`, `configuration_unavailable` and `configuration_deadline_exceeded`.
Validation issues may additionally use existing fixed credential/reference/publication codes;
their field paths contain no rejected values. Dependency bodies, endpoints and secrets never
become diagnostics. Source-specific codes remain owned by the two configuration API modules.

## Metadata-Only Activity

Both independently packaged [runtime](../backend/src/caller_runtime/observability.py) and
[management](../management/management_app/observability.py) telemetry retain UTC timestamp,
severity, service/environment, fixed event/outcome, bounded correlation ID and trace/span IDs.
Trace propagation forwards `traceparent` only, not baggage or exception content. Existing
bounded buffers and no-default-network-export behavior remain unchanged.

Configuration activity supports `configuration.refresh`, `configuration.publish` and the
`configuration` event. Shared test spans/events support `test.admission`, `test.session`,
`test.work`, `test.cleanup` and `test.relay`. Test events require `mode` (`text` or `speech`)
and a fixed `reason_code`. Allowed reasons are `ready`, `stopped`, `denied`, `unavailable`,
`deadline`, `idle_expired`, `lifetime_expired`, `auth_expired`, `cleanup_pending`,
`protocol_error`, `revoked`, `stale_owner`, `stale_generation`, `invalid_input` and `quota`.
Span tags use the same closed mode/reason vocabulary and phases `starting`, `ready`, `active`,
`ending`, `terminal` or `cleanup_pending`. Outcomes remain `success` or `failure`.

Runtime also supports fixed `test.delegation`, `test.denial`, `test.usage` and `test.latency`
events. Numeric event fields are optional `measurement` and string-encoded finite `value`,
never labels supplied by models/providers/users. Usage measurements are `input_tokens`,
`output_tokens`, `voice_seconds_snapshot` and `voice_seconds_final`, bounded to nonnegative
values at most 2^31; token counts are integers. Latency measurements are
`backend_first_text_seconds`, `work_seconds`, `cleanup_seconds` and `admission_seconds`,
bounded to 600 seconds. Missing usage remains an unavailable event without a numeric value,
not zero. Voice snapshots retain the cumulative maximum rather than being summed; final usage
requires an authenticated close event. Backend text timing is not audible-latency evidence.
Browser tests do not update production call/admission/handover accounting.

Only fixed route strings are accepted; metrics collapse unknown paths to `unmatched` rather
than recording identifiers. Prompts, audio, transcripts, permits, provider bodies, tool payloads
and actor/session IDs are not accepted trace fields or metric labels. These vocabulary/privacy
contracts prepare later test-session emitters; they do not prove a running conversation,
real provider/device behavior, alert delivery or live acceptance.

## Conversation Capability Attempts

Conversation work uses the authenticated `POST /v1/runtime/capabilities/execute` gateway with
`singleAttempt: true`. This optional strict boolean defaults to the existing bounded behavior
for earlier callers; it is transient request control, not durable admission content. A single
attempt retains the original work `deadlineAt` through current/reviewed/pinned grant checks
and the ordered revocation admission. Retryable dependency errors do not replay conversation
work. The runtime confirms its own owner/generation-bound intent before dispatch and does not
release uncertain capacity after cancellation, transport failure or ambiguous 5xx outcomes.

## Conversation records

[conversation-records.openapi.json](conversation-records.openapi.json) is the runtime-owned
copy of the [approved 1.3.0 contract](../../specs/606-voice-per-language/contracts/conversation-records.openapi.json).
It defines four HTTPS reads under `GET /v1/conversation-records`: the collection,
`/{id}`, `/aggregates` and `/live`. Publishing the contract does not enable the routes.
Management's server uses the same workload identity as `GET /v1/status`, never a
browser session, conversation permit or direct store access. Validate responses against
the closed schemas, reject redirects and unexpected fields, and do not cache responses.
Treat `400` as invalid input, `401`/`403` as access failures, `404` as unknown or expired
and `503` as unavailable, not an empty result. Its code `records_off` (since 1.2.0) means
that the runtime has no record store, so reading again doesn't help.

Send `Prefer: turn-latency` to get the latency of turns in a record, the list and the
totals (since 1.1.0). Without it, responses have the fields of 1.0.0. A runtime before 1.1.0
ignores the preference, so a missing `latency` means that it can't report the values.
Send `Prefer: call-voice` to get `voice`, the catalog id of the voice that answered, in a record
and in the list (since 1.3.0); `turn-latency, call-voice` gets both. Text conversations and
older records have no `voice`.

Ranges use UTC start times in `[from, to)`. All origins are included by default; consumers
choose and display their own filters. Repeat the same query with the returned continuation
token until it is null. Use server aggregates for totals, not page sizes. Active records
count toward totals but not outcomes. `potentiallyIncomplete` warns that truncation may
hide matches for agent, community, revision or tool filters. Unfiltered totals remain exact
for retained records. `resolved` describes a community answer, not proof of caller success.

Admission fixes the origin for the lifetime of the record, including reopened text conversations.
Both Test Lab channels use `console_test`; callers cannot set the origin or supply linkage.
A signed start permit sets the origin of evaluation conversations: `quality_run` for text only,
`simulated_caller` for text and speech. The caller's side of a spoken call has `callerSha256` in its
permit and gets no record.
Only trusted `simulated_caller` and `quality_run` admissions may attach opaque `runId` and
`itemId` values. These and console tests use test retention; `production` uses production
retention. An `origin` filter selects records without changing their classification.

Records contain operational metadata only. Tool calls carry the tool id, action name,
offset, duration and outcome, never arguments or results. Records can be dropped, truncated
or expired and are **not an audit trail**. Write-capable tools require separate audit evidence.
Version 1.0.0 has one channel, no switches and no turn timings. Coordinate additive minor
versions for switching and timing with both services and their contract tests before use;
do not relax validation or change the existing status schema.

## Permit vector

[permit_vector.py](permit_vector.py) is a throwaway test vector for the start permit (feature 004, FR-051):
two public keys and two signed tokens, with the private keys discarded. The management signer's contract
test checks that a fresh signature has the same header and claims, and the runtime's contract test checks that
its verifier accepts both tokens with one to four keys, which proves the overlap during a key rotation.

## Judge and caller permit vectors

[judge_vector.py](judge_vector.py) has two throwaway permits, one for a request to the runtime's
[judge endpoint](../../docs/conversation-endpoints.md) and one for the next message of a simulated caller,
each with the exact body it was signed for. The private keys were discarded. Management's contract test
signs the same claims, and the runtime's contract test accepts each permit once and refuses every other use.

## Listening sounds

[listening_vectors.py](listening_vectors.py) lists the sounds of a caller who only listens, such as "okay",
with the largest number of words and the longest time, and examples of both kinds. The runtime doesn't drop
the rest of an answer because of one, and the console's turn-taking check doesn't count it as an
interruption. A contract test in each application compares its own list and limits with these.

## Test recording vectors

Load [recording_vectors.py](recording_vectors.py) with `runpy.run_path` in tests only.
Merge a `PERMITS` fragment into fresh synthetic claims **before** test signing.
Legacy speech and text omit `recording`; the three requested sources follow
[admission v1](../../specs/122-test-voice-recordings/contracts/admission.md).

Feed `FRAMES` as `(sample offset from ready, PCM16LE bytes)` at 24 kHz. Compare
decoded tracks to `PCM`, not compressed byte identity. `OPEN_PREFIX` models an
interrupted write before the final index; `COMPLETE` adds that index. Reject
each `CORRUPT` object under [media v1](../../specs/122-test-voice-recordings/contracts/media.md).
`SLICES` gives `(track, startMs, first, last, expected bytes)` for inclusive
[WAV ranges](../../specs/122-test-voice-recordings/contracts/management.md#audio-and-peaks)
after seeking. All samples are synthetic; neither app ships these fixtures.

## Handover vectors

Load [handover_vectors.py](handover_vectors.py) with `runpy.run_path` in tests only.
`EXAMPLES` gives, per name, a graph, the selected agent and the handovers callers are
offered as `(path, target agent, community, communities Routing reaches)`. The runtime's
test compares `destinations` with them, and the management app's test compares the rows
of the Handovers tab, so that both keep giving the same answer. Add an example here when
the rules for handovers change.

## Alarm query

Load [alert_query.py](alert_query.py) with `runpy.run_path` in tests only.
`alert_query(name)` reads the query of a log alarm from the
[monitoring module](../infra/terraform/modules/monitoring/main.tf), and `count(query, lines)`
applies it to log lines. The tests of both applications use it with lines they really logged,
so that an alarm can't search for text that neither writes. It knows only the steps of the
`dependency-failures` query and raises an error for anything else. Add a step here when that
query needs one.
