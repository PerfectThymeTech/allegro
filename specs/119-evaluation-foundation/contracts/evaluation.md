# Evaluation HTTP contract proposal · 1.0.0

Implementation target: `code/contracts/evaluation.openapi.json` (OpenAPI 3.1).
Both the FastAPI provider and management's server-side client must match the
same schemas, headers, error examples and status codes. Version the document
independently of asset versions. Additive run resources belong to #126; breaking
changes need a new major path, coexistence and a client migration before removal.

## Authority

Private HTTPS, `/v1`, JSON except binary audio. Management builds a short-lived
signed assertion from its verified human session after checking CSRF for writes.
Evaluation verifies configured signing key and algorithm, distinct evaluation
type, issuer, tenant, audience, subject, roles, expiry, unique nonce and binding
to method, target and body digest. Prevent replay across replicas. Never trust
browser roles, caller-supplied actor IDs, app-only testers or runtime permits.
No ambient cookie authentication at evaluation. Use `Cache-Control: no-store`.

| Human authority | Permitted operations |
| --- | --- |
| `Configuration.Manager` | Read ordinary assets, create, version, delete, own drafts, rate. Delete by ID without reading content. |
| Configured tester | Read ordinary assets including full instructions/rubrics, rate; no asset or draft writes. |
| `Allegro.Administrator` | Read all shared evaluation data, no inherent write or draft rights. |
| `Evaluation.PersonalData.Reader` | Read real datasets and associated ratings. No inherent writes. |
| Approver only or unrelated | None. |

Combine grants, then enforce restrictions on **every** operation. Only the
editor owner accesses a draft, even against an administrator. Real reads
(including checked fields and rating targets) require administrator or reader
and an enabled environment, even after expiry. Ratings require editor/tester
in addition. Real create, classification raise and upload require enabled
environment; no implicit content read in a write response. Disable real access
by default, not retention or deletion. Filter before paging and counting.

## Resources

`{kind}` is `callers`, `datasets` or `judges`. `{v}` is `v1`, `v2`, ….
Use the [record definitions](../data-model.md) for field constraints and
unions. Return `200` for reads, `201` and `Location` for creation, `204` for
completed deletion. Report pending cleanup as `202` until verified.

| Method and relative target | Request → result |
| --- | --- |
| `GET /{kind}` and `GET /counts` | Visible latest summaries with version, updated time and counts; counts alone for navigation. |
| `POST /{kind}` | Complete asset → ID, `v1`, ETag. Use draft publication for staged audio. |
| `GET /{kind}/{id}` | Latest surviving version and head ETag. |
| `GET /{kind}/{id}/versions` | Version summaries in descending number order, including tombstones. |
| `POST /{kind}/{id}/versions` | `If-Match` head and complete replacement or staged draft reference → next shared version, new ETag. |
| `GET /{kind}/{id}/versions/{v}` | Exact snapshot with availability or `{id,version,deletedAt,counts?}`. References to deleted assets stay resolvable. |
| `DELETE /{kind}/{id}` or `DELETE /datasets/{id}/versions/{v}` | Editor by ID; remove asset or individual dataset version. |
| `GET /datasets/{id}/versions/{v}/cases` | Page of ordered case summaries with channel, tag, duration and status. |
| `GET /datasets/{id}/versions/{v}/cases/{caseId}` | Active case including turns or transcript, per-field check outcomes and passing fields, or expired projection only. |
| `GET /datasets/{id}/versions/{v}/cases/{caseId}/audio` | Authorized, active media bytes, never a storage address. |
| `POST /drafts`, `GET /drafts` | Kind, optional asset ID/base ETag and changes → private draft with ETag; list only own drafts. |
| `GET`, `PUT`, `DELETE /drafts/{draftId}` | Read, conditionally replace draft changes, or discard. |
| `POST /drafts/{draftId}/cases` | Owner supplies `If-Match` draft ETag, `Idempotency-Key` and origin → `201 {caseId}` and updated draft `ETag` before staging audio. |
| `PUT /drafts/{draftId}/cases/{caseId}` | Stage one draft case or replacement with draft `If-Match`; return updated draft ETag. |
| `PUT`, `GET /drafts/{draftId}/cases/{caseId}/audio` | Stage validated WAV under draft `If-Match`, or read own staged PCM. |
| `POST /drafts/{draftId}/save` | Draft `If-Match` plus stored base check → created shared version; discard staging only on success. |
| `POST /ratings`, `GET /ratings`, `GET /ratings/{id}` | Judge/version, criterion, target, verdict or score, optional supersedes → immutable record; page or detail by authorized target. |

All lists use `limit` (1–100) and opaque continuation `cursor` bound to scope
and filter. Return `{items,nextCursor,total,counts}` with visible totals only.
Every real dataset version read includes `nextExpiryAt` (nullable), `expiredCases`
(bounded ID/time pairs, at most 2,000), `pinnable` and `reasonCode`. An expired
member sets `pinnable:false, reasonCode:dataset_case_expired` for #126.
No draft is addressable as a version. A trusted run-item resolver belongs to
#126: support the target shape and contract doubles now, fail closed on unresolved
references rather than trusting a client classification.

For mutations bind `Idempotency-Key` to actor, operation and request digest.
Recheck authorization on retries. Reuse the original committed result for a
matching retry, reject mismatched reuse. Successful reads and writes propagate
`X-Correlation-ID` (validated or generated); never use it as proof of identity.

## Case inputs

Case `name` and `expectedResult` have independent limits of 256 and
4,096 UTF-8 bytes respectively, in addition to 65,536 bytes for `turns`
or `transcript`. Count decoded text before normalization, not JSON escapes
or characters. Document byte limits explicitly in the schemas; `maxLength`
alone cannot enforce them. Validate supplied fields on every draft write
and revalidate at publication, including direct saves. On overflow return
`422 limit_exceeded` with the field path (e.g. `cases[2].expectedResult`)
and correlation ID only. No echo, truncation, partial write or ETag change.

New cases require exactly one `origin` variant. A fresh upload cannot carry
an internal source reference, attestation or client-set first-storage time.

| `origin.kind` | Authority for content, original time and classification |
| --- | --- |
| `fresh_upload` | Server stamps first storage of the new input, including draft content. Recorded calls require `real` for all variants, before staging. |
| `pinned_case_copy` | Resolve `{datasetId,version,caseId}` under the reader's current permissions. Copy the exact active input internally with its original time and effective classification; refuse a weaker destination. |
| `trusted_source_reference` | Require `{sourceType,sourceId,attestation}` from the source owner. Verify issuer, audience, signature and validity over the reference, content digest, original timestamp and classification; match the actual content before acceptance. |

Do not fetch arbitrary URLs or access another store. Refuse missing, mismatched
or unverifiable proof without a fresh-upload fallback. On every save, including
draft promotion to real, validate scenario codes and typed agent/community IDs
against the approved reference sets. No free labels. `nextExpiryAt` and
`expiredCases` use first storage + 89 days, not the day-90 purge deadline.

Allocation reserves an ID only within the editor's own dataset draft. After
authorization, replay the same allocation key, input and original `If-Match`
as the original ID and ETag, not another reservation. Conflicting reuse or a
new stale mutation returns `409`. Require the allocated ID and current draft
ETag to stage bytes. Enforce completeness, including the transcript, at
publication; failure leaves the private draft available for correction.

## Validation and failures

`{code,path,correlationId}` uses stable field paths such as `cases[2].transcript`
or `gateThreshold`, not submitted values, arbitrary keys or exception messages.
Use `401 authentication_required`, `403 permission_denied` or `real_data_disabled`,
`404 not_found`, `405 immutable_version` for in-place edits, `428 precondition_required`,
`409 version_conflict` for stale copies, `410 case_expired` for expired media,
`413 audio_too_large`, `429 throttled` and `503 dependency_unavailable`.
`422` includes `invalid_text`, `limit_exceeded`, `invalid_threshold`,
`invalid_rating`, `invalid_audio`, `audio_required`, `transcript_required`,
`transcript_incomplete`, `classification_downgrade`, `recorded_calls_require_real`,
`unverified_origin`, `unknown_scenario_code`, `unknown_target` and `dataset_case_expired`.
No partial commit on rejection. No fabricated JSON error after bytes have been
sent: abort a broken stream and emit a correlated failure metric.

```mermaid
sequenceDiagram
    participant M as Management
    participant E as Evaluation API
    participant B as Private Blob
    participant C as Records and audit
    M->>E: POST /drafts/{draftId}/cases with If-Match and Idempotency-Key
    E->>C: Check owner and origin, reserve ID once
    E-->>M: 201 caseId and updated draft ETag
    M->>E: PUT own draft audio with caseId and If-Match
    E->>E: Check editor, owner, setting, name, PCM and size
    E->>B: Stage under opaque ID
    E-->>M: Updated draft ETag
    M->>E: Save with complete transcript and draft ETag
    E->>B: Verify version object
    E->>C: Conditional publish and audit intents
    E-->>M: 201 version and ETag
    M->>E: GET pinned real audio
    E->>C: Resolve effective policy, membership and deadline
    alt Forbidden
        E->>C: Audit denial
        E-->>M: 403 fixed code
    else Authorized and active
        E->>B: Read exact object with managed identity
        E->>C: Audit access before disclosure
        E-->>M: 200 PCM, no storage credentials
    end
```

Accept `audio/wav` with a canonical 44-byte RIFF/WAVE header declaring signed
16-bit little-endian mono PCM at 24 kHz. Require positive even payload length
≤28,800,000 bytes, count actual bytes, reject inconsistent lengths, extra
chunks and truncated or trailing data. Derive duration from samples. Strip
the header and return `application/octet-stream` PCM with the same fixed
format. Validate before durable staging. No file paths from
clients. Audit and meter rejected requests and dependency failures without content.
