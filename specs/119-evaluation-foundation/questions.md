---
feature: 119-evaluation-foundation
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: yes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Placement of evaluation data

**Question:** Should the evaluation data live in a new bounded evaluation service that management calls, or in a module of the management app with its own stores? (FR-022)

Why it matters: it decides the deployable units, the contract boundary, the
Terraform and identities, and #126 (runs) follows the same placement.

**Recommended:** Option A: a separate service isolates recorded calls and run
load from the management app and scales on its own (Principle IV), which
matters once #126 runs hundreds of conversations; the management app stays a
client of a versioned contract.

| Option | Description |
| --- | --- |
| A | New bounded evaluation service (own container app, stores, audio storage, API); management calls it through `code/contracts/evaluation.openapi.json` |
| B | Management module with its own containers and audio storage; simpler, but run load and personal data share the management app |
| Short | Provide a different short answer (<=5 words) |

## Q2: Retention per classification

**Question:** How long should dataset versions be kept for each personal-data classification before they are deleted automatically? (FR-017)

Why it matters: it sets the storage lifecycle rules, the deletion job and the
runbook, and it is a compliance commitment for recorded calls.

**Recommended:** Option A: synthetic and no-personal-data datasets are test
assets that past runs must keep; 90 days bounds the exposure of real caller
data while still covering a release cycle.

| Option | Description |
| --- | --- |
| A | None and synthetic: kept until an editor deletes them; real personal data: at most 90 days |
| B | None and synthetic: kept until deleted; real personal data: at most 30 days |
| C | Every classification: at most 365 days; real personal data: at most 90 days |
| Short | Provide a different short answer (<=5 words) |

## Q3: Access to real-personal-data datasets

**Question:** Who may list the cases and play the audio of a dataset classified as real personal data? (FR-014)

Why it matters: it decides whether a new Entra app role is needed
(`Initialize-Identity.ps1`, configuration guide) and how access is audited.

**Recommended:** Option B: a dedicated role keeps recorded-call access to
named people (least privilege) instead of every configuration editor, and
real recordings stay blocked by default anyway, so the role costs little now.

| Option | Description |
| --- | --- |
| A | Editors (`Configuration.Manager`) only; every access is audited |
| B | Only holders of a new dedicated data-access role (for example `Evaluation.PersonalData.Reader`); editors without it get `403`; every access is audited |
| C | Editors and testers alike; every access is audited |
| Short | Provide a different short answer (<=5 words) |

## Q4: What testers may read

**Question:** May tester-only users read caller instructions and judge rubrics in full when they list or open callers and judges? (User Story 6)

Why it matters: it decides the response shapes in the contract and what the
server must strip for testers.

**Recommended:** Option A: testers run callers and read judge verdicts, so
they need to know what a caller does and what a judge checks; neither
contains real personal data (caller instructions are classified synthetic).

| Option | Description |
| --- | --- |
| A | Yes, in full (read-only); only real-personal-data datasets are hidden |
| B | Summaries only: testers get name, summary, persona, limits and judge type and scale, never instructions or rubrics |
| C | No: testers see only names and ids of callers and judges |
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
