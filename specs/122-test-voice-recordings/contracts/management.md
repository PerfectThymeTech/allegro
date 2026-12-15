# Test recording management API v1

Management serves HTTPS under `/v1/recordings` in the current environment.
All requests, including seeks, revalidate the signed-in principal, same-site
policy, expiry and [object scope](../data-model.md). Mutations require exact
origin and CSRF for browser sessions. Never take roles or user IDs from query,
path or body. No anonymous links, storage redirects, SAS, keys or downloads.

| Action | Test page | Simulated caller / quality run |
| --- | --- | --- |
| Audio or peaks | Tester who owns this recording | Environment tester **or** editor |
| Delete recording | Owning tester | Run owner only |
| Delete by run | Never | Run owner only |

Use `IdentityService` browser sessions and configured roles; for an authorized
tester application use the verified application identity, not a user supplied
on its behalf. Reject mixed credentials. Don't reuse a dual-role start check
for read access. Missing, malformed or foreign ID, wrong role/owner, expired,
deleted, still-open and unknown objects all return the same `404` response
(`{"code":"not_found"}`), including headers. Authorize **before** returning
length, validation errors, range or state. Invalid raw values never reach logs.

## Audio and peaks

- `GET /v1/recordings/{id}/audio?track=both&startMs=0`. Track is `caller`,
  `assistant` or `both` (default); `startMs` is a nonnegative integer on the
  session clock. Return `200 audio/wav`, inline, `Accept-Ranges: bytes`,
  `Content-Length`, `X-Recording-State` and `X-Recording-Incomplete` (true
  unless complete). A playable prefix of a failed or incomplete recording
  uses the same contract. No playable samples: `204` with incomplete flag.
  A syntactically valid start at or past a nonempty end is unsatisfiable.
- The selected representation is a 44-byte canonical RIFF/WAVE PCM header
  followed by mono signed 16-bit little-endian samples at 24 kHz. With
  `N` stored samples, `S = startMs × 24`, length `L = 44 + 2(N − S)`.
  Mix corresponding samples by saturating their sum to signed 16-bit limits.
  Apply a single HTTP `Range: bytes=` **after** selecting that suffix.
  Closed, open-ended and suffix ranges return `206`, exact `Content-Range:
  bytes a-b/L` and `b-a+1` bytes, including header-only and odd boundaries.
  For example `N=48000, startMs=1000, bytes=44-45` returns sample 24000
  and `bytes 44-45/48044`. Reject multiple, malformed or unsatisfiable ranges
  with `416` and `Content-Range: bytes */L` (zero for an empty suffix).
  Do not gzip or buffer the whole response. Cancel reads on disconnect.
- `GET /v1/recordings/{id}/peaks?track=caller&fromMs=0&toMs=1000` requires one
  track and a half-open integer interval. Require `0 ≤ fromMs < toMs` and
  span ≤600,000 ms. Clip at the stored end. Return `200 application/json`
  with `track`, `durationMs` (round up), `state`, `stepMs:20`, `firstBin`
  (zero-based floor of `fromMs/20`) and `peaks` for intersecting bins only,
  empty beyond the end. Read stored peaks, not reconstructed audio.
- Unknown or repeated parameters, invalid track, negative or noninteger times
  and invalid peak spans return `400` with fixed `invalid_request`. All replies
  are private, `no-store`, same-origin, `nosniff`, without internal headers
  or storage errors. Inline streaming is not copy protection.

## Deletion and audit

- `DELETE /v1/recordings/{id}` conditionally deletes the object; `204` only
  after confirmed erasure. Later reads, ranges or deletes return `404`.
- `DELETE /v1/recordings/runs/{runId}` has no body. #156/#167 must stop new
  starts, expire outstanding permits and drain writers before calling during
  run deletion. Never reuse the run ID. Page the exact prefix, verify **all**
  members' run and owner before deleting any, then re-page and conditionally
  delete, checking each member again. No matching recordings or wrong owner:
  identical `404`, no deletes. Still active: `409` to owner, retry after drain.
  Verify prefix empty before `204`. On a partial failure return `503`, not
  success; retry removes remaining members without recreating any. No list,
  transcript, conversation delete or per-member response.
- Reserve a single management audit item per request before streaming or
  mutating. Complete it by conditional update with action (`play`, `peaks`,
  `delete`, `delete_run`), user, time, target, outcome and run deletion count
  including partial results. Record refusals and validation failures too.
  Count each range as playback; one run request is **one** audit, not one
  per object. On audit outage fail closed before effects, emit a content-free
  error and alert. Keep ambiguous commits pending for reconciliation; never
  automatically replay a mutation to repair audit. Terminate rather than
  substitute content after headers. Record stream interruption separately.
- Storage or audit unavailability: fixed `503` without provider detail.
  Automatic cleanup uses the system actor and recording ID; retain Azure
  StorageDelete evidence for lifecycle actions, distinguished from user audit.
  See [operations and limits](../plan.md).
