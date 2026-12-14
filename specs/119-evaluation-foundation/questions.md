---
feature: 119-evaluation-foundation
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: A, Q4: A, Q5: yes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Re-checked on 2026-12-14 against constitution 3.0.0 and harness v1.4.0. No
question has been answered yet. Changes since the first posting:

- **Q1** (placement) keeps its options; the reason now cites Principles IV
  (Bounded Services) and XVI (Simplicity).
- **Q2** (versioning model) is new. The first posting assumed that every save
  creates a version, but the issue leaves it open.
- **Q3** (retention) was Q2. The options now say when the 90-day clock
  starts.
- **Q4** (roles) merges the earlier Q3 (recorded-call access) and Q4 (what
  testers read). The issue lists them as one open question.
- **Q5** (diagrams) is unchanged.
- Two lower-impact items from Principles XVII and XVIII are queued for
  round 2 (end of this file). They are not asked yet.

## Q1: Placement of evaluation data

**Question:** Should the evaluation data live in a new bounded evaluation service that management calls, or in a module of the management app with its own stores? (FR-022)

Why it matters: it decides the deployable units, the contract boundary, the
Terraform and identities, and #126 (runs) follows the same placement.
Principle IV allows a separate service only for independent change, fault
isolation or scaling. Principle XVI asks for the simplest design that meets
the spec.

**Recommended:** Option A: the separate service meets all three Principle IV
reasons. It changes on its own (Test group releases), isolates faults
(storage and run failures don't reach configuration editing), and scales
alone once #126 runs hundreds of conversations. It also keeps recorded calls
out of the management app. Option B is simpler today, but #126 would have to
split it later (XVI).

| Option | Description |
| --- | --- |
| A | New bounded evaluation service (own container app, stores, audio storage, API); management calls it through `code/contracts/evaluation.openapi.json` |
| B | Management module with its own containers and audio storage; simpler, but run load and personal data share the management app |
| Short | Provide a different short answer (<=5 words) |

## Q2: Versioning model

**Question:** When does a save create a new immutable version of a caller, dataset or judge? (FR-006)

Why it matters: it decides the contract (one save call, or a working copy
plus a "save version" call), what a run pins, and how the screens (#130,
#131, #140) show unsaved work. Per-user drafts are #129 either way.

**Recommended:** Option A: it is the simplest model (XVI), matches the
issue's criteria ("an editor saves a change … a new version is created") and
the design's "Editing creates v2", and leaves nothing unversioned for a run
to pick up. One dataset save can carry many case changes and staged audio,
so large edits don't produce a version per case.

| Option | Description |
| --- | --- |
| A | Every successful save creates the next version; a dataset save may carry many case changes and staged audio at once |
| B | Each item has one shared working copy that anyone with edit rights changes; an explicit "save version" turns it into the next immutable version |
| C | A for callers and judges; B for datasets, whose cases and audio are built up over several edits |
| Short | Provide a different short answer (<=5 words) |

## Q3: Retention per classification

**Question:** How long should dataset versions be kept for each personal-data classification before they are deleted automatically, and when does the clock start? (FR-017)

Why it matters: it sets the storage lifecycle rules, the deletion job and the
runbook, and it is a compliance commitment for recorded calls. If the clock
restarted with each new version, copying cases forward would keep real
caller data indefinitely.

**Recommended:** Option A: synthetic and no-personal-data datasets are test
assets that past runs must keep. 90 days bounds the exposure of real caller
data while still covering a release cycle. Counting from first storage
means a new version can't extend it.

| Option | Description |
| --- | --- |
| A | None and synthetic: kept until an editor deletes them; real personal data: at most 90 days from when each case's content was first stored, not reset by new versions |
| B | As A, but real personal data at most 30 days from first storage |
| C | Every classification at most 365 days; real personal data at most 90 days from first storage |
| Short | Provide a different short answer (<=5 words) |

## Q4: Roles for recorded calls and tester reads

**Question:** Who may list the cases and play the audio of a dataset classified as real personal data, and may tester-only users read caller instructions and judge rubrics in full? (FR-013, FR-014, User Story 6)

Why it matters: it decides whether a new Entra app role is needed (a
reviewed `Initialize-Identity.ps1` change under Principle VIII and an entry
in the configuration guide), what the server strips for testers, and the
response shapes in the contract.

**Recommended:** Option A: a dedicated role limits recorded-call access to
named people (least privilege, Principle II) rather than every configuration
editor. Real recordings stay blocked by default anyway, so the role costs
little now. Testers run callers and read verdicts, so they need to know what
a caller does and what a judge checks. Neither contains real personal data:
caller instructions are classified as synthetic.

| Option | Description |
| --- | --- |
| A | Real-personal-data datasets: only holders of a new dedicated role (for example `Evaluation.PersonalData.Reader`), every access audited; testers read callers and judges in full, read-only |
| B | Real-personal-data datasets: editors (`Configuration.Manager`) only, every access audited; testers read callers and judges in full, read-only |
| C | Dedicated role as in A; testers get summaries only (name, summary, persona, limits, judge type and scale; never instructions or rubrics) |
| D | Editors only as in B; testers get summaries only as in C |
| Short | Provide a different short answer (<=5 words) |

## Q5: Documentation diagrams

**Question:** Should the documentation show the evaluation model with these Mermaid diagrams: an entity diagram (caller, dataset, dataset version, case, judge, rating with their version links), a flowchart of the service boundary and data flows (management → evaluation API → record store and private audio storage, with the identity and audit), and a sequence for audio upload and personal-data access? (FR-025)

Why it matters: Principle III requires diagrams of the boundaries and data
flows, and reviewers check the docs against this reading.

**Recommended:** Option A: it shows the three things a reader needs at a
glance (what is stored and versioned, who may reach which store, and how
audio and personal data are checked and audited).

| Option | Description |
| --- | --- |
| A | Entity diagram + boundary and data-flow flowchart + audio upload and access sequence (in `docs/architecture.md` and the new evaluation runbook) |
| B | Entity diagram and boundary flowchart only; no sequence diagram |
| C | One combined flowchart for entities and data flows |
| Short | Provide a different short answer (<=5 words) |

## Round 2 queue (not asked yet)

These items come from the constitution 3.0.0 re-check. They are lower impact
than Q1 to Q5, and a round asks at most five questions. They will be asked
in round 2 unless your round 1 answers settle them. You may answer them now
in the same comment (`R2a: A, R2b: A`). If you don't, they stay open.

### R2a: Transcript for audio cases (Principle XVII)

**Question:** Must an audio case carry a transcript? (FR-003)

Why it matters: WCAG 2.2 success criterion 1.2.1 (Level A) asks for a text
alternative to prerecorded audio. The Datasets screen (#130) plays case
audio, so it needs that text to conform.

**Recommended:** Option A: synthetic speech and imports don't always come
with text. Keeping storage permissive and putting the rule at playback meets
1.2.1 without refusing useful audio.

| Option | Description |
| --- | --- |
| A | Optional in storage; the screens offer playback only for cases that have a transcript, and show the others as "transcript missing" |
| B | Required: an audio case without a transcript is refused with a fixed code |
| C | Optional; #130 decides how to present audio without a transcript |

### R2b: Expected tool actions per case (Principle XVIII)

**Question:** Should a case's expected outcome also list expected tool actions (for example "called only after confirmation")? (FR-003)

Why it matters: Principle XVIII names tools as agent behavior to evaluate,
and Principle II requires caller confirmation before each write.

**Recommended:** Option A: contract 1.0.0 stays small (XVI), code-check
judges (#139) can already read the trace, and structured fields can come
later in an additive minor version.

| Option | Description |
| --- | --- |
| A | No new fields in 1.0.0: the expected result statement plus trace-reading code-check judges (#139) cover tool behavior |
| B | Add an optional structured list per case: tool, and called, not called, or called only after caller confirmation |
