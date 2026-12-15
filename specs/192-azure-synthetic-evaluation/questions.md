---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 3
status: open
---

# Open questions: analysis pass 3

The [comparison](research.md#pass-2-joint-arm-and-cutoff-comparison) and
[decision record](plan.md#source-code-repository-root) at `79aa756` leave
two HIGH findings open. All 24 requirements and eight success criteria
still map to the 30 pending tasks; all 60 field citations match. This is
not evidence of feasibility. Neither finding can be accepted as a risk.

**How to answer:** Comment on [#193](https://github.com/PerfectThymeTech/allegro/pull/193)
with `@copilot pass 3 Q1: A, Q2: A` to hold for evidence, or supply
alternatives and non-sensitive references. Review both for **the same
execution path**. No answer here selects a host or approves implementation.

## Q1: Authority and result isolation

**Question:** Should we exclude the Azure Automation relay or is there evidence it can restrict GitHub to one approved request and its verified summary? (U2, HIGH)

Why it matters: U2 reappeared after remediation. The [relay](research.md#smallest-arm-bridge-examined)
can identify its own job, but the caller can specify parameters and worker
group, reads can expose more than FR-021, and stopping the relay does not
stop the evaluator. Neither host authenticates the approved SHA/digest
through a run ID alone (FR-011/014/016/018/020, T014/T023–T024).

**Recommended:** Option A: Exclude this relay as documented. Do not broaden GitHub permissions or treat a successful relay job as proof.

| Option | Description |
| --- | --- |
| A | Record the exclusion in the plan. Wait for a platform-owner reference to a narrower ARM interface before revising the run contract. |
| B | Provide a supported configuration for evaluating this relay further. Verify grant issuer, one-use claim, immutable launch, exact cancellation and summary-only read against the [proof requirements](research.md#what-the-bridge-would-have-to-prove). |
| Short | Name another documented ARM boundary (10 words or fewer). |

## Q2: Host cutoff and retries

**Question:** Should we pause host selection for a platform guarantee or assess a specific alternative with documented termination and retry limits? (U1, HIGH)

Why it matters: U1 reappeared after remediation. [Neither timer](research.md#execution-boundaries)
proves all evaluator processes are gone and confirmed gone by the original
deadline, including delayed admission, startup and shutdown. Batch can also
retry on node recovery at retry limit zero (FR-019/020, SC-004, T013–T014/T024).

**Recommended:** Option A: Keep both hosts blocked until the platform owner supplies enforceable bounds, not observed timings.

| Option | Description |
| --- | --- |
| A | Hold for evidence covering expired-start refusal, zero retries including recovery, and host-enforced termination and confirmation within 1,800 seconds despite runner, relay or supervisor loss. Recalculate the shutdown reserve before reconsideration. |
| B | Name another Azure host with documented guarantees and references. Compare against the same ARM, privacy and deadline tests before any selection. |
| Short | Another compliant evidence path (10 words or fewer). |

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
