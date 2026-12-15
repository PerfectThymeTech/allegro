---
feature: 192-azure-synthetic-evaluation
gate: clarify
round: 2
status: answered
---

# Clarify round 2: answered

[Round 2 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7727891449)
on `0b6bd73`: Q1 A, Q2 A, Q3 A. See the [specification](spec.md#clarifications).
The maintainer retains model selection and approval. These answers do not
authorize implementation or deployment. T033 remains blocked pending verification.

## Q1: Evidence freshness

**Question:** When should a dated evidence item become too old to use for a plan or apply? (FR-004, SC-002)

Why it matters: a record can be current when the plan is reviewed but stale
by the time the platform owner confirms it.

**Answer:** A. Recheck at plan and apply. Changes to capacity, terms or
workload assumptions require new evidence and sizing even within the window.

| Option | Description |
| --- | --- |
| A | Reject evidence older than 30 days or past its stated expiry, whichever comes first. |
| B | Require a platform-owner expiry date per item and use it instead of a fixed maximum age. |

## Q2: Reporting outside Sweden Central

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

## Q3: Runbook diagrams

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
