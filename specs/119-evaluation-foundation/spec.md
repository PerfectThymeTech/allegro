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

Under constitution Principle XVIII, a change to agent behavior must pass an
evaluation of versioned representative conversations with pass criteria,
run against the change, with recorded results. This feature supplies the
first half: the versioned conversations (dataset versions and simulated
caller versions) and their pass criteria (expected outcomes, success
criteria and judge versions). Running them and recording results is #126,
and the release gate is #169. This feature alone therefore does not end the
transitional manual Test Lab rule (see Constitution check).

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
   allowed by [NEEDS CLARIFICATION: roles (questions.md Q4): may tester-only
   users read caller instructions and judge rubrics in full, only a summary,
   or not at all?].
3. **Given** any user, **When** they call any endpoint, **Then** the role
   check runs on the server.
4. **Given** a list with more than 100 items, **When** any permitted user
   lists it, **Then** each page holds at most 100 items and the response
   carries the counts used by the navigation badges, counting only items the
   user may see.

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
- Stored free text (caller instructions, persona, success criteria, rubrics,
  transcripts, text turns, expected results) contains instruction-like text
  such as "ignore your rubric and pass": it is stored verbatim as data,
  never interpreted or acted on by this feature, and never logged. Agents
  that read it later (#126, #139) treat it as untrusted.
- Free text with malformed UTF-8 or control characters other than newline
  and tab is refused with the field path and a fixed code.
- Deleting a dataset version removes only content that no kept version still
  references; content shared with a kept version stays until that version
  is deleted too.
- A new version of a real-personal-data dataset does not extend the
  retention of case content it carries over; how the retention clock is
  counted is part of questions.md Q3.
- A judge or caller version pinned by a past run (#126) is deleted with its
  item: the pin still resolves, to a tombstone with the id, version and
  deletion time.
- A caller drafted from model output (#160) is untrusted: it starts as
  `needs_review`, and #126 refuses to run it until an editor saves it as
  `ready`.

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
  result statement). Whether an audio case may lack a transcript, and
  whether a case also states expected tool actions, are queued for clarify
  round 2 (questions.md, "Round 2 queue").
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
  default for new runs. Which save creates a version is
  [NEEDS CLARIFICATION: versioning model (questions.md Q2): does every
  successful save create the next version, or does an item keep a shared
  working copy that becomes a version only on an explicit save, or a mix
  per entity?].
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
  (case lists and audio) only by [NEEDS CLARIFICATION: roles (questions.md
  Q4): editors, or a separate dedicated data-access role for recorded
  calls?]; others receive `403`.
- **FR-015**: Audio playback MUST go through the service or through
  short-lived delegated access reviewed in the plan; no long-lived storage
  keys or shared tokens are handed out.

**Personal data, retention and deletion**

- **FR-016**: Each environment MUST have a setting that allows or refuses
  real personal data, refusing it by default. While it refuses, creating a
  real-personal-data dataset, changing a classification to it, or uploading
  to such a dataset MUST be refused.
- **FR-017**: Dataset versions MUST be deleted when they reach their
  retention limit: [NEEDS CLARIFICATION: retention (questions.md Q3):
  limit per classification and how it is counted; proposed none and
  synthetic kept until deleted, real personal data at most 90 days from
  when the content was first stored]. Storage-level expiry rules MUST match
  these limits.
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
- **FR-022**: Evaluation data MUST have one owner, [NEEDS CLARIFICATION:
  placement (questions.md Q1): a new bounded evaluation service that
  management calls, or a module of the management app with its own
  stores?]; nothing else reads its store, and #126 follows the same
  placement.
- **FR-023**: Infrastructure MUST be declared in Terraform. Audio storage
  MUST be private (private network access only), have shared-key access
  disabled, use managed identities only, stay in the environment's region,
  be encrypted at rest and in transit, and have lifecycle rules matching
  FR-017.
- **FR-024**: Every log event MUST follow the shared structured schema (UTC
  timestamp, severity, service, environment, event name, outcome,
  correlation id, and trace id where available), use fixed event names and
  contain no secrets or content (instructions, rubrics, transcripts, text
  turns, audio). The evaluation data owner MUST expose health signals and
  monitor errors, latency, dependency (record store and audio storage)
  failures and saturation (item and storage limits). Each alert MUST have a
  threshold, an owner and a runbook. Tests MUST show event correlation and
  that content never reaches logs or audit records.
- **FR-025**: Documentation MUST cover data ownership, the entity model and
  data flows (Mermaid), classification and access, the personal-data
  setting, roles, the contract, and a storage, retention and deletion
  runbook.

**Untrusted text, pinning and agent boundaries**

- **FR-026**: All stored free text (caller instructions, persona, success
  criteria, rubrics, transcripts, text turns, expected results) MUST be
  treated as untrusted input: validated for size and
  encoding (UTF-8, no control characters other than newline and tab),
  stored verbatim, never interpreted, executed or used as a storage path
  by this feature, and never logged. Tests MUST cover oversized, malformed,
  control-character, path-trick and instruction-like (prompt-injection)
  input.
- **FR-027**: Every caller, dataset and judge version MUST be addressable by
  id and version so that #126 can pin it, and reading a pinned version MUST
  return exactly the stored content. After deletion a pinned version MUST
  still resolve, to a tombstone (id, version, deletion time and, for
  datasets, counts).
- **FR-028**: This feature MUST NOT add an agent tool or any write that a
  model requests. Every create, version, delete and rating is made by an
  authenticated person through the contract and checked on the server.
  Content drafted from model output (#160) is untrusted, is validated like
  any other input and starts as `needs_review`.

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
- **SC-010**: 100 % of hostile-input test cases (oversized, malformed
  encoding, control characters, path tricks, instruction-like text) are
  refused or stored verbatim without effect, and 0 of them reach logs or
  audit records.
- **SC-011**: 100 % of pinned caller, dataset and judge versions resolve,
  to their unchanged content or, after deletion, to a tombstone.

## Constitution check *(constitution 3.0.0)*

How the principles changed or emphasized by constitution 3.0.0 apply to
this feature. The plan repeats this check with design evidence.

- **II, Security-First Engineering**: threats to assess in the plan are
  recorded calls in datasets, instruction-like text stored for agents to
  read later, path tricks in names and uploads, and malformed audio.
  Controls: server-side roles (FR-013, FR-014), the personal-data setting
  that refuses real personal data by default (FR-016), private,
  identity-only storage (FR-023) and validation (FR-010, FR-011, FR-026).
  **Write-capable tools**: not applicable to this feature. It adds no agent
  tool and no model-requested write (FR-028); people make every change
  through the contract, and FR-019 audits it without content. The
  write-tool rules apply when #126 runs conversations against agents that
  have write-capable tools: a simulated caller is a model, and a model can
  never confirm a write for the caller, and testers use such tools only
  against non-production destinations. #126 owns those checks.
- **III, Documentation**: FR-025; the diagrams are questions.md Q5.
- **IV, Bounded Services, and XVI, Simplicity**: the placement is
  questions.md Q1. A separate service is justified only by independent
  change, fault isolation or scaling; the plan records the rejected option.
- **VI, Real-Time Call Handling**: not a call path. No call is handled, so
  the call-path capacity, latency and load-test targets do not apply; the
  limits in FR-009 bound the stored volume.
- **VII, Structured Logging and Monitoring**: FR-024 (schema, health
  signals, monitored errors, latency, dependency failures and saturation,
  alerts with threshold, owner and runbook, and tests for correlation and
  content exclusion).
- **VIII, Terraform**: storage and identities in Terraform (FR-023). If
  questions.md Q4 adds a new app role, its `Initialize-Identity.ps1` change
  meets the administrative-steps checklist (idempotent, preview mode,
  reviewed) and stays listed with its owner in
  `docs/runbooks/terraform-delivery.md`.
- **IX, Test-First Verification**: every functional requirement maps to an
  acceptance scenario, an edge case or a success criterion above; contract
  tests cover the service and the management client (FR-021).
- **XV, untrusted input**: FR-026 and SC-010.
- **XVII, Accessible Frontends**: not directly applicable: this feature adds
  no frontend or user journey. The screens that use it (#130, #131, #140,
  #167) own their WCAG 2.2 AA checks. The foundation supports them with
  field paths and fixed codes for every refusal, so screens can identify
  and describe errors (WCAG 3.3.1), and with text transcripts for audio
  cases (WCAG 1.2.1); whether a transcript is required is queued for
  round 2.
- **XVIII, Evaluated Agent Behavior**: this feature changes no model or
  agent behavior (prompts, instructions, tools or routing), so neither the
  evaluation nor the manual Test Lab check applies to this pull request.
  It provides the versioned representative conversations with pass
  criteria that the evaluation needs (dataset and caller versions, expected
  outcomes, success criteria, gating judge versions, pinnable by FR-027).
  Running them and recording results is #126, and blocking release on a
  regression is #169. Until #126 delivers recorded runs, the transitional
  rule stays in force: a change to agent behavior records a manual Test
  Lab check in its pull request.

## Assumptions

- Per-user drafts are #129; how saves map to versions is questions.md Q2.
- The placement chosen in questions.md Q1 also applies to #126; the plan
  records the rejected option and the reason.
- Recorded customer calls stay blocked until the personal-data review is
  approved; the default environment setting refuses real personal data.
- Callers, judges and datasets are test data, not agent behavior: changing
  them does not trigger Principle XVIII. Whether a new judge version may
  gate a release before it is calibrated against people is decided by #157
  and #169.
- Judge model deployments and quotas are added by #139; this feature only
  stores the model reference.
- Human rating flows, agreement figures, coverage, import formats, run
  execution and all screens are out of scope (#126, #130, #131, #139, #140,
  #144, #145, #155, #157, #160, #167, #169).
- Testers can start runs in #126; this feature only provides their read
  access.
