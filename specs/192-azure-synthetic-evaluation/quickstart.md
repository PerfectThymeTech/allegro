# Validate protected synthetic evaluation

Future verification procedure, not a deployment authorization or a test report.
The diagrams show the [joint proof proposal](research.md#revised-pass-3-joint-proof-and-work-cutoff),
not existing control routes or a selected host.
The [live checklist](#live-qualification-checklist) is blocked.
Start the eventual operator runbook with these two views, updated to match
the selected execution boundary:

```mermaid
flowchart LR
    subgraph GitHub
        Build[Reviewed SHA] --> Publish[Separate GHCR publisher]
        Publish --> TF[Review evidence, plan and apply]
        Run[Protected int-evaluation]
    end
    subgraph ARM[Azure control plane]
        Deploy[Resource deployment]
        Control[ARM job lifecycle]
    end
    Gate[Proposed regional control app]
    subgraph Private[Private workload in Sweden Central]
        StateRecord[Private control record]
        Worker[Isolated synthetic entry point]
        Worker -->|private endpoint| Model[Evaluation model]
        Worker -->|private endpoint| Language[English detection and PII]
        Worker --> Logs[Regional diagnostics]
    end
    TF --> Deploy
    TF <-->|authenticated Blob| State[State and saved plans]
    Deploy -->|pin image - idle boot| Worker
    Run <-->|authenticated grant, cancel and summary only| Gate
    Gate <-->|start, named GET and stop| Control
    Control -->|manual execution| Worker
    Gate <-->|conditional writes| StateRecord
    Worker <-->|outbound claim, reservations and receipt| Gate
    Publish -.->|pull by digest| Worker
    Model -->|inference only| Global[Global processing]
```

```mermaid
sequenceDiagram
    actor Owner as Reviewer
    participant GH as Protected workflow
    participant Guard as Azure control app
    participant ARM as ARM job lifecycle
    participant App as Isolated synthetic app
    Owner->>GH: Approve exact source SHA
    GH->>GH: Build without Azure, publish separately, verify digest
    Owner->>GH: Review binding, evidence and sizing on main
    GH->>ARM: Plan via existing root and save privately
    Owner->>GH: Review plan and confirm evidence at apply
    GH->>ARM: Revalidate and apply exact saved plan
    Owner->>GH: Dispatch run, start clock before queue and approval
    Owner->>GH: Approve unique run, SHA and digest
    GH->>Guard: Submit verified grant once if budget remains
    Guard->>Guard: Consume grant and reserve global slot
    Guard->>ARM: Start fixed job once, bind exact execution
    App->>Guard: Authenticate and claim once before work
    Guard->>ARM: Check named execution and template
    Guard-->>App: Permit only current claim within budget
    GH->>Guard: Observe exact reference
    alt Complete joint verification before deadline
        App-->>Guard: Signed receipt for verified checks
        Guard-->>GH: Authenticated projection
        GH->>Guard: Confirm verified binding and counts
        Guard-->>GH: Final status
        GH-->>Owner: FR-021 fields only
    else Failure, timeout or cancellation
        App->>App: Stop work and abort calls independently of runner
        Guard->>ARM: Revoke admission and request named stop
        GH-->>Owner: No passing result
    end
    Guard->>ARM: Reconcile actual exit separately for either outcome
    Guard->>Guard: Keep slot until shutdown proven, even past deadline
```

## Offline, after implementation

From the repository root with [prepared tools](../../docs/development-setup.md)
and the locked Terraform providers cached, no Azure login:

```sh
uv run --project code/tools --no-sync python -m pytest code/tools/tests -k 'synthetic or terraform_delivery or validate_environment'
terraform -chdir=code/infra/terraform/app_environment init -backend=false -lockfile=readonly
terraform -chdir=code/infra/terraform/app_environment validate
terraform -chdir=code/infra/terraform/app_environment test -filter=tests/synthetic_evaluation.tftest.hcl
```

Expect an unchanged disabled plan and only evaluation additions for valid
mock inputs. Compare before/after application addresses. Require every
invalid [evidence item](data-model.md) named at both gates; exercise day
30/31, earlier expiry, changed assumptions, combined overload, swapped plan,
missing owner confirmation, stale approval and unsafe deletion. Verify
zero build/start calls on failed prerequisites. Inject cancellation, missing
completion, a second start and request 501 with doubles, not paid traffic.
Check sentinel sample strings are absent from every output on success and error.
Simulate duplicate delivery to competing replicas, stale fences, rolling
revision changes and a lost claim response. No suite on boot or restart.
Advance the clock during approval, queueing, image pull, a reserved send,
in-flight model and Language calls, scoring and confirmation. Check immediately
before, at and after expiry: no fresh budget, sends or scoring at expiry;
termination requested and any unfinished verdict permanently failed even
without GitHub. Reject a late claim, mismatched cancel, duplicate receipt,
lost confirmation or late pass. Simulate timely success and timeout with
delayed exit: block another revision, promotion and retirement until positive
proof; late cleanup changes neither verdict. Offline tests cannot prove timing.

## Live qualification checklist

**Blocked — no live evidence recorded.** [Q4 decision](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7731325949).
Track LQ1–LQ7 independently of implementation tasks, offline tests and
approval. For each qualification, link this checklist from #183 and record
each ID, owner, UTC date, outcome and non-sensitive proof reference against
the exact SHA/digest and evidence revision in the qualification record.
Keep underlying records and Azure logs in Sweden Central. Only FR-021 fields
in GitHub evaluation reports. A missing, stale or changed binding blocks
handoff; repeat affected checks, never transfer approval.

**Platform owner** — after prerequisite merge, not after #183 merge:

- [ ] **LQ1 — Authority.** Identify the merged prerequisite and selected trusted caller. Obtain separate authorization for publication, provisioning and live testing. Confirm protected reviewers, IAM separation and no PR access. No implementation approval substitutes for this.
- [ ] **LQ2 — Before provisioning.** Verify #192 FR-004/005 and #119 FR-023: reviewed per-item owner, date and value/reference, exact model eligibility, limits and usable TPM/RPM, independent English Language capacity, identity/private access, handling, geography, monitoring, retention and deletion. Recalculate combined CI/application demand, burst headroom and cost apart from runtime. Reject catalogue-only, insufficient, changed, expired or older-than-30-day evidence at plan **and** apply.
- [ ] **LQ3 — Hosted delivery.** Prove [hosted dependencies](research.md#2-hosted-delivery-is-not-arm-only), including OIDC, fixed control API, authenticated state/locking and saved-plan Blob access, artifact transfer, publishing and digest verification on standard runners. Review the exact isolated `int` plan, obtain platform-owner confirmation at protected apply and revalidate LQ2 before applying it. Verify ARM deployment, fixed model/version, no app changes and no public evaluation data plane.
- [ ] **LQ4 — Connectivity.** Confirm expected private DNS/IPs and authenticated model, detection and PII success from the isolated Azure workload, plus explicit external network-policy refusal for both services per step 3 below. Verify absence of app/production grants and real data.
- [ ] **LQ5 — Smoke.** Demonstrate independent #192 smoke on an exact reviewed unmerged SHA and verified immutable image. Match the protected approval, single-use grant, named ARM execution, authenticated claim, receipt and verified FR-021 summary. Confirm regional retention and content-free success and failure; reject stale reviews, mismatches, replay and overrides before work.
- [ ] **LQ6 — Failure bounds.** Require reviewed enforcement evidence before trials. Record original dispatch, claim, last work/send, verdict, named termination request and separate exit proof. Exercise exact cancellation, stale cancellation, delayed start, hung work, in-flight expiry, runner loss and late results. Verify cessation and irreversible failure of unfinished runs by 1,800 seconds, no evaluation on boot, zero retries and refusal before 501 using bounded probes and counters. Demonstrate that uncertain or delayed shutdown after success or failure blocks every revision until confirmed; verify residual spend and alerts.

**#183 maintainer**:

- [ ] **LQ7 — Handoff.** Verify LQ1–LQ6 and record merged references, dated evidence, approvals, reviewed-revision controls and proof links on #183 **before** unblocking T033. Apply any sequencing or wording change only through #183's own review gates. T033 still requires its own reviewed live FR-033/SC-014 run; neither this checklist nor smoke completes it.

## Protected qualification, separately authorized

1. Require a reviewed joint control boundary, enforceable work cutoff and
   positive shutdown checks, the verified
   trusted caller, an independently reviewed synthetic PR
   head and permission to distribute its image. Follow [prepare](contracts/evaluation.md#dispatch-and-publication).
   Verify each [hosted dependency](research.md#2-hosted-delivery-is-not-arm-only)
   in its normal job. Do not send probes from GitHub.
2. Before any provisioning require dated platform evidence, joint sizing,
   owner approval and the reviewed binding. Use the existing `int` application
   workflow. Inspect the saved plan for no app changes, no public model,
   Language or state access and only reviewed control ingress. Confirm the
   plan and evidence again at protected apply. Stop
   if any check, including existing application checks, fails.
3. Verify effective rights, exclusive start, correlation and deployed limits.
   From a separately approved Azure network outside the VNet without app
   access, require explicit network-policy refusal at both public service
   front doors using content-free connectivity checks, not inference or text
   analysis. A DNS failure, timeout or missing credential alone proves nothing.
   Require private DNS answers matching endpoint addresses inside the app.
4. Dispatch `run` on main for that exact unmerged SHA. Approve the displayed
   binding in `int-evaluation`. Expect one successful private inference,
   English detection and PII check, matching completion and only the
   [allowed summary](contracts/evaluation.md#result-v1). Verify regional
   diagnostics, alert delivery and retention locally in Azure. Prove denial
   of changed inputs before start and failure on cancellation. Record only
   non-sensitive references. Unproven checks keep qualification blocked.
5. On failure disable admission and stop only the bound execution. The
   platform owner reconciles replica exits, outstanding operations and costs
   in Azure. Escalate missing or inconsistent proof to platform support;
   keep admission frozen and monitor ongoing compute and service charges.
   Only after confirmation re-promote a still-approved binding with a fresh plan, or
   remain off. Use [retirement](contracts/evaluation.md#plan-apply-and-outputs)
   only after detaching consumers. Verify no residual grants or endpoint
   records, preserve shared infrastructure and enforce retention/deletion.

## Handoff to #183

After merge and verification, provide [#193](https://github.com/PerfectThymeTech/allegro/pull/193)
and any required companion merge references, reviewed evidence and sizing references,
plan/apply reviews, protected workflow, SHA/digest proof and smoke summary.
Until those exist, report **blocked**. Proposed wording for #183 to apply:

- **Plan:** Use the protected hosted workflow and isolated application to
  verify one reviewed run with ARM lifecycle evidence. Exercise the actual transformation
  and reviewed fixtures, not the normal API or stores.
- **Dependencies:** T046 consumes `evaluation_services` for the model account,
  deployment and Language resource sized jointly with CI. Grant its own
  identity only; no CI access to application stores. T033 requires verified
  prerequisites and fresh review of #183's actual suite SHA and digest.
  Propose only T044 synthetic packaging and checks after T031. Live T033
  still precedes full T046 and #183 merge, subject to #183's own review.
- **Implementation question:** Are the merged prerequisite, evidence and
  controls verified for this exact revision? If not, keep T033 blocked.
  Smoke is not T033. Keep FR-033, SC-014, privacy and release gates unchanged.
