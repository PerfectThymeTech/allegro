# Protected evaluation: decision record

## Increment 1 decisions, 2026-12-22

[Session 2026-12-22](spec.md#session-2026-12-22) reduces this pull request to
the private evaluation services. Every section after this one is historical
research for the deferred execution design. Its code is preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/commit/97b17a90).
No tenant, registry or live service was tested for this increment.

### What `main` already provides

- The `int` app environment has the resource group, private endpoint subnet,
  the `openai`, `cognitive` and `ai_services` private DNS zones, the
  `private-endpoint` module and the Log Analytics workspace.
- The runtime model account is in `ai_services.tf`. It has no diagnostic
  setting, so none is added here.
- `validate_environment.py` only scans `app_environment` keys for secrets;
  it doesn't reject unknown keys. No validator change is needed.
- `check_environment.py` checks the approval of every private endpoint in
  `environment_manifest.private_endpoints`, so appending the two new
  endpoints is enough.
- `terraform_delivery.plan_changes` blocks every deletion unless the plan is
  a destroy plan. The only exception is the replaceable text deployment.

### Decisions

| Decision | Chosen | Rejected alternatives |
| --- | --- | --- |
| Where | New `synthetic_evaluation.tf` in `app_environment`, using the existing module and zones. | A separate root: duplicates the network, DNS and state. |
| Model | Dedicated AIServices S0 account with `gpt-6-luna` `2026-09-22` Global Standard. | A deployment on the runtime account: it shares quota and the deployment limit (FR-008). |
| Language | Separate TextAnalytics account. | The model account: Language isn't billed or rate-limited there. |
| Evidence checks | Terraform preconditions on `terraform_data.synthetic_evidence` (Q1 A). | A Python validator or a new evidence service: more code and a second source of truth. |
| Input schema | The raw object, compared with a closed schema before use. | A typed `object(...)`: Terraform silently drops unknown attributes and converts types, so a misspelled field goes unnoticed. |
| Freshness | `plantimestamp()` at plan, `timestamp()` at apply. | Plan-time only: a saved plan could be applied after the evidence expires. |
| Teardown | Remove the object; delivery accepts deleting only these addresses (Q3 A). | A retire mode (rejected by Q3 A); a destroy plan (destroys the whole environment). |
| Access | None granted. #252 adds its own identity and role assignments. | Grants in this increment: no consumer exists yet. |

### Terraform semantics relied on

- A `precondition` on a resource that every evaluation resource depends on
  fails the plan before any of them is planned.
- `timestamp()` is unknown during planning, so a precondition using it is
  evaluated when the saved plan is applied. `terraform test` can't move the
  clock between plan and apply, so a test shows that the plan accepts fresh
  evidence, and a separate offline reproduction covers the apply. On
  2026-12-22, with Terraform 1.17.2 and only `terraform_data`, a saved plan
  was refused after its evidence expired, although the evidence resource
  itself was unchanged in that plan.
- `count` and `for_each` on a null object create no instances, so the
  existing state plans no change.

## Historical execution research

Design research, 2026-12-15. No tenant, registry, deployment or live service was
tested. This is **not** platform-owner evidence. See [the contract](contracts/evaluation.md)
for the checks that precede any resource creation.

## Pass 15 assessment

Base for this assessment: [PR head `637b070a`](https://github.com/PerfectThymeTech/allegro/commit/637b070a4b77826f1f644ea8b7db8caf88a42c7f)
including `main` at `4dea47dd`. The [maintainer answer](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897123265)
selects the direction, not implementation. The [requested reassessment](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7897448995)
does not dispose of any review thread. Earlier proposals below are historical
where superseded by the [pass 15 delta](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/plan.md#pass-15-offline-delta).

| Finding | Evidence at the assessed revision | Disposition proposed for approval |
| --- | --- | --- |
| [Language units](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4981898138) / [Python](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982477721) | T073 prices CI and backlog separately but `_cost` and `synthetic_evaluation.tf` multiply calls by documents only. Pass 15 reported both validators accepting 0.44 for all four vectors. A read-only repeat of the Python cost component confirmed this. | Apply [Language pricing](https://azure.microsoft.com/en-us/pricing/details/language/) per started record **within each document**, not per request or pooled workload. Reprice and invalidate the former calculation basis. The cost owner must verify current unit rates, actual limits and approval before any affected plan. |
| [Restart](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982851556) / [non-launch](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4982851636) | T072 checks paired lease/ETag. T082 keeps attempted sends sticky and requires original ownership for definitive non-launch. `Controller.read` starts with `high_water = 0`; a permissive double can replay an older internally consistent same-fence snapshot missing a cancellation. This is not evidence of an Azure rollback. | Preserve those fixes. Require independent current-state evidence even for idle recovery. Same-slot metadata, a larger fence or a bare digest cannot rule out consistent replay. No automatic repair. |
| [Operation acknowledgement](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4995730841) | `write_operation` and direct Start acknowledge only after the write returns. `owns_start` requires the original process. Existing tests deny a lost acknowledgement and restarted claims. That is intentional; work must not resume. | Distinguish verified durable binding for cleanup from process-local permission to work. A new process cannot derive work authority from a visible host ID. Add current/stale/lost proof cases for direct and asynchronous recovery. |
| [Conflicting late execution](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4995730871) | `complete_read` quarantines a different name but the already-bound branch does not retire a matching in-flight marker. `stop_due` refuses while that marker exists. The existing conflict test checks retained identity and quarantine, not Stop delivery with the marker still present. | Cover the outstanding marker explicitly. Retire only the matching attempt; request one fenced Stop of the verified original name, never the conflicting one. A different outstanding attempt remains protected. |
| [Suite versus smoke](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4995730894) | T082 rejects inconsistent counts, fixture hashes and profiles even with matching labels. The shipped Dockerfile, `worker` and `supervisor.result` are smoke-only. The [Terraform condition](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4996683381) admits both profiles. | Only smoke can pass this worker's gates. Suite receipts from isolated doubles do not demonstrate a runnable image. #252 owns actual suite execution. |
| [Preserved reads](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4996438167) | `synthetic_plan._check_values` checks membership in `ROOT_DATA`; `preservation_digest` compares plan views, not an independent data snapshot. | A common substitution can agree with itself. Bind the exact reviewed inventory and current values before deriving the boundary, not just the allowlist or the two plan digests. |
| [Unknown members](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4996438193) | `validate_environment.scan_secrets` skips both objects; `_check` in `synthetic_evidence` reports unknown members without walking their contents. | Reject and scan recursively. Whole-object exemptions miss content; emitting unknown paths can disclose input. Use validated leaf exemptions and known parent locations. |
| [Interrupted Stop](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4996545303) | `before_stop` clears the process-local unsent set after a successful checkpoint. `http11.send_request_headers.started` in `synthetic_protocol` is not proof of transmission or its absence. | Retain durable eligibility only before handoff or with positive final non-send proof. A blanket retry after a lost response could send twice; an unconditional permanent refusal loses a provably unsent request. |

**Offline evidence, not qualification.** At the assessed head, 39 existing
focused tools cases passed (pricing baselines, original Start, acknowledgement,
non-launch, replay guards, fixture/profile checks and simulated suite verdict).
Those checks do not cover the new proof source, per-document rounding or
conflicting completion with an active marker. The revised tests remain unbuilt.

**Owner decisions still outside the delta.** Azure identity and protected
delivery owners must agree how an independent verifier observes the latest
state, authenticates it and survives interrupted writes and restores. No
production proof source, key, permission or storage service is selected.
The platform owner must confirm operation scope and response semantics
under [#250](https://github.com/PerfectThymeTech/allegro/issues/250);
delivery must establish actual preservation evidence under
[#251](https://github.com/PerfectThymeTech/allegro/issues/251). The trusted
publisher and identity owners must independently settle source-to-image
provenance, immutable OIDC subject, exact workflow SHA, token request host
and Entra audience. Keep existing refusals, publication holds and review
requirements. The evaluation/privacy owner retains [#252](https://github.com/PerfectThymeTech/allegro/issues/252)
target implementation, privacy evidence and exact-revision live T033.

**Incoming triage, rounds 37–43.** These rounds added ledger history only,
not code fixes. [Round 37](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7898121146),
[round 38](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7898632405)
and [round 43](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7901030594)
raise the same target mismatch at worker, supervisor and Terraform boundaries.
The proposed common rule is to deny a suite on the smoke target before it
can be promoted, while retaining a separate **simulated** suite contract.
It does not approve a second evaluator or a live build record.

Keep the [Language data action](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7899646718)
unchanged pending independent provider evidence and identity-owner review.
The additional offline directions cover delivery, configuration and named
cleanup, not approval of their implementation. Retiring a completed
**observation** marker cannot reset the **Stop transmission** checkpoint.
No review is dismissed by this design. Unresolved findings remain merge blockers.

## Disabled increment assessment

Preliminary comparison on 2026-12-17: `cb6f69e0` against `04be7209`.
This supports **proposing** Constitution X deferral for the pending work,
not granting it or certifying the final candidate.

| Surface | Observed or inspected | Consequence |
| --- | --- | --- |
| Configuration | `code/infra/environments` is unchanged. The only tracked stage, `int`, omits both `synthetic_evaluation` and `synthetic_controller`. | No checked-in opt-in. Inventory every stage again at the final head, including any added since this comparison. |
| Infrastructure and access | `synthetic_evaluation.tf` defaults omission to off. The job, control app, storage, endpoints, identities, federation, role definitions, assignments and alerts use empty counts/maps when off. The omitted mocked plan had zero synthetic addresses; the service output is null. The module DNS output reads existing records only. | No new effective allocation or grant in that case. A populated configuration could provision resources even while admission is frozen, so it is outside this exception. |
| Dispatch and delivery | No `.github/workflows` or `.github/actions` delta. No synthetic caller; the existing app workflow is manually dispatched. The off path skips synthetic reviews, publication lookup and maintenance. `require_activation_ready` still rejects unfreeze and new slots. | No new workflow permissions, OIDC route, automatic plan, apply or provider invocation. The existing delivery fingerprint includes Terraform sources; old plans must fail closed. |
| Publication and data | `images.yml` still publishes runtime and management on `main` and version tags or manual dispatch. Neither context includes `code/tools`; the sole backend difference is a test excluded by `.dockerignore` and not copied by its Dockerfile. Management and runtime sources are unchanged. | The normal publisher is not disabled. Its unchanged jobs are not publication of this increment. No additional artifact, synthetic package, model call, live data, telemetry or charge is authorized. |

Six credential-free synthetic Terraform runs and 19 focused off/invalid,
promotion and hold tests passed on the integrated tree. These are not proof
of the full upgrade/rollback matrix or live state. Require [final evidence](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/quickstart.md#disabled-increment-proof)
before merge. Reject a blanket waiver, flag-only evidence or relying on
absence of the synthetic workflow alone: delivery, reads, grants, automatic
build contexts and rollback can change independently.

## Consumer update, 2026-12-16

The [maintainer decision](https://github.com/PerfectThymeTech/allegro/issues/192#issuecomment-7788079552)
supersedes the consumer sequencing below. References to #183 in the original
design describe the [prior scope](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/tasks.md).
The [revised foundation](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7788079656)
does not consume AI services. [#252](https://github.com/PerfectThymeTech/allegro/issues/252)
depends on both #119 and #192 and owns live T033 and only the model portion
of T046. See the [current handoff](quickstart.md#handoff-to-252). This does
not transfer approvals or relax any qualification or activation condition.

## Review corrections, 2026-12-17

**Account label mismatch.** Reproduced [review 4955301816](https://github.com/PerfectThymeTech/allegro/pull/193#discussion_r4955301816)
offline at `4e6c5c7c`: `structure_errors` returned no errors for either
account at 63 or 64 characters. With a matching private address double,
`private_host` accepted 63 and rejected 64 for both service suffixes.
The validator permits two endpoints plus 62 interior characters, while
the private client caps the entire label at 63. Reject at configuration
validation instead of changing the client or truncating a reviewed identity.
This is pre-fix evidence, not proof of implementation or Azure acceptance.

[Review 6382370138](https://github.com/PerfectThymeTech/allegro/pull/193#pullrequestreview-6382370138)
and [maintainer direction](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7789665595)
make both offline fixes mandatory. The earlier #183 sequencing and ordering
proposals below are **superseded history**, not current instructions.

- **Start:** `synthetic_control/azure.py` currently reduces 202 to status.
  Test the protocol with an injected observer and private operation record,
  not a speculative live URL parser. A blind rejection lacks the positive
  path; listing, replay and wider authority violate the binding. The
  [missing evidence](#open-platform-evidence-asynchronous-jobs-start) remains
  a live blocker under [#250](https://github.com/PerfectThymeTech/allegro/issues/250).
- **Delivery:** `synthetic_plan.check_changes` currently rejects non-owned
  writes while enabled. The existing `container-app` module and
  `app_environment/outputs.tf` give a bounded example: change only an existing
  container's digest and its matching manifest image. A blanket app-module
  exemption could change ingress, identity or secrets. Require positive
  whole-boundary proof, including access outside the plan, with doubles only
  until [#251](https://github.com/PerfectThymeTech/allegro/issues/251) is verified.
  Real consumer grants cannot satisfy this no-access-change class.

## Design feasibility and risk

Public documentation checked 2026-12-17, **not tenant evidence**. Microsoft's
[Global Standard matrix](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability?pivots=standard#global-standard)
lists `gpt-6-luna` `2026-09-22` in Sweden Central. The
[catalogue](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
lists Chat Completions and 922,000 input / 128,000 output / 1,050,000 context
tokens. [Published Tier 1 limits](https://learn.microsoft.com/en-us/azure/foundry/openai/quotas-limits)
for this SKU are 250 RPM and 250,000 TPM. The
[offline sizing example](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/code/tools/tests/synthetic_fixtures.py)
requires 2 + 3 + 1 reserve = 6 RPM and 2 × 1,000 + 3 × 2,000 + 1,000
reserve = 9,000 TPM. Its 1,000 input / 1,000 output / 2,000 context ceiling
fits the catalogue. Including reserve, detection needs 8 RPM and PII 10 RPM,
below [S0's 300 RPM per feature](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits);
200 text elements fit the synchronous 5,120 limit. The disabled paths make
zero live calls. These numbers demonstrate the design, not actual headroom,
eligibility or #252 workload sizing. Recompute actual combined demand,
burst, unit conversion and pricing under FR-004 before provisioning.

| Threat or failure | Cost, containment and recovery |
| --- | --- |
| Forged handle, uncertain launch or late name | Deny work; bound authenticated reads and retain the occupied slot. Charge for outstanding operations and residual compute until confirmed exit. Platform owner reconciles named evidence; never retry Start or clear quarantine by timeout. |
| Stale baseline, hidden grant, swapped plan or lost lock | No apply, no grant, keep admission frozen. Delivery owner reconciles state and effective rights, then requests fresh whole-configuration and saved-plan reviews; no partial apply or automatic rollback. |
| Upgrade or rollback with a pending operation or old manifest | Reject unknown state, incompatible records and missing proof. No migration by assumption. Restore a reviewed compatible version only while frozen after positive idle and continuity checks. Recreate a refused plan under fresh approval. |
| Premature consumer enablement | Retain #250 and #251. No paid operations from tests or merge. Separate publication, provisioning, activation, live qualification and release decisions still apply. |

## Pass 4 alternative: observable controls

**Current design.** [Pass 5 answers](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7751694124)
adopt the [observable controls](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7750768140)
with Q4 B. Use public Container Apps API `2026-07-01` documentation to
design automated tests, not to claim tenant behavior. No separate platform
certification at any stage. Earlier comparisons below explain alternatives,
not additional requirements. See the [implementation boundary](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/plan.md#implementation-and-deployment-boundaries)
and [contract](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#run-control).

Keep the same path: standard hosted `main` workflow → authenticated HTTPS
controller → ARM → private manual job. Only the synthetic entry point uses
the private model and Language endpoints. Keep existing Terraform delivery,
no PR authority, no boot evaluation, one slot across revisions, no automatic
retries, and no application stores. Keep underlying evidence and logs in
Sweden Central, sample content out of logs and only FR-021 fields on GitHub.

### U3 — Who can launch

Require a **second authorized user**, independent of the change author, to
review the controller source, build provenance, pinned digest, effective
permissions (including inherited access), external exposure and cost before
separate promotion for deployment. This outstanding review targets real
artifacts and does not block building them. Verify the trusted workflow, tenant, caller,
audience, approval, run/attempt and exact promoted SHA/digest at the fixed
route. Deny additional inputs, other principals and cross-route credentials.

Capture the outbound request in contract tests: exactly one bodyless
[Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01)
to the pinned job, only after atomic reservation. Verify scoped read and
named stop, no job writes, secrets, stop-all or direct runner Start.
**Residual:** Start permits replacement containers and init containers.
RBAC does not enforce an empty body. A compromised controller could run
other code with the job identity before any retrospective check. This is
why deployment checks require independent promotion and exclusive launch authority.

### U2 — What a receipt establishes

1. Verify review, build provenance and registry manifest by immutable digest.
   Compare the pinned deployment and the [exact execution GET](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/job-execution/job-execution?view=rest-resource-manager-containerapps-2026-07-01)
   with that release before work. Bind the returned ARM ID once to the
   dispatch, nonce and fence. Resolve a 202 only through its own operation;
   never guess from the newest execution or resubmit. Missing or mismatched
   template, digest, command, environment or container set means no claim.
2. Under the alternative, verify the dedicated managed identity, issue a
   fresh challenge for that ID, and atomically accept one proof of possession
   for a process key. Bind the signed receipt to that challenge, fence,
   execution, release, fixture, model and expected checks/counts. Reject
   competing claims, replay, false signatures, partial results and stale
   references. Require the workflow's matching confirmation before expiry.
3. **Residual:** `properties.template.containers[].image` describes the
   configured image. Neither it nor an exit code measures loaded bytes.
   Identity authenticates a principal, not the individual replica. Signatures
   prove continuity with the first claimant, not that it was the right one.
   Another holder of the identity could win first and sign a plausible result.

Q2 A relies on Azure executing the pinned template and the job identity
not being shared. Test identity assignment, wrong-first-claim rejection,
exact correlation and signatures. Reject drift or reuse, not absence of
measured-instance attestation. These checks cannot detect every compromise
of a trusted principal.

### U1 — What stops at expiry

Keep `D = original run dispatch UTC + 1,800 s` including approval, queue,
pull and startup. Both controller and supervisor enforce the original
deadline without a runner heartbeat. Reject unsafe clocks, expired starts
and insufficient remaining budget. Use conservative monotonic timers,
an early cutoff for new calls, bounded waits and a separate supervisor for
hung scoring. Configure a finite [replica timeout](https://learn.microsoft.com/en-us/azure/container-apps/jobs#job-settings)
as backup only: it is relative to the replica, not dispatch.

At the sole provider boundary reserve each ordinal atomically, refuse 501
before send and never refund uncertain sends. Recheck the fence, cancellation
and time at the last send point, including after waits. Reject expired
reservations. On cancellation or expiry revoke admission, abort outstanding
I/O, stop scoring and request named termination. No new sends, accepted
results or late passes at or after `D`. Without timely joint confirmation
the run fails permanently, even if the runner vanished or the write arrives
late. Test delayed launch, clock skew, paused sends, in-flight calls, hung
scoring, lost runner and confirmation racing expiry.

**Residual:** aborting a wait cannot recall accepted provider work or its
bill. A pause after the final check, a stalled supervisor or an unresolved
Start can delay a transmission, work cessation or named stop. A timeout
verdict cannot prove otherwise. Q3 A embeds expiry in the durable reservation
before launch. Test local cancellation and rechecking on resume at final
write. Request named stop on expiry or first identification if later. Track
remote operations without a provider SLA. Any post-expiry model request remains a
failure, not an allowed grace period.

### U4 — When to reuse the slot

For cancellation or timeout use [Stop Execution](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/stop-execution?view=rest-resource-manager-containerapps-2026-07-01)
only for the stored name. Neither 200 nor 202 releases the slot. For every
outcome reconcile the exact GET: require consistent terminal state
(`Succeeded`, `Failed` or `Stopped`), end time, expected replica/container
exits and no outstanding launch or work. Terminal does not mean passed.
Missing, contradictory, unknown or nonterminal evidence, including 404,
keeps all revisions, promotion and teardown blocked. On ambiguous launch
the platform owner must prove non-launch or reconcile the exact execution;
never infer exit from silence, lease expiry or elapsed time.

Set manual trigger, parallelism and completion count one, retry limit zero,
finite timeout and reviewed CPU/memory limits. Reject replacement claims
and disable dispatch, suite and provider retries. Monitor runtime, outstanding
calls and [resource charges](https://learn.microsoft.com/en-us/azure/container-apps/billing)
against owner-set thresholds; alert on uncertainty and keep monitoring
during quarantine. Test late starts, delayed shutdown after success and
failure, inconsistent exit data and alert escalation.

**Residual:** terminal metadata is not an exhaustive process history or
provider drain certificate. Fixed resources bound a rate, not total spend
under uncertain cleanup. Q4 B uses [priced exposure](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/data-model.md#capacity-and-cost)
and owner-reviewed limits, alerts and escalation before enabling. Reconcile
outstanding reservations separately from the named exit; uncertainty about
either prevents slot reuse.

### Constitutional assessment

The [constitution](../../.specify/memory/constitution.md) does not prescribe
measured boot, a provider kill SLA or a particular Azure exit signal.
No amendment is needed for the default-off design. Principle II still
blocks adoption without authenticated, least-privilege isolation; a known
alternate launcher or indistinguishable unauthorized claimant cannot be
waived as a documentation gap. VII requires owned alerts, not a claim that
monitoring enforces a cap. VIII retains reviewed Terraform delivery. IX–XI
forbid substituting weaker tests for current requirements or accepting HIGH
findings: revise affected artifacts through human gates first, then reassess.
XIII–XV retain separate workflow review, independent reviewers and supply
chain checks. Under XVIII, deployment checks and smoke cannot replace #183's
live privacy and quality suite. T033 remains blocked pending the
[handoff](quickstart.md#handoff-to-252) and must pass before model integration and merge.

## Revised pass 3: joint proof and work cutoff

**Historical comparison; pass 5 sets the acceptance criteria above.** [The maintainer](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7743647847)
removed two conditions: ARM need not authenticate a suite result by itself,
and proof of shutdown may follow the deadline. Neither change authorizes a
host. Assess one manual Container Apps Job running the isolated entry point,
with one trusted regional control app for both admission and verification.
This reuses the VNet environment and gives [named ARM operations](#execution-boundaries)
without a Batch pool or recovery retries by design. A standing app lacks
per-execution stop. Direct Jobs Start still accepts overrides; the documented
Automation relay still exposes excess inputs and output. Neither is proposed.

| Boundary | Documented capability | Configuration and test implications |
| --- | --- | --- |
| Hosted workflow → control app | [External HTTPS ingress](https://learn.microsoft.com/en-us/azure/container-apps/ingress-overview) is possible with [current int settings](../../code/infra/environments/int/int.tfvars.json). [Entra token validation](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation) identifies the API audience, tenant and calling principal. | New externally reachable **control only** surface, not a deployment or data endpoint. Review exposure, authorization, rate limits and redaction. Block if inaccessible; never enable broader environment access. |
| Controller → ARM | Bodyless Start, exact execution GET and named Stop Execution as below. | Controller code, not RBAC, forbids a body. Its identity could otherwise start arbitrary images with evaluator rights. Protect its release and exclude all other launchers. Neither an unresolved 202 nor a list of recent runs establishes identity. |
| Job → controller | [Managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity) authenticates a principal. [Same-environment FQDN routing](https://learn.microsoft.com/en-us/azure/container-apps/connect-apps) documents local app traffic. | Bind the dedicated principal and claim to the exact run. Verify routing and authorization; never trust a name alone. |
| Controller → state | Strongly consistent [Blob conditional writes](https://learn.microsoft.com/en-us/azure/storage/blobs/concurrency-manage) serialize a versioned record. | An ETag conflict rejects a stale update. It does not atomically start a job, enforce a clock predicate, or retract a provider transmission. Never replay uncertain writes or starts. |

**Grant evidence.** [GitHub OIDC](https://docs.github.com/en/actions/reference/security/oidc)
supports custom audiences, workflow SHA, environment, repository ID, run ID
and attempt. The [run and approval APIs](https://docs.github.com/en/rest/actions/workflow-runs)
provide `created_at` and review history respectively. The JWT does not
attest the target SHA, dispatch time or approver, and approval history does
not sign a digest. Therefore trust the protected main job to check those
facts and bind them to a separate audience hash **after** approval. Reject
reruns, bypass and any change from the displayed tuple. Qualify audience
encoding, discovery keys, clock precision and immutable workflow pinning;
never substitute token issue time or job start for request time.

**Work cutoff versus cleanup.** Use the [contract](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#work-cutoff-and-cleanup)
on that same path. Refuse admission unless the remaining budget covers
the suite, clock uncertainty, final verification and stopping **work**.
Do not reserve time for observing process disappearance. A replica timeout
is relative, not tied to the original request. Even [Python cancellation](https://docs.python.org/3/library/asyncio-task.html#asyncio.wait_for)
can exceed a timeout. A paused sender can resume between the last budget
check and transmission; a hung scorer can outlive a timer. Local abort does
not prove an accepted provider operation ended. Neither polling nor a
watchdog proves timely cessation or stop issuance under these conditions.
No verified bound here: do not enable based on a fail-closed report alone.

Separately, named stop can return 202. Exact GET exposes `endTime` and
`detailedStatus.replicas[].containers[]` status and exit codes, not a
guarantee of completeness. Use the corroborated exit and pending-work checks above.
Missing evidence keeps the slot closed, even indefinitely. Include residual
compute and outstanding service charges in [sizing](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/data-model.md#capacity-and-cost).
The earlier comparisons below preserve the reasons for rejection under their
original assumptions; their ARM-only proof and shutdown-by-deadline tests
are **historical**, not current acceptance criteria.

## Pass 2: joint ARM and cutoff comparison

[Q1 B and Q2 A](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7733573817)
request a comparison, **not a host selection**. Neither path below qualifies.
The [standing app](#can-a-synthetic-container-app-replace-a-job) fails the
first screen: adding a per-request ARM interface would fix neither its lack
of a host timer nor loss of the supervisor. **Reject the watchdog as sole
enforcement.** Keep the synthetic entry point, not that lifecycle. Compare
the smallest change with a platform timer in the existing Container Apps
environment against a Batch job with a job-wide timer. Neither timer is
evidence of confirmed termination by the original deadline.

### Smallest ARM bridge examined

Direct execution is smaller but insufficient: Container Apps Start permits
template replacement, Batch task submission isn't ARM, and the [other ARM
triggers](#5-arm-correlation-assessment) don't establish an application
receipt. Compare **one fixed Azure Automation runbook** as both request and
result adapter, not evaluator or timer. This avoids a custom ARM provider
and a second orchestration service. On the original app it could deliver a
claim to the private listener and collect its receipt, but could only request
an asynchronous app stop. The comparison therefore requires a host timer
in addition to this bridge.

| Documented ARM operation (Automation `2024-10-23`) | Proposed use and limit |
| --- | --- |
| [Create](https://learn.microsoft.com/en-us/rest/api/automation/job/create?view=rest-automation-2024-10-23) `PUT …/jobs/{request}` | Preallocate an opaque request name. Bind the returned job ID, not just the HTTP request ID. The body allows runbook, worker group and parameters: **not** a fixed-function grant. |
| [Get](https://learn.microsoft.com/en-us/rest/api/automation/job/get?view=rest-automation-2024-10-23) and [Get Output](https://learn.microsoft.com/en-us/rest/api/automation/job/get-output?view=rest-automation-2024-10-23) `GET …/jobs/{request}` and `/output` | Entra-authenticated ARM reads identify the relay job and its output, not the evaluator. Get can include parameters and exceptions; output is an arbitrary string, not a typed verdict. Require a trusted projection before anything leaves Azure. |
| [Stop](https://learn.microsoft.com/en-us/rest/api/automation/job/stop?view=rest-automation-2024-10-23) `POST …/jobs/{request}/stop` | Stops the **runbook**, not its downstream work. Instead require an authenticated cancel-only invocation of the same fixed adapter for the original reference, revocation and host stop below. Never infer child death from relay state. |

For private control state, budget one dedicated account, one extension-based
[Hybrid Runbook Worker](https://learn.microsoft.com/en-us/azure/automation/automation-hybrid-runbook-worker)
on an isolated regional Azure VM and a private claim/receipt endpoint there.
This is Azure compute, **not a GitHub runner**. A cloud sandbox alone has
no demonstrated path here to private state. Include VM patching, worker
polling and outages, [run minutes](https://learn.microsoft.com/en-us/azure/automation/overview),
private DNS, storage, telemetry and retention. Confirm Sweden Central support
and placement of job history, streams and logs before considering either.

Test whether the protected `int-evaluation` principal can be limited to Automation
[`jobs/write`, `jobs/read`, `jobs/output/read`](https://learn.microsoft.com/en-us/azure/automation/automation-role-based-access-control)
on an otherwise empty, single-runbook account, not Operator, streams,
resume, host control or infrastructure writes. Even these job permissions
are **not established as conforming**: account-wide reads, caller-controlled
`runOn` and stored inputs/errors are wider than the [run contract](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#run-control).
Require proof of request isolation, a single allowed worker identity and
summary-only access, or reject the bridge. Filtering after download is too
late. No direct provider, application or control-store access from GitHub.

### What the bridge would have to prove

1. **Grant.** Only the reviewed protected main workflow after approval could
   issue a verifiable, audience-bound statement over request name, dispatch
   and attempt, original UTC request time, expiry and [promoted release](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/data-model.md#reviewed-revision)
   including SHA, digest, fixture and evidence fingerprint. Pass an opaque
   reference, never credentials. [Workflow approval history](https://docs.github.com/en/rest/actions/workflow-runs#get-the-review-history-for-a-workflow-run)
   identifies a run and environment, not that statement. Neither job API
   verifies it. One possibility is to attest the hash of the canonical grant
   from that workflow and [verify its bundle](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline)
   in Azure against pinned issuer, repository ID and trusted workflow revision.
   Signing permissions, publication visibility, fresh review checks, trusted
   time and secure retrieval by reference need separate proof. A build
   attestation alone is reusable and cannot authorize a run. No execution
   parameters, commands or endpoints from the caller.
2. **Consume once.** The relay alone would conditionally update one private
   regional [record](https://learn.microsoft.com/en-us/azure/storage/blobs/concurrency-manage)
   across hosts and revisions. Atomically consume the nonce and reserve the
   slot before a single submission. Reject overlaps even if delivered later;
   retain replay and cancellation markers. An [interrupted runbook can restart](https://learn.microsoft.com/en-us/azure/automation/automation-runbook-execution):
   never resubmit, resume or retry evaluation. An ambiguous write or launch
   locks the slot for reconciliation. Neither an expired lease nor lost
   observation releases it.
3. **Claim and receipt.** Boot only the idle entry point. It must authenticate
   privately with its isolated managed identity and claim the exact host ID
   and current fence once, after independent template and deadline checks.
   Runtime names below are selectors, **not identity proofs**. Require proof
   that another process sharing that identity cannot claim or forge the
   result. Reserve model sends atomically before transmission, refuse 501,
   never refund uncertain sends and disable automatic retries at every layer.
   No suite on restart or replacement. Only the evaluator uses private model
   and Language endpoints; no application stores.
4. **Verify.** Join request → relay job ID → host ID → single claim →
   authenticated [complete result](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#result-v1) and
   independent host exit evidence. Match release, checks and counts before
   projecting only FR-021 fields for that reference via ARM. No logs, raw
   output, generic success or “latest” lookup. Serialize cancellation with
   admission and completion; persist revocation even before launch. Missing,
   late, duplicate or conflicting evidence, cancellation or observation loss
   fails permanently. Quarantine until all work is confirmed gone.

### Execution boundaries

| Decision | A — Container Apps manual Job, existing environment | B — Azure Batch, one job and one container task |
| --- | --- | --- |
| Start and bind | Relay only: [ARM Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01) once, bodyless, against the Terraform-pinned template. Require the returned execution name/ID; a 202 needs a uniquely resolved operation result or no claim. | Relay only: [create an empty job](https://learn.microsoft.com/en-us/rest/api/batchservice/jobs/create-job?view=rest-batchservice-2025-06-01) with a unique ID, verify its clock and constraints, then [create one task](https://learn.microsoft.com/en-us/rest/api/batchservice/tasks/create-task?view=rest-batchservice-2025-06-01) from the locked manifest. These are **Batch data-plane** operations, not ARM. No manager, preparation or release tasks. |
| Correlate and cancel | Match [execution name](https://learn.microsoft.com/en-us/azure/container-apps/environment-variables#jobs) to [exact GET](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/job-execution/job-execution?view=rest-resource-manager-containerapps-2026-07-01), template, one replica, exit code and end time. [Stop Execution](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/stop-execution?view=rest-resource-manager-containerapps-2026-07-01) by name can return 202; verify, never stop “latest”. | Match [runtime IDs](https://learn.microsoft.com/en-us/azure/batch/batch-compute-node-environment-variables) to [job](https://learn.microsoft.com/en-us/rest/api/batchservice/jobs/get-job?view=rest-batchservice-2025-06-01) and [task](https://learn.microsoft.com/en-us/rest/api/batchservice/tasks/get-task?view=rest-batchservice-2025-06-01) GET, execution info, exit and end time. [Terminate Job](https://learn.microsoft.com/en-us/rest/api/batchservice/jobs/terminate-job?view=rest-batchservice-2025-06-01) prevents further scheduling. Never use forced completion as proof: nodes may not have processed termination. |
| Additional trust | Scope relay to one job's [read, start, execution read and named stop](https://learn.microsoft.com/en-us/azure/container-apps/jobs#permissions). Start still permits arbitrary replacement and use of its identity. The fixed relay and its maintainers become trusted code, not an RBAC guarantee of bodyless start. | Relay needs [Entra job data actions](https://learn.microsoft.com/en-us/azure/batch/batch-role-based-access-control) for creation, read and termination in a dedicated account, no keys or pool administration. Task submission can choose code on nodes with the pool identity. Isolate the pool; neither this nor A proves immutable launch by permissions alone. |
| Host limit and retries | [Replica timeout](https://learn.microsoft.com/en-us/azure/container-apps/jobs#job-settings), retry limit 0, parallelism and completion count 1. Maximum wait for a replica, not a documented absolute kill-and-confirm bound for every descendant or pending launch. | [Job wall clock](https://learn.microsoft.com/en-us/dotnet/api/azure.compute.batch.batchjobconstraints.maxwallclocktime?view=azure-dotnet) runs from job creation through task queueing and terminates running tasks on expiry. Task timeout alone starts too late. [Node recovery can retry even at zero](https://learn.microsoft.com/en-us/python/api/azure-batch/azure.batch.models.batchtask?view=azure-python). Refusing a second claim limits damage, not proof of zero retries. |
| Incremental cost and operations | Reuse VNet environment and monitoring; [replica CPU and memory time](https://learn.microsoft.com/en-us/azure/container-apps/billing), no extra evaluator pool. Less infrastructure, but unresolved asynchronous start and stop. | Add [container-capable pool](https://learn.microsoft.com/en-us/azure/batch/batch-docker-container-workloads), [subnet](https://learn.microsoft.com/en-us/azure/batch/batch-virtual-network), [private endpoints](https://learn.microsoft.com/en-us/azure/batch/private-connectivity), quotas, node maintenance and cleanup. [VM, disk and network costs](https://learn.microsoft.com/en-us/azure/batch/plan-to-manage-costs) include idle capacity; cold allocation consumes deadline. |

**Historical finding:** neither met the former requirement for confirmed
termination by the deadline. See the [reassessment](#revised-pass-3-joint-proof-and-work-cutoff)
for why a replica timer still cannot establish the work cutoff.

Keep the [fixed constraints](#reuse-assessment-for-analysis-pass-1).
Independent smoke cannot replace #183's reviewed live T033 before T046
and merge.

## Reuse assessment for analysis pass 1

[Pass 1 decisions](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731692895):
design the synthetic app first, assess a guard only where native enforcement
falls short and identify the workflow gap. Pass 5 selects the job and
controller for design, not deployment.

**Fixed for every option:** standard GitHub-hosted runners, protected main
dispatch and `int-evaluation` OIDC approval, existing `app_environment` ARM
delivery in `int`, and a synthetic-only identity with private access from
Azure. Keep the dedicated Sweden Central `GlobalStandard` `gpt-6-luna`
`2026-09-22` deployment with automatic upgrades off and independent English
Language detection and PII. Only inference may process globally. Keep
workload, underlying results and logs regional; no sample content in logs
or reports. FR-004/005 and #119 FR-023 apply **before any provisioning**,
including an isolated app trial. FR-011–014 limit authority to the synthetic
path, not the full evaluation service.

### What can run without T046?

**Reuse the evaluation application’s transformation, not its running API.**
An isolated build of the application with a fixed synthetic entry point is
feasible at the code boundary. Running the normal service unchanged is not.
At [#183 `177b4eed`](https://github.com/PerfectThymeTech/allegro/tree/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation):

- [API startup](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/api.py#L32-L56)
  constructs a store, verifier and maintenance loop.
  [Enrichment](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/maintenance.py#L104-L115)
  returns immediately with real-data processing disabled. Do **not** enable
  it or grant store, signing, audit, Blob, Cosmos or application credentials.
  A cloned service with disposable stores would still need extra infrastructure
  and would not supply a bounded suite invocation.
- T028 already supplies [versioned cases](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/tests/evaluation/v1.json).
  T031's [Deidentifier and AzureProviders](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/src/evaluation/deidentification.py#L38-L220)
  accept an in-memory case, clock, token counter, retention bound, deployment
  and credential-backed provider. Use the real prompt, serialization, local
  rules and independent Language checks. Supply verified token accounting,
  managed identity and a bounded provider wrapper. Keep provider lifetime
  checks separate from the run deadline. Fail on unexpected `unverified`
  fields or provider errors even when the call returns normally.
- #183 still needs its live scoring entry point and image target. Package
  the locked [evaluation project](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/code/evaluation/pyproject.toml)
  and reviewed fixtures only, not an alternate implementation in `code/tools`.
  Exercise the same scorer offline and live; ordinary pytest retains its
  socket ban. No API ingress, production inputs, background loops or caller
  data. #192’s separately reviewed smoke remains independently deployable
  without any #183 code; it tests the same launch contract, not suite quality.

### Smallest proposed ordering change

There is a cycle **only if** T033 is made to depend on the whole application
deployment. The [approved dependencies](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/tasks.md#L107-L128)
already let T042–T044 start once the service shape is fixed. Keep the
T033 → T046 edge. Change the prerequisite wording and separate packaging
from full deployment, not the live gate. Arrows below are dependencies,
not changes to #183.

```mermaid
flowchart LR
    A["#193 implements #192 default-off"] --> Q["Authorized deployment and smoke after merge"]
    B["#183 T028 fixtures + T031 transformation"] --> C["T044 synthetic image target and scans"]
    Q --> H["#183 verifies handoff"]
    H --> S["T033 author suite, review and bind image"]
    C --> S
    S --> L["T033 mandatory private live run"]
    L --> D["T046 full application"]
    E["T042–T045 complete"] --> D
    D --> F["T048 and final revision checks"]
```

| Owner and point | Proposed delta and proof |
| --- | --- |
| #192, before #183 uses it | Keep the existing `int` root, hosted plan/apply and ARM deployment including the dedicated model. Qualify the synthetic host and controls independently with smoke. T046 consumes #192 outputs, never duplicates accounts. |
| #183 maintainer, only after its own review and reapproval | Replace the VNet-runner wording in the plan, dependencies and open question with protected Azure execution. Bring forward only the synthetic target, dependency/image checks and scan slice of T044 after T031; keep the normal service image checks in T044. No change to T042, application-specific T043 tests, T045 or full T046. |
| Platform owner then #183 maintainer | After prerequisite merge and authorization use [ordinary delivery](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/quickstart.md#protected-deployment-and-operation). Record merged references and actual results in #183 before unblocking work on T033. This permits neither ticking T033 nor skipping its suite. |
| #183, within T033 | Author `test_release.py` and scorer **before** selecting the target. Freeze and review the resulting head including the test, build and bind it, then run the real suite on that unmerged revision. Keep T033 open until verified; do not silently continue dependent US4/US6 on doubles. |
| #183, after T033 | Keep T046 dependent on T033 and T042–T045. Leave application storage, signing, internal API, purge, app grants and T048 operational checks later. Recheck the exact final head before merge; new commits, including task edits, invalidate prior revision approval. Record final proof outside the tested tree on the PR to avoid changing its SHA again. |

**Offline is preparation only.** Test fixture expansion, scoring and negative
controls, expiry/deletion with a moved clock, malformed/partial responses,
budget and cancellation races, provenance, denied inputs, mocked Terraform
composition and redaction. These cannot show usable quota, actual network
denial, hosted access, execution termination, live privacy or fidelity.
Keep [FR-033](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/spec.md#L817-L829)
and [SC-014](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/spec.md#L907-L914):
run every reviewed case including injections and maximum inputs; no retained
identifiers, no missing checks or regressions, all designated safe fields,
correct outcomes and faithful summaries. Dropping everything fails. Record
content-free results on #183. No automatic fallback or switch.

**Timing:** post-merge deployment means after the **prerequisite** merges,
not after #183 merges. Retain T033 as mandatory pre-merge proof and the
release gate for the first and each changed prompt/model. A main-only
candidate build or testing only after T046 would change approved sequencing;
deferring past #183 merge would also change pre-merge policy. Neither is
proposed as a default. Both require explicit maintainer review and reopened
#183 gates; release without live proof is never an option.

### Can a synthetic Container App replace a job?

The [app start operation](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps/start?view=rest-resource-manager-containerapps-2026-07-01)
has no replacement template parameter, unlike Jobs Start. But it returns
app state or an acknowledgement, **not** a one-shot execution or result.
[Apps restart](https://learn.microsoft.com/en-us/azure/container-apps/jobs#compare-container-apps-and-jobs)
and [replica limits are per revision](https://learn.microsoft.com/en-us/azure/container-apps/scale-app#scale-definition).
Starting work on container boot could run on deployment, restart or scale-out.
An internal HTTP route alone is unreachable from the hosted runner; ARM
does not proxy it. A bare app start therefore fails FR-016/019/020.

Before selecting compute, require proof of these properties for **both**
smoke and suite:

1. **Only approved work.** Use the [trusted handoff](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#dispatch-and-publication)
   for the exact reviewed head, separate unprivileged build and trusted
   publisher. Bind the verified digest, fixture, fixed entry point, deployment
   version and evidence to the protected run approval. Recheck the current
   head, effective review and deployed template immediately before admission.
   A changed tuple requires fresh review and promotion. No candidate scripts
   in privileged jobs, PR Azure rights, direct template writes, arbitrary
   command, environment or input. A boot without authorization does no work.
2. **One attempt.** An app needs a durable, atomic, single-use admission
   record across revisions, not a process lock. In a regional synthetic-only
   control boundary, bind the approval to a unique request, fixed tuple and
   absolute expiry. Atomically claim the single slot before any provider
   request. Reject concurrent, replayed, queued or stale requests. Never
   resume on restart or automatically retry a run, provider call or ambiguous
   start. Reserve each model call before transmission; allow 500, fail before
   sending 501. Include SDK retries in the prohibition. Fence old workers and
   block new starts until termination is confirmed, even after lease expiry.
3. **Request to verdict.** Queueing, image pull, startup, calls and verification
   share the original 1,800 seconds. Stop work and request termination
   independently of GitHub. Confirm shutdown separately before reuse.
4. **Proof and cancellation.** A trusted regional verifier must correlate
   one complete result to that request and tuple and require confirmed timely
   completion. Expose only the FR-021 summary via protected observation.
   Cancel invalidates the request, stops work and cannot be reversed by late
   success. Unknown state, disconnect, missing result or mismatch cannot pass.
   No workspace or application data access. A new control store, broader
   identity scope or non-ARM control channel would require explicit design
   review under FR-011/012/014, not an implicit addition.

**Conclusion:** reuse the application code, not the app lifecycle as a
run protocol. Assess the missing guarantees below. Do not substitute a job.

### Are shared workflow edits unavoidable?

**Not for deployment or offline testing.** The existing
[application caller](../../.github/workflows/terraform-app-environment.yml)
and [delivery workflow](../../.github/workflows/terraform-deploy.yml#L40-L55)
can deploy reviewed main configuration by ARM; validators and ordinary
tests can run through existing scripts. Keep `int` apply separate from run
approval. Applying a digest must never itself start evaluation.

**For the current in-repository execution contract, yes, unless a conforming
trusted caller already exists elsewhere.** [Images](../../.github/workflows/images.yml#L17-L32)
builds runtime/management in the publishing job, not an independently
reviewed unmerged evaluation SHA. Terraform has deployment credentials,
no target-SHA dispatch or separate `int-evaluation` job. [Release review](../../.github/workflows/release.yml)
is a read-only preflight. A script cannot narrow the enclosing job's token
or add a reviewer environment. Existing PR CI must remain unprivileged.

The [gap](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#dispatch-and-publication) is limited to
manual dispatch on trusted main, isolated reviewed builds, separate
publication and protected run/observation. A thin dispatch-only path with
separate permissions could extend `images.yml` without changing push/tag
publication, or live in its own file. Either `.github/` edit needs its own
Principle XIII review. No issue or workflow is created here. Do not move
execution into apply, use a workstation or postpone T033 until #183 merges.

## 1. Reuse the deployed `int` foundation, not the runtime deployment

**Decision.** Add an optional service file to the existing
[root](../../code/infra/terraform/app_environment/main.tf). Use its application
group, bootstrap state, private endpoint subnet, DNS zones, Container Apps
environment, regional workspace and action group. The
[endpoint module](../../code/infra/terraform/modules/private-endpoint/outputs.tf)
also exposes the expected private address for probes. Use the
[model pattern](../../code/infra/terraform/modules/model-access/main.tf), not a
second invocation of that module: it mandates a live deployment and runtime
role. A separate root would duplicate state, identity and delivery machinery.
No change to the shared NSG, public app setting, app secrets or runtime quotas.
The [network](../../code/infra/terraform/modules/network/main.tf) does **not**
provide outbound isolation. Private endpoints protect service ingress; separate
identities, no store grants and reviewed code are essential.

**Evidence boundary.** [#119 at 177b4eed](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/research.md#evidence-by-decision-point)
distinguishes availability from usable [quota](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota),
[Language limits](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits)
and [provider handling](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy).
Only inference can be global. Neither private routing nor stateless requests
prove retention or monitoring terms. Do not inherit #119's illustrative throughput
or assume a catalogue entry supplies capacity. Recompute both workloads together
from the [sizing inputs](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/data-model.md#capacity-and-cost); never auto-select Sol.

## 2. Hosted delivery is not ARM-only

**Decision.** Preserve the existing [caller](../../.github/workflows/terraform-app-environment.yml)
and [reusable workflow](../../.github/workflows/terraform-deploy.yml). Keep
`TF_RUNNER_LABELS` unset or at the current hosted default. No runner-side
model, Language, vault or private DNS connectivity is required. Do not infer
live reachability from a mock test. Collect the following proof on the actual
hosted runner only in separately authorized protected operations.

| Dependency | Basis and required verification |
| --- | --- |
| GitHub API, OIDC issuer, Entra | Verify current repository/owner IDs, branch and reviewer protections, latest reviews, workflow identity and token exchange. Derive the subject from the actual repository, not an old owner in a runbook. |
| Azure Blob over TLS | [State and plans](../../docs/runbooks/terraform-state.md) use authenticated network-reachable Blob, not ARM. Prove backend init, bootstrap read, lock/release, private `tfplans` write/read and exact hash before apply. Never publish bytes, use keys or open additional endpoints. |
| Tooling and images | Verify pinned setup, provider downloads against locks, base pulls, Trivy and its database, immutable Actions artifact transfer, GHCR push, manifest digest and anonymous pull by digest. Require Azure pull separately. |
| Existing app checks | [Delivery](../../code/tools/scripts/terraform_delivery.py) deploys existing secrets via [ARM](../../code/infra/terraform/modules/key-vault-secret/main.tf). Preserve deployment-only secret injection, Graph checks and [conditional functional journey](../../code/tools/scripts/check_environment.py) against configured app origins, including WebSocket access. These are not evaluation probes. Failure blocks delivery; never loosen app access. |
| Proposed control HTTPS | Prove fixed origin, TLS, Entra API audience and separate GitHub grant on hosted `run`; deny other principals and bypass. Verify deployment freeze separately. No direct runner access to private state, evaluator, model or Language. |

Keep the evidence in the existing variable slice: [environment validation](../../code/tools/scripts/validate_environment.py)
rejects extra files. A Terraform precondition alone cannot repeat a clock check
on a saved plan. Revalidate immediately before apply in the delivery helper.
Its existing one-day manifest lifetime, hash and run binding remain stricter
independent checks. Removing an enabled object is **not** teardown: normal
deletes are blocked. Use an explicit reviewed, delete-only retirement transition.

## 3. Separate preparation, promotion and execution

**Decision.** Follow [image publication](../../.github/workflows/images.yml)
for registry, scanning and anonymous pulls, but not its combined build/push job.
It covers runtime and management and is not a review gate for an unmerged SHA.
Use an unprivileged build and a fresh publisher that never runs the candidate.
Require explicit authorization to publish the synthetic-only image publicly.
Do not publish private source or fixtures; block if the package cannot be
distributed this way. No registry password in the app. Neither a tag, an image
label nor a PR-supplied artifact proves origin.

Promote each verified digest by reviewing the non-sensitive binding in a
**later** main revision and applying the saved plan. This costs one review
cycle per promotion but avoids self-referential SHAs, mutable tags, Terraform
drift and passing a new image at start. The target can still be an unmerged
PR head. The trusted control revision and evaluated source are distinct.

## 4. Native termination assessment

**Finding, not a service guarantee:** the documented Container Apps lifecycle
does not establish a hard bound from the original request. [Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps/start?view=rest-resource-manager-containerapps-2026-07-01)
and [Stop](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps/stop?view=rest-resource-manager-containerapps-2026-07-01)
can return 202 while work is pending. Neither supplies a deadline parameter
or maximum queue, placement, image pull or stop propagation time.
[Shutdown](https://learn.microsoft.com/en-us/azure/container-apps/application-lifecycle-management#shutdown)
describes SIGKILL after 30 seconds **from SIGTERM**, not from the ARM request.
An app-local timer cannot cover time before boot or a hung supervisor.
Scaling to one, GitHub cancellation, an HTTP timeout or an expired lease
does not terminate a process. [Jobs Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01)
also accepts replacement containers; a replica timeout does not remedy either gap.

### Minimum guard for review only

Compare an in-process watchdog (no new identity, but shares the failure)
with **one independent regional watchdog** and one durable control record
per environment. The latter is the smallest candidate here that can act
after loss of both GitHub and the evaluator supervisor. Its functions,
authority, fencing and proof are specified in the [run contract](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/contracts/evaluation.md#run-control).
It could share the VNet-integrated environment but not the evaluator's
process, revision, credentials or deployment lifecycle. A common regional
or control-plane failure remains a risk. Include reserved watchdog compute,
private state, retention, monitoring and idle app cost in FR-004 sizing.
No watchdog, new role or store is authorized.

No published bound was established for watchdog scheduling or ARM
propagation. Removing shutdown confirmation from the timed interval does
not make a watchdog alone sufficient for FR-019.

## 5. ARM correlation assessment

**ARM alone (historical constraint).** A private [internal app endpoint](https://learn.microsoft.com/en-us/azure/container-apps/connect-apps)
can serve an authenticated Azure peer, not the hosted caller via ARM. App
state contains neither a consumed authorization nor a per-suite receipt.
Do not infer identity from start time, app health, newest revision or
[console logs](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/containerappconsolelogs).
GitHub gets neither workspace access nor the regional control record.

The earlier [Logic Apps trigger](https://learn.microsoft.com/en-us/rest/api/logic/workflow-triggers/run?view=rest-logic-2019-05-01)
documents 200/202 but no returned request-to-run mapping. [Run GET](https://learn.microsoft.com/en-us/rest/api/logic/workflow-runs/get?view=rest-logic-2019-05-01)
requires an already known run name. Neither proves a causal binding.
[Data Factory Create Run](https://learn.microsoft.com/en-us/rest/api/datafactory/pipelines/create-run?view=rest-datafactory-2018-06-01)
and [Get](https://learn.microsoft.com/en-us/rest/api/datafactory/pipeline-runs/get?view=rest-datafactory-2018-06-01)
offer run IDs, but recovery can reuse parameters or skip activities;
pipeline status alone is not app completion. Adding another orchestrator
without proving private transport, replay prevention, receipt projection
and cancellation is not a minimal fix. No such service is selected.
The revised proposal supplements ARM with authenticated application proof;
it still gives the runner no direct route to the evaluator or mutable template.

### Open platform evidence: asynchronous Jobs Start

The [Jobs Start contract](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01)
documents `Location` and `Retry-After` for `202`; that is not evidence that the
terminal operation response identifies the exact job execution. The
[ARM async permission guidance](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/async-operations#permission-for-tracking-async-status)
also warns that scope limited to an individual resource is not sufficient for
async operation tracking. Neither reference proves this controller can read
the required operation with its approved job-scoped role.

**Open, platform owner:** Supply the exact authenticated operation URL and
terminal response contract, evidence that the operation comes from the one
bodyless Start and identifies the named execution on that job, and proof of
the minimum effective read permission under the approved scope. Wider
permissions require separate review. Until then, quarantine unresolved starts
and block further admission. Do not retry Start, list executions, infer an ID,
expand RBAC or run a live probe in this PR. Continue to require named cleanup
even when that operation resolves after cancellation or expiry, and offline
adapter coverage for both resolvable and unresolved responses. The unresolved
mock is regression coverage only, not platform qualification.

## Offline review decisions (2026-12-18)

The [maintainer choices](spec.md#session-2026-12-18) require fresh approval:

- Follow the [deployment procedure](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/docs/runbooks/terraform-delivery.md#protected-evaluation-delivery)
  and [Lease Blob contract](https://learn.microsoft.com/en-us/rest/api/storageservices/lease-blob).
  A derived lease ID is not acquisition. Boot repair could silently authorize
  restored state. Model conditional first acquisition in isolation only.
- A signed receipt precedes process exit; it cannot rule out subsequent
  failure. Require successful named termination as well as the receipt and
  joint decision before expiry. Keep cleanup after failure independent.
- A CI-only price ignores the application backlog. Use both reviewed schedules
  and their respective maxima; abandoned requests can still be charged.
- Publication predates promotion. One SHA for both steps either rejects a
  later valid dispatch or invites trusting arbitrary main. Bind the exact
  run revision separately through protected promotion. A manifest and digest
  supplied together can both be substituted; require the current digest
  independently from that promotion. This does not authenticate the build.
- For the disputed role, [Azure lists](https://learn.microsoft.com/en-us/azure/role-based-access-control/permissions/compute#microsoftapp)
  `jobs/execution/read` for one execution and `jobs/executions/read` for
  history. Do not broaden access. [GitHub immutable subjects](https://docs.github.com/en/actions/reference/security/oidc#immutable-subject-claims)
  include both IDs; verify effective configuration before use, never accept
  a weaker fallback.
