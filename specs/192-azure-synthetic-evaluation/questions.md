---
feature: 192-azure-synthetic-evaluation
gate: analyze
round: 12
status: answered
---

# Protected evaluation design decisions

## Q1: Pass 15 offline revision and review timing

**Answer:** @marvinbuss chose A on 2026-12-21: approved
02c3466d9c08e0ec9d664a99d61d287bfab8f09d and T083–T089 for disabled
offline implementation and tests only. The Azure platform/identity, Terraform
delivery/networking and evaluation/privacy design reviews are deferred until
after implementation and merge, before the first affected publication, live
operation or activation, whichever comes first. All existing holds remain
intact. This decision records analysis pass 12 and grants no publication,
deployment, permission, spending, live qualification or activation authority.

**Question:** Do you approve the revised disabled design at 02c3466d9c08e0ec9d664a99d61d287bfab8f09d, T083–T089 and the three independent design review deferrals for this delta, with all existing holds intact?

Why it matters: approval permits implementation of these offline corrections.
It does not grant access, lift an activation hold or resolve a review thread.

**Recommended:** A, for offline implementation and tests only. Require all three deferred reviews and resolution of findings before the first affected publication, live operation or activation, whichever comes first. No prior answer or bare approval grants this deferral.

Review the [exact design](https://github.com/PerfectThymeTech/allegro/tree/02c3466d9c08e0ec9d664a99d61d287bfab8f09d/specs/192-azure-synthetic-evaluation),
[evidence and open findings](research.md#pass-15-assessment),
[regression matrix](quickstart.md#pass-15-regressions) and
[ownership and rollback conditions](gates.md#proposed-review-deferral).
Only the following changes and their dependencies are up for decision:

- Price detection and PII per started 1,000-character record **per document**
  for CI and backlog, including abandoned calls. Require refreshed evidence,
  fingerprint and approval; no new spending or call allowance.
- Model independent authenticated restart proof with offline doubles. Quarantine
  uncertainty; never resume work. Keep acknowledgements distinct from authority.
  Retire only the matching late read and allow only verified named cleanup,
  never an inferred target. Recover only a provably unsent named Stop
  under a current fence; quarantine any possible transmission without resend.
- Require smoke at every admission gate, including Terraform. Keep suite
  receipts limited to isolated doubles; #252 owns the evaluator and live T033.
- Compare relevant root data reads against the independently authenticated
  baseline and fresh observations at both plan and saved-plan apply.
- Reject and recursively scan unknown evaluation and controller settings
  without disclosing their names or values. No permission changes.

| Option | One response on #193 |
| --- | --- |
| A | `@copilot approve 02c3466d9c08e0ec9d664a99d61d287bfab8f09d and T083–T089 for disabled offline work only; explicitly defer Azure platform/identity, Terraform delivery/networking and evaluation/privacy design reviews until after implementation and merge, before the first affected publication, live operation or activation, whichever comes first. Retain all holds.` |
| B | `@copilot Q1: B` with requested changes or a requirement for prior owner reviews. Do not implement while pending. |

The real continuity authority and credentials, Language permissions, OIDC
subject, workflow SHA, request host, Entra audience and independent build
provenance remain owner decisions, not defaults. No new store, grant, lease
repair, publication, live plan, provisioning, activation, review disposition
or merge. Keep #250 and #251 blocked, #183 independent and #252 qualification
mandatory. Repeat the disabled upgrade and rollback proof before merge.

### Analysis pass 12

This replaces the narrower, unapproved pass 11 proposal. All 24 requirements
and eight criteria map to tasks. Checked 33 scenarios, 81 constrained fields
and 16/16 checklist items. T001–T082 are unchanged; T083–T089 are pending.
No unresolved offline design contradictions or
accepted risks. This does not establish owner review, implementation,
convergence, green CI or live feasibility.

## Answered convergence pass 15

### Q1: Offline cost and continuity decisions

**Answer:** [@marvinbuss selected A for both](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897123265)
at `637b070a` (convergence pass 15). Price each started 1,000-character
record per document for both workloads, including abandoned calls. Require
independent authenticated proof of current state before restart admission.
If uncertain, quarantine and allow only already-verified named cleanup.
The [continuation](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897448995)
authorizes design and regression planning only, not implementation.

**Question:** Approve A for both items below, or specify a different choice for either? This is a proposal for the next offline design revision, not a deployment or review disposition.

**Recommended:** A. Price each workload by rounded Language text records and keep restart admission blocked unless independent continuity is proven. Retain the existing owner, privacy, review and activation controls.

| Material decision | Evidence and proposed limit | Owner and checkpoint |
| --- | --- | --- |
| [Language billing](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4981898138) / [Python](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982477721) | Both validators accept 0.44 at 1,000 and 1,001 characters. The [approved formula](data-model.md#capacity-and-cost) counts documents, but [Azure](https://azure.microsoft.com/en-us/pricing/details/language/) bills started 1,000-character records per document. Define the rate per text record. Multiply both detection and PII by documents and the rounded-up record count separately for CI and backlog, including abandoned calls. With fixture prices, require 0.44 at 1,000; 0.54 for CI alone at 1,001, 0.50 for backlog alone, 0.60 for both. Reject one unit below each floor at both gates. Do not change call counts or residual pricing. | Platform cost owner: refresh evidence, sizing fingerprint and approval before any affected plan. No new spending authority. |
| [Restart continuity](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982851556) / [non-launch](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982851636) | Real Blob doubles reject stale ETag/lease pairs. A store replaying an internally consistent earlier snapshot can lose a cancellation at the same fence; an in-process high-water counter cannot detect it after restart. Require deployment-owned, independently authenticated current-version evidence before restart admission. Without it, quarantine; permit only already-verified named cleanup. Model this offline, including same-fence rollback and loss of evidence. Never infer non-launch from a missing name. No new store, grant, boot repair or automatic reacquisition is approved. | Azure identity and delivery owners: settle the independent trust source and failure recovery in design before implementation and before lifting #250/#251. |

**Alternative B:** Keep the affected path blocked and return a different
bounded design. Do not accept the current price as sufficient or infer
continuity. Reply once on [#193](https://github.com/PerfectThymeTech/allegro/pull/193)
with `@copilot Q1: A` or specific instructions. Recheck affected design
gates and deferrals before implementing a changed commitment.

No proposed change to immutable OIDC subject, workflow SHA, exact request
host, Entra audience, publication or independent build provenance. Keep
both activation holds, all three deferred reviews, independent PR reviews,
the independent #183 foundation and #252's exact-revision T033.

## Answered Q1: Revised offline design, T072–T077 and three review deferrals

**Answer:** @marvinbuss chose A on 2026-12-18 in the live session:
"Approve 6ca46eab and T072–T077 for disabled offline implementation; explicitly defer all three reviews until after implementation and merge but before first activation or any affected live operation, whichever comes first".
The three reviews are Azure platform/identity, Terraform delivery/networking
and evaluation/privacy. Trusted build provenance remains design-only.

**Question:** Do you approve the revised design at 6ca46eabddc6baef0bfdf7d975611de7fcbddf2c and T072–T077 for disabled offline work only, explicitly deferring all three independent domain design reviews until after implementation and merge but before first activation or any affected live operation, whichever comes first?

Why it matters: the [five choices](spec.md#session-2026-12-18) change success
criteria, cost and trust boundaries. The earlier approval did not cover
these changes. Review the [exact proposal](https://github.com/PerfectThymeTech/allegro/tree/6ca46eabddc6baef0bfdf7d975611de7fcbddf2c/specs/192-azure-synthetic-evaluation),
[tasks](tasks.md#phase-16-us1--verify-first-deployment-and-joint-exposure-p1)
and [ownership, proof and rollback obligations](gates.md#proposed-review-deferral).

**Recommended:** Option A only if you accept deployment-only first lease, verified successful exit before any passing projection, joint workload pricing, separate exact publisher and run-control revisions, and independent deployment manifest authentication. No approval here implements trusted build provenance or authorizes publishing, grants, live planning, deployment, activation or merge.

| Option | One comment on #193 |
| --- | --- |
| A | `@copilot approve design 6ca46eabddc6baef0bfdf7d975611de7fcbddf2c and T072–T077 for disabled offline implementation only; explicitly defer Azure platform/identity, Terraform delivery/networking and evaluation/privacy design reviews until after implementation and merge but before first activation or any affected live operation, whichever comes first.` |
| B | Request changes or require the three reviews before implementation approval. |

## Answered Q1: Disabled design, tasks and all three review deferrals

**Answer:** [@marvinbuss chose A](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7810330656)
for `310e5a58a65199b3eec112ad156545bea9136d31`, its ownership and proof plan,
and offline T060–T071 only. All three design reviews are deferred, not waived.
The pre-merge inactivity, upgrade and rollback proof and the earlier-of-first-use
deadline below still apply. No grant, live action, activation or merge is authorized.

**Question:** Do you explicitly approve design 310e5a58a65199b3eec112ad156545bea9136d31, T060–T071 for disabled implementation and offline testing only, and deferring all three Enhanced domain design reviews until after implementation and merge but before first activation or any affected live operation, whichever comes first?

**Recommended:** Approve together only if you accept the [ownership and proof plan](gates.md#proposed-review-deferral). Otherwise request changes or require the reviews before approval.

[Review this revision](https://github.com/PerfectThymeTech/allegro/tree/310e5a58a65199b3eec112ad156545bea9136d31/specs/192-azure-synthetic-evaluation).
This one decision replaces the unanswered pass 8 request. Approval would
start offline implementation, not approve a merge, grant or live action.

| Option | One comment on #193 |
| --- | --- |
| A | `@copilot approve design 310e5a58a65199b3eec112ad156545bea9136d31 and T060–T071 for disabled offline implementation; explicitly defer Azure platform/identity, Terraform delivery/networking and evaluation/privacy design reviews until after implementation and merge, before first activation or any affected live operation, whichever comes first.` |
| B | `@copilot Q1: B` with requested changes or a requirement for prior reviews. |

A bare approval does not grant deferral. Record the explicit human decision,
scope, revision and approver in the ledger before implementation. The
[proof matrix](quickstart.md#disabled-increment-proof) is mandatory before
merge. If active effects or uncertain isolation or reversibility emerge,
stop and require prior independent reviews and renewed approval. All deferred
owners must review the resulting revision and resolve findings before even
the first affected publication, live plan, provisioning, deployment or
qualification. Separate authorization and #250/#251 holds remain. #183 stays
independent; #252 retains exact-revision live T033 before integration and merge.

### Analysis pass 9

No unresolved design findings or accepted risks. Coverage: 24 requirements,
eight criteria, 26 scenarios, 70 constrained fields and 16/16 checklist items.
The 12 open tasks cover protected preservation (T060–T063), original Start
resolution (T064–T067), handoff and inactive upgrade/rollback proof
(T068–T069), and account limits (T070–T071). No owner review or final
merge proof is claimed.

## Superseded pass 8 request

This request was not approved. Constitution v5 requires a new explicit
decision on the proposed review timing, revised design and tasks.

### Prior Q1: Revised default-off implementation

**Question:** After independent domain-owner review, do you approve [design `5e8829ac`](https://github.com/PerfectThymeTech/allegro/tree/5e8829ac8922b3b631e42fe52f8f3aafefbd4999/specs/192-azure-synthetic-evaluation) and T060–T071 for default-off implementation and offline tests only?

**Recommended:** Obtain all three independent owner reviews on this exact revision before approving. Record each reviewer's scope, decision and evidence link in the ledger.

The [Enhanced track](plan.md#constitution-check) applies to the complete
revision. No previous approval or review transfers automatically.

| Pending independent owner | Review scope |
| --- | --- |
| Azure platform/identity | Original operation binding, least privilege, cost, quarantine and named cleanup |
| Terraform delivery/networking | Frozen application-only plans, state and access continuity, account labels and DNS |
| Evaluation/privacy | Independent foundation, #252 qualification, synthetic-only inputs and reporting |

Analysis pass 8 found no unresolved artifact issues or accepted risks. The
[spec](spec.md), [plan](plan.md), [contract](contracts/evaluation.md) and
[tasks](tasks.md) cover 24 requirements, eight criteria, 25 scenarios and
70 constrained fields. All 16 checklist items pass. Of 71 tasks, 59 record
prior work and 12 remain open. T070–T071 add the [63/64 regression](quickstart.md#offline-after-implementation)
and proposed validator correction for **both** model and Language accounts.
The validator has not yet changed.

After reviews, comment `@copilot approve` on #193 with evidence for this
revision, or `@copilot Q1: B` with requested changes. Approval would start
offline implementation only. #250 and #251 remain activation holds.
No new grants, provisioning, publication, live operation or merge.

## Historical answers (prior scope and approvals superseded where revised)

### Analysis pass 7: superseded before approval

The [account-name finding](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4955301816)
requires a new review target. The following request was not approved.

#### Prior Q1: Approve the revised disabled implementation after independent owner review

**Question:** After independent domain-owner review, do you approve the revised #192 design at `13cde2c22efe9820417751e4ca59005d24e9e8f9` and tasks T060–T069 for default-off implementation and offline testing only?

Why it matters: approval starts implementation. The
[maintainer decision](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7789665595)
requested this design, not approval. The previous approval and convergence
do not cover the changed scope.

**Recommended:** Obtain and link independent Azure platform/identity, Terraform delivery/networking and evaluation/privacy owner reviews of this revision first. Then approve only the disabled work, or request changes.

| Option | Description |
| --- | --- |
| A | After the required reviews, comment `@copilot approve` on #193 with reviewer, scope, revision and decision links for each domain. Record evidence in the ledger before implementing. |
| B | Comment `@copilot Q1: B` with the changes needed. Keep approval pending while evidence or decisions are missing. |

Review the [spec](spec.md), [plan](plan.md), [tasks](tasks.md) and
[contract](contracts/evaluation.md). The proposal limits application-only
delivery to a proven no-op or exact reviewed app digest changes and matching
manifest leaves. The observer follows only one authenticated Start operation
within strict bounds, with cleanup-only recovery and durable quarantine.
#252 owns live qualification and model integration; #183 stays independent.
No production adapter assumptions, grants, workflow changes, provisioning,
publication, activation, live execution or merge. #250 and #251 remain holds.

#### Analysis coverage

| Scope | Trace | Result |
| --- | --- | --- |
| FR-001–010, SC-001/002/006/007 | T001–T016, T037–T038, T043–T045, T060–T063, T069 | Disabled isolation, proof, whole-configuration review and exact saved-plan recheck |
| FR-011–022, SC-003–006 | T017–T025, T029, T031–T059, T064–T067, T069 | One Start, original operation only, fenced claims and cleanup, no live qualification |
| FR-023/024, SC-008 | T026–T030, T068–T069 | Current handoff, historical traceability and negative dependency tests |
| 70 constrained fields | T005–T007, T021–T022, T024, T032, T062, T066–T067 | All explicit references resolve to their canonical sections |

All 24 requirements and eight criteria have task coverage; 24 acceptance
scenarios, 69 tasks (59 previously completed, ten open), 16/16 checklist
items. No unmapped tasks, unresolved design inconsistencies, duplicate
requirements, open ambiguities or accepted risks. This is artifact analysis,
not independent review, implementation completion or a live result.

### Convergence round 5: answered

#### Answered Q1: Continue the default-off fixes?

**Question:** After five passes with gaps, should we fix truncated responses (T056) and late receipt acknowledgements (T057) and run another set of convergence passes under the existing scope?

Two offline reproductions remain for [Phase 11](tasks.md#phase-11-convergence):

- **T056:** A private provider response advertised 999,999 bytes but ended after
  97 bytes of valid JSON. The smoke scorer accepted all three checks.
- **T057:** A receipt acknowledgement one second after expiry still caused
  the supervisor to report completion and exit zero. This is a local result,
  not evidence of a passing workflow.

**Recommended:** A. Fix both cases test-first without changing the approved design or authorizing live actions.

| Option | Description |
| --- | --- |
| A | Start Phase 11 and another set of passes for default-off implementation and offline tests only. |
| B | Give different direction on the remaining gaps. A scope change reopens the design gates. |

**Answer:** [@marvinbuss chose A](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7772372731).
Implement T056 and T057 and resume convergence under the existing approved
default-off scope. Offline tests only; no publication, provisioning, activation,
live evaluation or merge.

### Implementation: publication history

#### Answered Q1: History cleanup

**Question:** Has a maintainer removed the private package index URL from the PR history and verified the unchanged publication guard in a fresh full-history checkout?

**Answer:** [The maintainer confirmed cleanup and directed continuation](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7764517791)
at `86727469083f42e9ea7e06e34a743dbfe8763726`, preserving tree
`1caaf23de26d9a966722a8c3bbaf55a11357cb8c`. The unchanged publication guard
passed on files, index and history in a fresh full clone (17 branches, no tags)
and again on the cleaned implementation checkout. Resume T025 under the existing
default-off approval only. No publication, provisioning, activation, live
evaluation or merge is authorized.

### Analysis pass 6: implementation approval

No unresolved findings or accepted risks. [Spec](spec.md), [plan](plan.md)
and [32 tasks](tasks.md) at `e25a003` cover 24 requirements, eight success
criteria and 65 constrained fields. All 16 requirements checklist items pass.

#### Answered Q1: Default-off implementation

**Question:** Do you approve the revised spec, plan and tasks for building and testing the default-off #192 path in #193?

**Answer:** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7752009201)
the spec, plan and 32 tasks at `447c02c` for default-off implementation and
testing only. Independent controller review is still required before deployment.
No image publication, provisioning, activation, live evaluation or merge is
authorized. #183 T033 remains blocked.

### Analysis pass 5: answered

[Maintainer decisions](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7751694124)
on [the four findings](https://github.com/PerfectThymeTech/allegro/blob/c236f1a/specs/192-azure-synthetic-evaluation/questions.md)
replace the earlier holds and separate qualification procedure. No risk
acceptance, completed review, live result or approval is implied.

- **Q1 / U3:** Independent review of actual controller code, promotion and
  authority before deployment, not before building.
- **Q2 A / U2:** Test the pinned release, exclusive job identity, exact
  execution, one authenticated claim and verified signed receipt.
- **Q3 A / U1:** Durable revocation and local cancellation by dispatch +
  1,800 seconds; stop on identification, no late sends or late success.
- **Q4 B / U4:** Require corroborated exits and no pending work before reuse.
  Price bounded resources and review alerts and escalation before enabling.

### Analysis pass 4: evidence hold

The [maintainer answered](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7744535296)
the [four design choices on `02a9fe0`](https://github.com/PerfectThymeTech/allegro/blob/02a9fe0/specs/192-azure-synthetic-evaluation/questions.md)
with **Q1 A, Q2 A, Q3 A, Q4 A**. No new evidence, risk acceptance or
approval. Pass 5 supersedes these proof requests.

### Analysis pass 3: revised requirements

[Maintainer answers on `ed55682`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7736916261):
**Q1 A** excludes the Azure Automation relay as documented. **Q2 A** keeps
Container Apps Jobs and Azure Batch blocked under the original requirements.
[Revisions on `37181bd`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7743647847)
supersede [both evidence requests](https://github.com/PerfectThymeTech/allegro/blob/37181bd/specs/192-azure-synthetic-evaluation/questions.md):
Q1 permits joint proof and Q2 separates work and verdict expiry from confirmed
shutdown. Reassess both on one path. No risk acceptance, approval or host selection.

One concurrent run across revisions and refusal before model request 501
remain mandatory. #183 T033 stays blocked and must pass live before T046 and merge.

### Analysis pass 2: answered

[Maintainer answers on `429c7d2`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7733573817):
Q1 B (compare only), Q2 A (reject the watchdog as sole enforcement).
The [joint comparison](research.md#pass-2-joint-arm-and-cutoff-comparison)
selects neither host. These choices direct design only. Before approval, map the
selected operations, permissions and failure cases in the contract, add
test-first tasks for the Azure side of T014/T023–T024 and repeat analysis.

#### Prior Q1: Authorize and identify one run through ARM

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

#### Prior Q2: Guarantee actual termination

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
retries and refusal before model request 501 remain mandatory.

### Analysis pass 1: answered

[Maintainer answers on `bf2d2db`](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731692895):
Q1 App, Q2 Guard (assessment only), Q3 Gap. [Q4 A](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949)
stands. See [clarifications](spec.md#clarifications). No implementation
approval, guard selection or authorization to publish, provision or execute.

[Previous questions and options](https://github.com/PerfectThymeTech/allegro/blob/c02d4c81b34f4b036fcd6a40eea93c42bbb6be11/specs/192-azure-synthetic-evaluation/questions.md)
· [Application reuse and workflow gap](research.md#reuse-assessment-for-analysis-pass-1)

#### Answered: Q4 — live proof and handoff (C2, HIGH)

**Answer:** A, superseded by pass 5. #183's maintainer still records merged
references and actual deployment results. T029–T030 are not live proof.

### Clarify round 2: answered

[Round 2 answers on PR #193](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7727891449)
on `0b6bd73`: Q1 A, Q2 A, Q3 A. See the [specification](spec.md#clarifications).
The maintainer retains model selection and approval. These answers do not
authorize implementation or deployment. T033 remains blocked pending verification.

#### Prior Q1: Evidence freshness

**Question:** When should a dated evidence item become too old to use for a plan or apply? (FR-004, SC-002)

Why it matters: a record can be current when the plan is reviewed but stale
by the time the platform owner confirms it.

**Answer:** A. Recheck at plan and apply. Changes to capacity, terms or
workload assumptions require new evidence and sizing even within the window.

| Option | Description |
| --- | --- |
| A | Reject evidence older than 30 days or past its stated expiry, whichever comes first. |
| B | Require a platform-owner expiry date per item and use it instead of a fixed maximum age. |

#### Prior Q2: Reporting outside Sweden Central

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

#### Prior Q3: Runbook diagrams

**Question:** How should the runbook arrange the diagrams so readers can see at a glance who deploys, who starts the job and where private calls happen? (FR-023)

Why it matters: operators must distinguish the hosted runner's control
actions from the Azure job's private model and Language requests.

**Answer:** A. Show the deployment and private data paths first, then the
sequence from review to reporting.

| Option | Description |
| --- | --- |
| A | Start with a left-to-right GitHub → Azure control plane → private workload map showing deployment and data paths. Follow with a top-to-bottom sequence from review through start, observation and reporting. |
| B | Use two side-by-side sequences, one for deployment and one for evaluation. Align the GitHub, Azure control and private workload columns to show which actions and data cross each boundary. |

### Round 1: answered

[Original questions](https://github.com/PerfectThymeTech/allegro/blob/4d93baea0396ded5e2be84ba75a821ca43f4d876/specs/192-azure-synthetic-evaluation/questions.md)
· [Answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7719184202)
on `18b64ae`: Q1 A, Q2 C, Q3 A, Q4 A, Q5 A. See the
[specification](spec.md#clarifications). No implementation or deployment
approval was granted. T033 remains blocked.
