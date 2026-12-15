---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 1
status: open
---

# Open questions: analysis pass 1

[Pass 1 response](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949)
on `01c1487`: **Q1–Q3 open; alternatives requested. Q4 A answered.**
Review the [application reuse proposal](research.md#reuse-assessment-for-analysis-pass-1)
before choosing. The original [plan](plan.md), [contract](contracts/evaluation.md)
and [tasks](tasks.md) are not approved. No job, controller, workflow split,
change to #183's order or change to pre-merge timing is agreed.
Reply on [PR #193](https://github.com/PerfectThymeTech/allegro/pull/193):
`@copilot analysis pass 1 Q1: …, Q2: …, Q3: …`. Answers guide revisions
and another analysis pass, not implementation, provisioning or deployment.

## Q1: Prevent execution overrides

**Question:** Which isolated application execution boundary and T033 prerequisite should be taken forward for design? (I1, HIGH)

Why it matters: FR-014 limits the federated identity to one job, but even
on that one job [Azure's start API](research.md#4-authorize-only-a-fixed-start)
allows replacement of the reviewed template. FR-016 requires prevention,
not detection after launch. T014 and T023 depend on this boundary.

**Recommended:** Assess a synthetic-only application entry point first. Keep T033 before full T046 and before #183 merge.

| Option | Description |
| --- | --- |
| App | Assess the isolated app host with the T044 synthetic target only. Require one-use authorization, no work on boot, no override surface and correlated ARM results. Propose runner-wording edits to #183 for its own review. |
| One-shot | If app hosting cannot prove those properties, assess the same reviewed code on a bounded one-shot host. Require non-overridable admission. No direct Jobs Start grant. |
| Short | Another preventive design (10 words or fewer). |

## Q2: Enforce the deadline without GitHub

**Question:** How should Azure enforce 30 minutes from the start request even if the runner disappears? (U1, HIGH)

Why it matters: app restart and replica timeout do not enforce a single
attempt or cover startup delay. T013–T014 and T024 need [Azure-side
proof](research.md#can-a-synthetic-container-app-replace-a-job) independent
of runner cleanup.

**Recommended:** Require demonstrable whole-run termination, not just a timeout verdict. Reject any host that cannot prove it.

| Option | Description |
| --- | --- |
| Native | Require native Azure absolute expiry covering queue, startup, evaluation and shutdown, together with exclusive admission and no replay. |
| Guard | Assess a separate Azure expiry/termination safeguard only if native enforcement is insufficient. Review additional authority and state before selection; require delayed-start and runner-loss proof. |
| Short | Another independent time bound (10 words or fewer). |

## Q3: Deliver the protected workflow

**Question:** Is there a conforming trusted caller to reuse, or should the design specify the minimum missing workflow permissions and job boundaries? (C1, HIGH)

Why it matters: existing deployment and offline checks can be reused, but
[current workflows](research.md#are-shared-workflow-edits-unavoidable)
do not supply the reviewed unmerged image and protected run boundary together.

**Recommended:** Verify a named existing caller first. Only if none qualifies, scope the smallest shared change for review.

| Option | Description |
| --- | --- |
| Reuse | Name the caller and verify all required protections; remove the assumed workflow split from T025 only if it qualifies. |
| Gap | Specify only the missing trusted dispatch, build/publish separation and protected ARM run/observe steps. Any `.github/` edit requires separate review under Principle XIII. No issue or workflow is commissioned here. |
| Short | Another compliant delivery sequence (10 words or fewer). |

## Answered: Q4 — live proof and handoff (C2, HIGH)

**Answer:** A. [Independent qualification checklist](quickstart.md#live-qualification-checklist):
the platform owner verifies separately authorized live acceptance after
prerequisite merge. #183's maintainer records merged references and proof
before unblocking T033. All items remain open. T029–T030 are not live proof.

## Clarify round 2: answered

[Round 2 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7727891449)
on `0b6bd73`: Q1 A, Q2 A, Q3 A. See the [specification](spec.md#clarifications).
The maintainer retains model selection and approval. These answers do not
authorize implementation or deployment. T033 remains blocked pending verification.

### Prior Q1: Evidence freshness

**Question:** When should a dated evidence item become too old to use for a plan or apply? (FR-004, SC-002)

Why it matters: a record can be current when the plan is reviewed but stale
by the time the platform owner confirms it.

**Answer:** A. Recheck at plan and apply. Changes to capacity, terms or
workload assumptions require new evidence and sizing even within the window.

| Option | Description |
| --- | --- |
| A | Reject evidence older than 30 days or past its stated expiry, whichever comes first. |
| B | Require a platform-owner expiry date per item and use it instead of a fixed maximum age. |

### Prior Q2: Reporting outside Sweden Central

**Question:** Which content-free results may the hosted workflow record in GitHub outside Sweden Central? (FR-009, FR-021)

Why it matters: the spec keeps results and logs in the region but also asks
the hosted workflow to report the outcome and counts.

**Answer:** A. Only the FR-021 summary may appear on GitHub. The execution
reference must be non-sensitive. Underlying results and Azure logs stay in
Sweden Central.

| Option | Description |
| --- | --- |
| A | Allow only status, SHA, image digest, model version, execution reference and aggregate counts on GitHub. Keep underlying results and Azure logs regional. |
| B | Allow only status and a non-sensitive execution reference on GitHub. Keep the full content-free report, including counts, in Sweden Central. |

Neither option permits sample content in reports or logs or expands where
evaluation data may be processed.

### Prior Q3: Runbook diagrams

**Question:** How should the runbook arrange the diagrams so readers can see at a glance who deploys, who starts the job and where private calls happen? (FR-023)

Why it matters: operators must distinguish the hosted runner's control
actions from the Azure job's private model and Language requests.

**Answer:** A. Show the deployment and private data paths first, then the
sequence from review to reporting.

| Option | Description |
| --- | --- |
| A | Start with a left-to-right GitHub → Azure control plane → private workload map showing deployment and data paths. Follow with a top-to-bottom sequence from review through start, observation and reporting. |
| B | Use two side-by-side sequences, one for deployment and one for evaluation. Align the GitHub, Azure control and private workload columns to show which actions and data cross each boundary. |

## Round 1: answered

[Original questions](https://github.com/PerfectThymeTech/allegro/blob/4d93baea0396ded5e2be84ba75a821ca43f4d876/specs/192-azure-synthetic-evaluation/questions.md)
· [Answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7719184202)
on `18b64ae`: Q1 A, Q2 C, Q3 A, Q4 A, Q5 A. See the
[specification](spec.md#clarifications). No implementation or deployment
approval was granted. T033 remains blocked.
