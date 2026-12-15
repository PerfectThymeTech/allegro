---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 4
status: open
---

# Analysis pass 4: joint proof and separate cleanup

Review [the proposal on `feb0938`](https://github.com/PerfectThymeTech/allegro/blob/feb0938/specs/192-azure-synthetic-evaluation/research.md#revised-pass-3-joint-proof-and-work-cutoff).
These are **design decisions only**. All four must be resolved on one path.
No risk acceptance, implementation approval or permission to run. Reply on
[#193](https://github.com/PerfectThymeTech/allegro/pull/193) with
`@copilot pass 4 Q1: …, Q2: …, Q3: …, Q4: …` and non-sensitive references
where available. A hold stays open without evidence.

## Q1: Trust boundary

**Question:** Should we continue assessing an authenticated, externally reachable control app that alone starts and observes a private manual job through ARM? (U3, HIGH)

Why it matters: [the controller](plan.md#source-code-repository-root) keeps
raw Start off GitHub, but its own identity could submit overrides. Its code,
release, public control ingress, tenant registration and private state become
trusted infrastructure. No such authority has been granted.

**Recommended:** Option A: Review this boundary before considering adoption. It preserves named cancellation without exposing the evaluator or either provider.

| Option | Description |
| --- | --- |
| A | Continue design only: require independent controller promotion, verified least privilege, fixed bodyless Start, strict HTTPS caller checks and review of the added cost and exposure. |
| B | Reject external controller ingress. Compare a hosted-compatible authenticated message exchange with private Azure control, retaining ARM lifecycle operations and all proof obligations. |

## Q2: Exact application proof

**Question:** What should establish that the named reviewed execution, not another process with the same identity, made the first claim? (U2, HIGH)

Why it matters: this finding reappeared after remediation. [The workflow grant](contracts/evaluation.md#request-admission-and-observation)
can bind approval to the run; a managed identity and execution name alone
cannot bind the first process key. Signatures then prove continuity only.

**Recommended:** Option A: Require a supported execution-bound identity or attestation before trusting that key.

| Option | Description |
| --- | --- |
| A | Hold the claim protocol for platform evidence binding the instance key to the exact host execution and measured image, then test a competing claim and forged receipt. |
| B | Assess a fresh isolated principal and immutable launch boundary per request, including proof of exclusive use, revocation and added deployment permissions. |

## Q3: Strict work and verdict cutoff

**Question:** How should we prove that evaluation stops and termination is requested by the original deadline even if the sender pauses, a call hangs or the runner disappears? (U1, HIGH)

Why it matters: this finding reappeared after remediation. [Expiry](contracts/evaluation.md#work-cutoff-and-cleanup)
can invalidate a verdict, but a pause between reservation and send, a delayed
decision write or an unresolved ARM start can defeat timely enforcement.
Aborting a local wait does not prove remote cancellation.

**Recommended:** Option A: Require evidence for the last possible send, work cessation, decision and stop request, not process disappearance by minute 30.

| Option | Description |
| --- | --- |
| A | Hold for documented bounds on this path covering clocks, stale sends, outstanding operations, hung scoring, expiry races and delayed launch. Derive an early stop margin; refuse insufficient budget. |
| B | Compare a different Azure execution boundary with enforceable work isolation and deadline-aware dispatch, keeping the same joint proof, cancellation, zero retries and pre-send cap. |

## Q4: Safe reuse and residual cost

**Question:** What evidence may release the global slot after success, failure or cancellation when Azure exit details are incomplete? (U4, HIGH)

Why it matters: named stop can return 202. [Execution GET](research.md#execution-boundaries)
does not guarantee complete replica history or exclude delayed work.
Unknown shutdown blocks every revision and may continue to incur charges.

**Recommended:** Option A: Require affirmative, complete exit evidence and an owner-backed cost bound; otherwise keep the slot closed.

| Option | Description |
| --- | --- |
| A | Require a platform-owner reference for complete named exit and no pending work, including reconciliation of ambiguous starts and residual spend. Keep quarantine if proof is missing. |
| B | Assess a per-run disposable execution boundary with independently verified removal, no delayed starts and cost limits before reuse. Do not grant teardown authority to GitHub. |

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
only bounds grace after the termination signal. The [candidate guard](contracts/evaluation.md#candidate-guard-protocol--not-adopted)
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
