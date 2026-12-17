# Test recording admission v1

Add an optional extension to the existing [connection contract](../../../docs/conversation-endpoints.md).
Neither the voice subprotocol `caller.voice.v1` nor the PCM framing changes.

## Availability and consent

The disabled increment supplies neither a binding nor an enablement setting.
Exercise enabled cases only with synthetic fixtures. Future activation in
[#267](https://github.com/PerfectThymeTech/allegro/issues/267) never replaces
per-session consent.

`CALLER_TEST_RECORDING_ENABLED` is a backend-only boolean, absent = false.
Require an explicit deployment environment `int` as well as the flag and
valid store binding. No enablement from `CALLER_MODE`, origin headers, model
output or client settings. Tests inject the policy; local startup needs no
credentials. Missing optional configuration leaves existing calls unrecorded.
Do not accept truthy strings other than the configured boolean representation.

Workload-only `GET /v1/status` supports `voice.testRecordingAvailable` (boolean).
Management's status client accepts absence as false. In an unbound upgrade or
rollback, preserve the legacy status shape for strict readers and answer
unavailable locally without new remote probes. Expose just
`{"available":true}` or `{"available":false}` to authenticated testers through
`GET /v1/console/recording-availability` (same-origin, no-store). No storage
addresses. Recheck on entering Speech and after a session. On timeout, stale
response or error default to unavailable; never delay admission for a probe.

When available show the exact US1 disclosure, icon and labeled switch above
Start and mute. Freeze the unchecked-by-default choice **before** asking for
microphone access, not when the ticket returns. Disable through startup and
call. The line reports the backend's start decision, not success of the final
upload. Clear even on rejected permission, cancellation, mode switch, stop,
disconnect, reload or teardown. No cross-tab or persisted choice.

## Ticket and permit

- `POST /v1/console/tickets` accepts optional strict boolean `record` only
  for `mode: "speech"`; omission is false. Keep existing session, role,
  origin/CSRF or authorized tester workload checks. The public ticket path
  can request only `test_lab`; reject injected owner, source or run fields.
  Reusing a request ID with a different choice is a conflict, never return
  the earlier permit. Keep the original deadline and replay controls.
- Only explicit true adds the signed claim `recording` to the RS256 start
  permit. Shape: `{"v":1,"requested":true,"source":"test_lab"}`. A trusted
  run issuer substitutes `simulated_caller` or `quality_run` and adds `runId`
  (32 lower-case hex digits) bound to the starter. No run issuance endpoint
  here; test with synthesized signed permits. Owner derives from signed
  tenant and actor, never a browser field. Omit the entire claim for other
  requests, including all text permits. Preserve 6,144-byte permit, 8 KiB
  control, 30 s validity and 10 s startup limits.
- Admission still requires authenticated workload, signature, issuer,
  audience, lifetime, request and mode binding, single use, valid slot and
  published snapshot. Invalid base permits remain admission failures.
  A recording extension can never turn an invalid call into a valid one.

## Decision at the voice backend

| Admitted speech session | Capture | `ready` extension |
| --- | --- | --- |
| No claim (legacy or opt-out) | None | Omitted |
| Request, but flag off, non-test environment/path, unsupported origin, version or source, missing/invalid run binding, or no recorder capacity | None; `recording.refused` with bounded reason | `{"recording":{"active":false}}` |
| Valid v1 request, trusted test path, eligible source, enabled and recorder reserved | Both tracks | `{"recording":{"active":true,"id":"<recordingId>"}}` |

Parse the optional claim separately after base verification; never coerce a
string to true. Reject malformed protocol messages as before. Production,
customer and telephony ingress cannot opt into the test path. The recording
port receives a validated decision, not a caller-defined policy. No request
means no recorder, buffers or Blob operations. An accepted recording may fail
later without changing the call or issuing a second `ready`.

The relay and browser validate the extension only on the opted-in speech
path. Keep strict keys for legacy and text, including omission of nullable
defaults during signing. The ID lets authorized consumers correlate this
leg with [management playback](management.md); possession gives no access.
Roll out tolerant status readers before advertising availability and both
permit readers before issuing extensions. Never retry a rejected start with
the same permit. On rollback stop issuing extensions, drain and retain readers.
