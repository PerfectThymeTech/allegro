# Feature Specification: Console v2 · Evaluation foundation: entities, storage and API contract

**Feature Branch**: `copilot/feature-console-v2-evaluation-foundation`

**Created**: 2026-12-12

**Issue**: #119

**Status**: Draft

**Input**: User description: "Issue #119: [Feature]: Console v2 · Evaluation foundation: entities, storage and API contract"

## Context

Allegro can only be tested today by a person on the Test page (`/test`) who
talks or types against the published revision. There is nothing to store
simulated callers, datasets of test cases, judges or human ratings, and no
place to keep test audio. This feature creates the evaluation foundation of
the Console v2 Test group: the four entities with immutable versions, their
storage (records plus audio), a versioned service contract, roles, audit,
personal-data classification, retention and deletion.

It has no user interface. The screens that consume it are #130 (Datasets),
#131 (Judges) and #140 (Simulated callers). Running anything (queues,
workers, estimates, admission against the runtime) is #126, which pins the
exact versions stored here.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Versioned simulated callers (Priority: P1)

An editor saves a simulated caller: name, summary, channel plan, caller
instructions, persona, limits, success criteria and the judges that score it.
Every saved change creates a new immutable version, so past runs keep the
version they used.

**Why this priority**: Simulated callers are the first thing #140 and #126
need, and versioning is the core promise of the whole foundation.

**Independent Test**: Through the service contract alone, create a caller,
save two changes, and read back `v1`, `v2` and `v3` unchanged; the latest is
the default.

**Acceptance Scenarios**:

1. **Given** an editor, **When** they create a caller with name, summary,
   channel plan (voice, text, or voice then text), instructions of at most
   4,096 bytes, persona (language and accent, background, mood,
   interruptions), limits (minutes and turns), success criteria and scoring
   judges, **Then** it is saved as `v1` with an id and the review state
   `ready`.
2. **Given** a caller drafted from a session or recording (#160), **When** it
   is saved, **Then** its review state is `needs_review`.
3. **Given** an existing caller, **When** an editor saves a change, **Then**
   `v2` is created, `v1` stays readable and unchanged, and `v2` is the
   default for new runs.
4. **Given** caller instructions over 4,096 bytes, **When** they are saved,
   **Then** the save is refused with the field path and a fixed code, and
   the value is not echoed.
5. **Given** a request that would change an existing version in place,
   **When** it arrives, **Then** it is refused with a fixed code.
6. **Given** a save based on an outdated copy of the caller, **When** it
   arrives, **Then** it is refused as a conflict and nothing changes.

---

### User Story 2 - Datasets with cases, audio and immutable versions (Priority: P1)

An editor keeps datasets of test cases (audio or text, each with an expected
outcome) in immutable versions, so that a quality run always uses a fixed
version. Every dataset carries a personal-data classification and an intended
use.

**Why this priority**: Datasets are the input of every quality run (#126,
#169) and the main holder of potentially personal data.

**Independent Test**: Create a dataset, add text and audio cases, create a
new version, and verify the earlier version's cases and audio are unchanged
and the audio is stored only once per case, outside the case record.

**Acceptance Scenarios**:

1. **Given** an editor, **When** they create a dataset with a source
   (synthetic speech, recorded calls, simulated callers, chats, human
   ratings), a personal-data classification and an intended use (quality
   gate, exploratory, judge calibration), **Then** it is saved as `v1` with
   zero or more cases.
2. **Given** a case, **When** it is stored, **Then** it has a name, a
   scenario tag, a channel, either audio with its duration and an optional
   transcript or text turns, and an expected outcome (expected agent or
   community and an expected result statement).
3. **Given** an audio upload for a case, **When** it passes the format and
   size checks, **Then** the audio is kept under that dataset version and
   case, and the case record holds only a reference and the duration.
4. **Given** an audio upload with the wrong format, an oversized body, a
   length over 10 minutes, or a name with path tricks, **When** it arrives,
   **Then** it is refused with a fixed code and nothing is stored.
5. **Given** a change to a dataset or its cases, **When** it is saved,
   **Then** a new version is created and earlier versions keep their case
   lists and audio.

---

### User Story 3 - Versioned judges (Priority: P1)

An editor defines judges (type, scale, rubric, model, inputs, scope,
channels, gating and threshold) with versions, so that past scores keep the
version that made them.

**Why this priority**: Callers and quality runs reference judges; #131 and
#139 build on them.

**Independent Test**: Create a judge, change its rubric, and verify both
versions are readable and the threshold limits are enforced.

**Acceptance Scenarios**:

1. **Given** an editor, **When** they create a judge with type (LLM judge,
   code check, audio check, audio judge, human rating), scale (pass or fail,
   or 1 to 5), rubric, pinned judge model (LLM types only), inputs read
   (transcript, trace, case), scope (datasets and callers), channels, gating
   flag, gate threshold and the "unsure verdicts go to people" flag, **Then**
   it is saved with a version.
2. **Given** a gate threshold outside 80 to 100 %, **When** it is saved,
   **Then** it is refused with the field path and a fixed code, and the
   value is not echoed.
3. **Given** a rubric change, **When** it is saved, **Then** a new version is
   created and earlier versions are unchanged.

---

### User Story 4 - Human ratings (Priority: P2)

A reviewer stores a human rating of a conversation for a judge criterion, so
that judges can later be calibrated against people (#157).

**Why this priority**: Calibration comes later; only the storage is needed
now.

**Independent Test**: Save a rating against a dataset case and read it back
with all its references.

**Acceptance Scenarios**:

1. **Given** a person rates a conversation for a judge criterion, **When**
   the rating is saved, **Then** it keeps the rater reference, the time, the
   verdict or score, the judge id and version, and the reference to the
   rated conversation (a dataset case, or a run item from #126).
2. **Given** a verdict or score that does not fit the judge version's scale,
   **When** it is saved, **Then** it is refused with a fixed code.

---

### User Story 5 - Personal-data classification, retention, deletion and audit (Priority: P1)

A data protection officer relies on every dataset being classified for
personal data, with enforced access, retention and deletion, and on every
create, version, delete and personal-data access being audited without
content.

**Why this priority**: Principle II and the architecture constraints require
these rules before any recorded call is stored.

**Independent Test**: In an environment that refuses real personal data,
try to create a real-personal-data dataset; delete a dataset version and
check the tombstone and audit records.

**Acceptance Scenarios**:

1. **Given** the environment setting does not allow real personal data,
   **When** an editor creates a dataset classified as containing it, or
   uploads to one, **Then** the request is refused.
2. **Given** a dataset with real personal data, **When** a user without the
   required role lists its cases or requests its audio, **Then** access is
   refused, and every allowed access is audited.
3. **Given** a dataset version reaches its retention limit or an editor
   deletes it, **When** deletion runs, **Then** its audio and case contents
   are removed, a tombstone keeps the version number and counts, and runs
   that used it show it as deleted.
4. **Given** any create, new version, delete, classification change, rating
   or personal-data audio access, **When** it succeeds or is denied, **Then**
   exactly one metadata-only audit record is written (actor reference,
   action, entity type, id, version, outcome, correlation id).

---

### User Story 6 - Tester read access (Priority: P2)

A tester sees the callers, datasets and judges they may run, without seeing
recorded calls they may not hear.

**Why this priority**: Testers start runs in #126; the read boundary must
exist first.

**Independent Test**: As a tester-only user, list callers, datasets and
judges; real-personal-data datasets and restricted fields are absent.

**Acceptance Scenarios**:

1. **Given** a tester-only user, **When** they list callers, datasets and
   judges, **Then** they see the items they may run, and no dataset with
   real personal data.
2. **Given** a tester-only user, **When** they read a caller or judge,
   **Then** they receive caller instructions and judge rubrics only as
   allowed by [NEEDS CLARIFICATION: may tester-only users read caller
   instructions and judge rubrics in full, only a summary, or not at all?].
3. **Given** any user, **When** they call any endpoint, **Then** the role
   check runs on the server.

---

### Edge Cases

- Two editors save the same item at once: the second save carries an
  outdated copy and is refused as a conflict; no version is lost or merged.
- A list reaches its item limit (200 callers, 100 datasets, 50 judges, 2,000
  cases per dataset version): further creates are refused with a fixed code.
- A list is longer than one page: pages hold at most 100 items and the
  response also returns the counts used by the navigation badges.
- A caller or judge references a judge, dataset or caller that is deleted:
  the reference stays and reads as deleted.
- A dataset version used by a past run is deleted: the run keeps the
  tombstone (version number and counts).
- Audio access fails part-way, or storage is unavailable: the request fails
  with a fixed code, no partial case is stored, and a failure metric is
  emitted.
- A classification change from synthetic to real personal data on an
  environment that refuses real personal data is refused like a create.
- Caller instructions contain made-up personal details (for example
  "INV-2207"): they are classified as synthetic.
- Names with control characters, path separators or relative segments are
  refused, never used as storage paths.

## Requirements *(mandatory)*

### Functional Requirements

**Entities and versions**

- **FR-001**: The system MUST store simulated callers with name, summary,
  channel plan (voice, text, voice then text), instructions (at most 4,096
  bytes), persona (language and accent, background, mood, interruptions),
  limits (minutes and turns), success criteria (at most 10, each at most 200
  characters), scoring judges and a review state (`ready` or
  `needs_review`).
- **FR-002**: The system MUST store datasets with name, source (synthetic
  speech, recorded calls, simulated callers, chats, human ratings),
  personal-data classification (none, synthetic, real personal data),
  intended use (quality gate, exploratory, judge calibration) and a case
  list per version.
- **FR-003**: The system MUST store cases with name, scenario tag, channel,
  either audio (reference and duration, optional transcript) or text turns,
  and an expected outcome (expected agent or community and an expected
  result statement).
- **FR-004**: The system MUST store judges with type (LLM judge, code check,
  audio check, audio judge, human rating), scale (pass or fail, 1 to 5),
  rubric (at most 8 KiB), a pinned judge model reference for LLM types,
  inputs read (transcript, trace, case), scope (datasets and callers),
  channels, gating flag, gate threshold (80 to 100 %) and the "unsure
  verdicts go to people" flag. It stores the model reference only; it does
  not provision or call the model.
- **FR-005**: The system MUST store human ratings with rater reference, time,
  verdict or score, judge id and version, criterion, and a reference to the
  rated conversation (dataset case, or run item from #126).
- **FR-006**: Saving a new caller, dataset or judge MUST create `v1`; saving
  a change MUST create the next version (`v2`, `v3`, …). Earlier versions
  MUST stay readable and unchanged, and the latest version MUST be the
  default for new runs.
- **FR-007**: Any request that edits an existing version in place MUST be
  refused with a fixed code.
- **FR-008**: A save based on an outdated copy MUST be refused as a conflict
  (`409`) and change nothing.

**Validation and limits**

- **FR-009**: The system MUST enforce these limits: 200 callers, 100
  datasets, 50 judges, 2,000 cases per dataset version, audio at most 10
  minutes per case, rubric at most 8 KiB, caller instructions at most 4,096
  bytes, at most 10 success criteria of at most 200 characters, list pages
  of at most 100 items.
- **FR-010**: Validation failures MUST return the field path and a fixed
  code and MUST NOT echo the rejected value.
- **FR-011**: Audio uploads MUST pass format and size checks before they are
  kept; accepted audio is the runtime's voice format (16-bit PCM, mono,
  24 kHz) or is converted to it on upload. Malformed, oversized or
  over-length audio and names with path tricks MUST be refused.
- **FR-012**: Audio MUST be kept outside the case record, addressed by
  dataset, version and case; the case record MUST keep only a reference and
  the duration.

**Access**

- **FR-013**: Every endpoint MUST check the caller's role on the server.
  Editors (`Configuration.Manager`) create, version and delete; testers (the
  configured test role) read callers, judges and datasets without real
  personal data. The release approver role (#166) has no evaluation rights.
- **FR-014**: Datasets classified as real personal data MUST be readable
  (case lists and audio) only by [NEEDS CLARIFICATION: editors, or a
  separate dedicated data-access role for recorded calls?]; others receive
  `403`.
- **FR-015**: Audio playback MUST go through the service or through
  short-lived delegated access reviewed in the plan; no long-lived storage
  keys or shared tokens are handed out.

**Personal data, retention and deletion**

- **FR-016**: Each environment MUST have a setting that allows or refuses
  real personal data, refusing it by default. While it refuses, creating a
  real-personal-data dataset, changing a classification to it, or uploading
  to such a dataset MUST be refused.
- **FR-017**: Dataset versions MUST be deleted when they reach their
  retention limit: [NEEDS CLARIFICATION: retention per classification;
  proposed none and synthetic kept until deleted, real personal data at most
  90 days]. Storage-level expiry rules MUST match these limits.
- **FR-018**: An editor MUST be able to delete a dataset version. Deletion
  (manual or by retention) MUST remove its audio and case contents and keep
  a tombstone with the version number and counts; references from runs
  MUST show it as deleted.

**Audit, contract and operations**

- **FR-019**: Every create, new version, delete, classification change,
  rating and personal-data audio access MUST write exactly one
  metadata-only audit record (actor reference, action, entity type, id,
  version, outcome, correlation id), for both success and denial.
- **FR-020**: List endpoints MUST return the counts used by the navigation
  badges and pages of at most 100 items.
- **FR-021**: The service contract MUST be a versioned contract file
  (1.0.0) covering callers, datasets, versions, cases, audio, judges,
  ratings and counts; CI MUST check the service and the management client
  against it.
- **FR-022**: Evaluation data MUST have one owning service; nothing else
  reads its store.
- **FR-023**: Infrastructure MUST be declared in Terraform. Audio storage
  MUST be private (private network access only), have shared-key access
  disabled, use managed identities only, stay in the environment's region,
  be encrypted at rest and in transit, and have lifecycle rules matching
  FR-017.
- **FR-024**: Every log event MUST follow the structured schema (timestamp,
  severity, service, environment, event, outcome, correlation id), use fixed
  event names and contain no content; API and storage failures MUST emit
  metrics.
- **FR-025**: Documentation MUST cover data ownership, the entity model and
  data flows (Mermaid), classification and access, the personal-data
  setting, roles, the contract, and a storage, retention and deletion
  runbook.

### Key Entities

- **Simulated caller**: a scripted test caller; has an id, a review state
  and immutable versions. Each version holds the instructions, persona,
  limits, success criteria and judge references.
- **Dataset**: a named collection of test cases with a source,
  classification and intended use; has immutable versions. Each version
  holds its case list or, once deleted, a tombstone.
- **Case**: one test conversation input in a dataset version, with a
  scenario tag, channel, audio reference or text turns and an expected
  outcome.
- **Judge**: a scoring rule with type, scale, rubric, model reference, scope
  and gate settings; has immutable versions.
- **Human rating**: one person's verdict or score for a judge version
  criterion on one conversation (case or run item).
- **Audit record**: metadata-only trace of an evaluation action and its
  outcome.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % of saved changes to callers, datasets and judges produce
  a new version, and 0 earlier versions differ when read back after later
  saves (verified by automated tests).
- **SC-002**: 100 % of in-place edit attempts and outdated-copy saves are
  refused with no data change.
- **SC-003**: 100 % of limit and validation failures return a field path and
  fixed code and never contain the rejected value.
- **SC-004**: In an environment that refuses real personal data, 0
  real-personal-data datasets or uploads can be created.
- **SC-005**: Every audited action produces exactly one audit record, and 0
  audit or log records contain caller instructions, rubrics, transcripts or
  audio.
- **SC-006**: After deletion, 0 audio files or case contents of the deleted
  version remain, and its tombstone still reports the version number and
  counts.
- **SC-007**: Tester-only users receive 0 real-personal-data datasets and 0
  restricted fields in any response.
- **SC-008**: The contract checks in CI pass for both the service and the
  management client.
- **SC-009**: The infrastructure plan shows audio storage with no public
  network access, no shared-key access and lifecycle rules matching the
  retention limits.

## Assumptions

- Every successful save creates a new version; there is no separate
  working copy in this feature (the issue's acceptance criteria describe
  "saves a change … a new version is created"). Per-user drafts are #129.
- Where the evaluation data lives (a new bounded service or a management
  module) is a plan decision; the rejected option is recorded there, and
  #126 follows the same placement.
- Recorded customer calls stay blocked until the personal-data review is
  approved; the default environment setting refuses real personal data.
- Judge model deployments and quotas are added by #139; this feature only
  stores the model reference.
- Human rating flows, agreement figures, coverage, import formats, run
  execution and all screens are out of scope (#126, #130, #131, #139, #140,
  #144, #145, #155, #157, #160, #167, #169).
- Testers can start runs in #126; this feature only provides their read
  access.
