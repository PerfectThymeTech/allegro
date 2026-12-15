---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 5
status: open
---

# Analysis pass 5: observable controls

The [alternative](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7750768140)
answers the pass-four request for a new approach. [Assessment on `2968bc6`](research.md#pass-4-alternative-observable-controls):
public documentation supports individual checks, not equivalence to all
four holds. All remain HIGH. No risk acceptance, implementation approval
or live authority. #183 T033 stays blocked.

Reply on [#193](https://github.com/PerfectThymeTech/allegro/pull/193) with
`@copilot pass 5 Q2: …, Q3: …, Q4: …`. Supply Q1 separately when available.
Choices direct revisions only; missing evidence keeps the affected hold open.

## Q1: Independent review evidence

**Question:** When available, which non-sensitive reference records the second authorized user's independent controller review and the platform owner's permission checks? (U3, HIGH)

Why it matters: [Start permits overrides](research.md#u3--who-can-launch).
Only the trusted controller enforces a fixed bodyless request. Review is
outstanding; no repeat vote is needed.

**Recommended:** Keep the hold until the review covers separate digest promotion, strict caller checks, effective launch rights, external exposure and cost.

## Q2: Trust in the first claimant

**Question:** Should the design rely on exclusive job identity and Azure running the pinned template instead of requiring a measured image and instance attestation? (U2, HIGH)

Why it matters: [the signed receipt](research.md#u2--what-a-receipt-establishes)
authenticates the first key's subsequent messages, not its original holder.

**Recommended:** Option A: Assess the narrower trust model only if the platform owner can show exclusive identity use and rejection of unauthorized first claims.

| Option | Design consequence |
| --- | --- |
| A | Revise the plan, claim contract, T031/T032 and LQ5 to require digest provenance, exact ARM correlation, one authenticated claim and verified receipt. Keep blocked if exclusivity or wrong-claim rejection cannot be shown. |
| B | Retain the measured-instance hold. Template and receipt checks are additional controls only. |

## Q3: Application deadline

**Question:** Should expiry require local cancellation and a durable stop request by the deadline, with remote completion and ARM delivery tracked separately? (U1, HIGH)

Why it matters: [replica timeout and local abort](research.md#u1--what-stops-at-expiry)
cannot prove remote work ended or a named stop reached ARM on time,
especially when launch is unresolved.

**Recommended:** Option A: Specify testable local obligations without promising provider cancellation. Never allow a post-expiry model send or a late pass.

| Option | Design consequence |
| --- | --- |
| A | Revise FR-019/SC-004, contract, T019/T024/T031 and LQ6 to require application cutoff and durable revocation by dispatch + 1,800 s without GitHub. Issue named stop immediately when identifiable; track unresolved delivery and provider work under quarantine. Require evidence for the final-send race and delayed starts. |
| B | Keep current cessation and named stop issuance requirements. Hold for same-path timing evidence; local fencing alone cannot qualify. |

## Q4: Shutdown evidence and cost

**Question:** Should corroborated named terminal evidence replace exhaustive process proof, and should the hard residual cost ceiling remain? (U4, HIGH)

Why it matters: [exit details and spending alerts](research.md#u4--when-to-reuse-the-slot)
do not establish complete process history or a maximum bill. All options
block every revision on uncertain launch, shutdown or pending work.

**Recommended:** Option A: Define corroboration with the platform owner and retain the cost ceiling. Never release on stop acknowledgement alone.

| Option | Design consequence |
| --- | --- |
| A | Revise cleanup proof in the contract and LQ6: exact terminal GET, consistent end time and expected exits, no pending or delayed work, owner reconciliation of uncertainty. Still require the owner-backed residual ceiling. |
| B | As A, but propose a different cost policy for review in sizing, T004/T006 and LQ2: bounded resources, priced exposure, monitored thresholds and escalation, explicitly not a guaranteed total. No activation without an owner-approved cost policy. |
| C | Retain both pass-four evidence standards. Use the new checks only as corroboration. |

## Analysis pass 4: evidence hold

The [maintainer answered](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7744535296)
the [four design choices on `02a9fe0`](https://github.com/PerfectThymeTech/allegro/blob/02a9fe0/specs/192-azure-synthetic-evaluation/questions.md)
with **Q1 A, Q2 A, Q3 A, Q4 A**. No new evidence, risk acceptance or
approval. The [owner checklist](plan.md#pass-4-evidence-checklist) tracks
the four unresolved HIGH findings on one execution path.

The alternative prompted pass 5, not a change to the current evidence bar.

## Analysis pass 3: revised requirements

[Maintainer answers on `ed55682`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7736916261):
**Q1 A** excludes the Azure Automation relay as documented. **Q2 A** keeps
Container Apps Jobs and Azure Batch blocked under the original requirements.
[Revisions on `37181bd`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7743647847)
supersede [both evidence requests](https://github.com/PerfectThymeTech/allegro/blob/37181bd/specs/192-azure-synthetic-evaluation/questions.md):
Q1 permits joint proof and Q2 separates work and verdict expiry from confirmed
shutdown. Reassess both on one path. No risk acceptance, approval or host selection.

One concurrent run across revisions and refusal before model request 501
remain mandatory. [LQ1–LQ7](quickstart.md#live-qualification-checklist) are
unchecked; #183 T033 stays blocked and must pass live before T046 and merge.

## Analysis pass 2: answered

[Maintainer answers on `429c7d2`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7733573817):
Q1 B (compare only), Q2 A (reject the watchdog as sole enforcement).
The [joint comparison](research.md#pass-2-joint-arm-and-cutoff-comparison)
selects neither host. These choices direct design only. Before approval, map the
selected operations, permissions and failure cases in the contract, add
test-first tasks for the Azure side of T014/T023–T024 and repeat analysis.

### Prior Q1: Authorize and identify one run through ARM

**Question:** How should the protected workflow prove via ARM that exactly the approved application run finished? (U2, HIGH)

Why it matters: [App Start](research.md#5-arm-correlation-assessment) returns
app state, not a receipt for a one-use request. ARM does not forward calls to
the private listener. The [contract](contracts/evaluation.md#request-admission-and-observation)
describes requirements, not an available API. A valid image and healthy app
cannot establish FR-011/014/016/020 or SC-003.

**Recommended:** Option A: Require a documented ARM mapping first. Do not give GitHub resource writes or direct access to the app or control record.

| Option | Description |
| --- | --- |
| A | Keep the app host on hold for a platform-owner reference to a supported ARM surface. Verify exact operations, grant issuer, one-use SHA/digest binding, request ID, cancellation and authenticated summary for that ID. Keep template verification in Azure if it needs broader reads. |
| B | If no existing surface qualifies, return a separate design comparison of the smallest ARM integration versus another Azure host for the same entry point. Include new trust, permissions, state and cost; select neither without review. |
| Short | Another compliant design direction (10 words or fewer). |

### Prior Q2: Guarantee actual termination

**Question:** Should we rule out the proposed watchdog or hold it for evidence of a hard stop within 30 minutes of the original request? (U1, HIGH)

Why it matters: U1 reappeared after remediation. [Native shutdown](research.md#4-native-termination-assessment)
only bounds grace after the termination signal. The [candidate guard](research.md#minimum-guard-for-review-only)
adds an independent regional process, app read/stop authority, a private
conditional record and an authenticated supervisor exchange. It can reject
late work and quarantine uncertainty, but cannot guarantee when Azure will
schedule it or complete a stop. A failed verdict is not FR-019/SC-004 proof.

**Recommended:** Option A: Do not adopt the watchdog on current evidence. Compare only execution boundaries with enforceable termination independent of GitHub.

| Option | Description |
| --- | --- |
| A | Reject this guard as the sole enforcement mechanism. Keep the app code and reviewed fixtures; assess a host-enforced cutoff for the entire evaluator process tree, with expired starts fenced out and confirmed termination by the original deadline. Bring alternatives back before changing hosts. |
| B | Hold the app and guard proposal for a platform-owner guarantee covering clock error, scheduling/failover, stop propagation, shutdown and confirmation. Require a positive shutdown reserve and timely proof even on runner or supervisor loss before considering its authority or state. |
| Short | Another enforceable termination design (10 words or fewer). |

Both decisions must hold together. Neither chooses a job, controller,
workflow change or relaxed deadline. One run across revisions, no automatic
retries and refusal before model request 501 remain mandatory. The
[qualification checklist](quickstart.md#live-qualification-checklist) remains
entirely open. #183 T033 remains blocked.

## Analysis pass 1: answered

[Maintainer answers on `bf2d2db`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731692895):
Q1 App, Q2 Guard (assessment only), Q3 Gap. [Q4 A](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949)
stands. See [clarifications](spec.md#clarifications). No implementation
approval, guard selection or authorization to publish, provision or execute.

[Previous questions and options](https://github.com/PerfectThymeTech/allegro/blob/c02d4c81b34f4b036fcd6a40eea93c42bbb6be11/specs/192-azure-synthetic-evaluation/questions.md)
· [Application reuse and workflow gap](research.md#reuse-assessment-for-analysis-pass-1)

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
