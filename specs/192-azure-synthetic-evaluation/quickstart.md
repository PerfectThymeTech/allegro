# Validate protected synthetic evaluation

Future verification procedure, not a deployment authorization or a test report.
The diagrams show the [default-off design](plan.md#implementation-and-deployment-boundaries),
not existing control routes. No deployment, review or live result is claimed.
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
    Owner->>GH: Independently review controller, rights, release and sizing
    GH->>ARM: Plan via existing root and save privately
    Owner->>GH: Review plan and confirm evidence at apply
    GH->>ARM: Revalidate and apply exact saved plan frozen
    Owner->>GH: Verify both holds cleared and review cost controls before enabling
    GH->>Guard: Protected delivery enables reviewed release
    Owner->>GH: Dispatch run, start clock before queue and approval
    Owner->>GH: Approve unique run, SHA and digest
    GH->>Guard: Submit verified grant once if budget remains
    Guard->>Guard: Reserve global slot with durable expiry
    Guard->>ARM: Start fixed job once
    opt Accepted asynchronously
        Guard->>ARM: Observe only the original authenticated operation within bounds
    end
    Guard->>Guard: Bind one verified name or quarantine. Late names allow cleanup only
    App->>Guard: Authenticate and claim once before work
    Guard->>ARM: Check named execution and template
    Guard-->>App: Permit only current claim within budget
    GH->>Guard: Observe exact reference
    alt Complete joint verification before deadline
        App-->>Guard: Signed receipt for verified checks
        Guard->>ARM: Verify exact successful termination and exit zero
        Guard-->>GH: Authenticated projection
        GH->>Guard: Confirm verified binding and counts
        Guard->>ARM: Recheck matching terminal proof before deadline
        Guard-->>GH: Final status
        GH-->>Owner: FR-021 fields only
    else Failure, timeout or cancellation
        App->>App: Stop work and abort calls independently of runner
        Guard->>Guard: Revoke grant by deadline without GitHub
        Guard->>ARM: Stop exact execution as soon as identified
        GH-->>Owner: No passing result
    end
    Guard->>ARM: Match terminal state, end time and expected exits
    Guard->>Guard: Keep slot while launch, exit or remote work uncertain
```

### Application-only decision

```mermaid
flowchart TD
    A[Protected whole-configuration review] --> B{Existing enabled allocation?}
    B -->|No| C[Existing off or isolated lifecycle checks]
    B -->|Yes| D[Freeze and prove idle]
    D --> E{Complete unchanged boundary and eligible app diff?}
    E -->|Yes| F[Bind private saved bytes, class and evidence]
    F --> G[Owner reviews exact plan]
    G --> H{Same proof, bytes, review, lock and idle at apply?}
    H -->|Yes| I[Apply only reviewed changes or finish no-op. Stay frozen]
    E -->|No or uncertain| J[Refuse preservation]
    H -->|No or uncertain| J
```

This diagram covers a preservation request only. Neither it nor the offline
operation sequence authorizes a live adapter or a new grant.

## Offline, after implementation

From the repository root with [prepared tools](../../docs/development-setup.md)
and the locked Terraform providers cached, no Azure login:

```sh
uv run --project code/tools --no-sync python -m pytest code/tools/tests -k 'synthetic or terraform_delivery or validate_environment'
uv run --project code/backend --no-sync python -m pytest code/backend/tests/contract/test_synthetic_azure.py
terraform -chdir=code/infra/terraform/app_environment init -backend=false -lockfile=readonly
terraform -chdir=code/infra/terraform/app_environment validate
terraform -chdir=code/infra/terraform/app_environment test -filter=tests/synthetic_evaluation.tftest.hcl
```

For T072–T077 simulate first deployment and interrupted lease acquisition,
both workloads at the exact price boundary and just below it, and differing
approved publisher and dispatch revisions. Swap both manifest and supplied
hash; expect refusal before token requests. Simulate a receipt while running,
then a failed exit: no passing projection or decision. Require timely successful
exit, signed receipt and matching confirmation for the positive case.
No workflow, real initialization or publication is part of these tests.

Expect an unchanged disabled plan and only evaluation additions for valid
mock inputs. Compare before/after application addresses. Require every
invalid [evidence item](data-model.md) named at both gates; exercise day
30/31, earlier expiry, changed assumptions, combined overload, swapped plan,
missing owner confirmation, stale approval and unsafe deletion. Verify
no candidate build without source review and no start on failed authorization.
Default-off tests require no real images, approvals or Azure inputs.
With an otherwise valid enabled fixture, vary one account at a time
using lowercase alphanumeric labels and a single matching private DNS double:

| Account | Host suffix | 63 characters | 64 characters |
| --- | --- | --- | --- |
| `names.model` | `openai.azure.com` | Configuration and private host accept | Both reject |
| `names.language` | `cognitiveservices.azure.com` | Configuration and private host accept | Both reject |

Expect only the affected name field and `invalid_format` from structural
validation on rejection, no input echo and no provisioning. The suffix is
outside the label length. Acceptance is not an approval or live DNS proof.

Simulate missing controller review, missing cost controls and threshold
breaches. Inject cancellation, missing
completion, a second start and request 501 with doubles, not paid traffic.
Check sentinel sample strings are absent from every output on success and error.
Simulate untrusted first claims, competing replicas, stale fences, rolling
revision changes, forged receipts and a lost claim response. Check the fixed
bodyless Start and exact execution template. No suite on boot or restart.
Advance the clock during approval, queueing, image pull, a reserved send,
in-flight model and Language calls, scoring and confirmation. Check immediately
before, at and after expiry: no fresh budget, sends or scoring at expiry;
local cancellation, durable revocation and irreversible failure even
without GitHub. Reject a late claim, mismatched cancel, duplicate receipt,
lost confirmation or late pass. Simulate timely success and timeout with
delayed exit: require stop on first identification after timeout. Block another
revision, promotion and retirement on an unresolved 202, inconsistent exits or pending
calls. Late cleanup changes neither verdict. Tests do not establish live results.

For the proposed post-review tasks, verify these scenarios with release holds
intact in production and only explicitly injected offline proof sources:

- Drive one Start through pending to a verified name. Require one binding,
  one claim and no listing. Cancel or expire before and during the last read;
  expect only named cleanup. Restart mid-resolution with intact, missing or
  uncertain state. Check the 12-read and 60-second caps, earlier work cutoff,
  wrong job, swapped handle, redirects, conflicting names and no admission
  on ambiguity. Exercise smoke admission and isolated suite receipt doubles only.
- Plan a no-op and a reviewed pinned app image update over a frozen idle
  allocation. Read all six outputs from a mock consumer without grants.
  Recheck the exact saved plan at apply. Independently mutate inventory,
  outputs, DNS, network, alerts, access, proof, app fields, run, plan or
  deadline at either stage. Expect refusal and zero apply on every mismatch.
  Omission stays off on fresh state; teardown is never preservation.
- Check active spec, plan, tasks and guidance agree on #252. Inject an old
  foundation dependency into each in memory and expect rejection, while
  the explicitly historical decision remains readable.

### Pass 15 regressions

Run the [offline commands](#offline-after-implementation) after approval.
Use the existing two-call CI / three-case backlog fixture, one document
per operation, five CI and two application operations per case, and 0.01
per record. Refresh the fixture's document limits, request-byte allowance,
dated price evidence and fingerprint so only the tested bound differs.

| CI characters/document | Backlog characters/document | Exact joint floor | Must fail |
| ---: | ---: | ---: | ---: |
| 1,000 | 1,000 | 0.44 | 0.439999 |
| 1,001 | 1,000 | 0.54 | 0.539999 |
| 1,000 | 1,001 | 0.50 | 0.499999 |
| 1,001 | 1,001 | 0.60 | 0.599999 |

Require Python and mocked Terraform agreement. Exercise the Python gate
before planning and again before consuming the same saved plan. Check
multiple short documents (two 400-character documents cost two records,
not one), 2,000/2,001, asymmetric detection/PII calls, retries in the
backlog, abandoned requests, stale pricing and old fingerprints. Maintain
all request counts, token and fixed costs and separate residual rate.

With independent offline proof and two controller processes, compare fresh
idle, current occupied, replayed idle, same-fence cancellation rollback,
missing proof, lost lease, stale challenge, altered binding and version
change during admission. Only verified idle can reach the ordinary gates.
No restart may resume a claim or repeat Start. Test direct and asynchronous
write acknowledgement before, during and after loss. Without continuity,
only an already independently verified and still-fenced named cleanup can
proceed. Exercise a matching late conflict with its marker still present,
an unrelated attempt, repeated reply, lost Stop acknowledgement and a
replacement fence. Expect no wrong-target Stop, duplicate transmission,
premature release or new verdict.

Interrupt Stop before handoff, after checkpoint with proven zero bytes,
during a partial write and after send with lost response. Restart and race
two reconcilers. Expect exactly one transmission for proven unsent cases
with current ownership, none further for uncertain or acknowledged delivery,
stale attempts, lost checkpoint acknowledgement or replacement. No unlock.

Reject even a consistent suite binding at each smoke gate independently:
configuration, mock Terraform plan and apply, archive, promotion and dispatch.
Check missing evidence and swapped targets. Keep a positive smoke control.
Exercise suite counts and settlements only with a distinct reviewed double;
no live suite, token or registry access.

For each allowed root read, substitute the same value in prior, planned and
change entries while holding the authenticated baseline fixed. Refuse at
plan and independently at apply. Repeat with changed observation, omitted
proof, type drift, extra, duplicate, missing, unknown and deferred data.
Retain authenticated no-op and pinned application-only update controls.

In each settings group inject benign and sensitive-looking synthetic markers
in unknown names, values, nested lists, malformed objects and lookalike
reference paths. Assert structural refusal plus appropriate scan categories,
no marker in text, structured diagnostics or exceptions, and no effect.
Valid reviewed references, hashes and counts still pass.
Repeat the disabled proof on the final integrated revision.

## Disabled increment proof

Required **before merge**, using only offline fixtures, mocked providers and
configuration comparisons. Pin the exact base and candidate. The #192
maintainer records commands, outcomes, evidence links, revision and complete
environment inventory in the ledger. Repeat for any changed head or base.

| Compare on both revisions | Passing evidence |
| --- | --- |
| Every tracked stage and default, including newly added stages | Enumerate all environment inputs and overrides. No controller or evaluation opt-in. Compare effective variables, application resources, identities, permissions, routes, endpoints, alerts and non-secret outputs. No synthetic resources or grants; null/absent service output. |
| Missing, explicit off and invalid input | Omission and off preserve ordinary behavior. Invalid, partial, inconsistent or unexpected settings refuse before external effects; no fallback to activation. Both single holds and the combined holds block new slots and unfreeze. |
| Upgrade and rollback | Use representative existing off-state fixtures, upgrade to the candidate, then restore the baseline source and unchanged configuration. No replacement, migration, deletion, live write or change of effective access. Refuse stale plans, mixed state and uncertain recovery without attempting teardown or weakening locks. |
| Effective workflows and publication | Compare triggers, permissions, principals, environments, deployment commands, image matrix, build contexts, ignore files and copied paths. Ordinary images and delivery are unchanged; no evaluation publication, new permission, provider call or new live path. |
| Privacy and cost | Capture attempts with test doubles. No synthetic traffic, content, additional telemetry, persistence, privileged writes, billable infrastructure or usage. Check status and errors remain content-free. |

Absence of a real caller is not sufficient. Missing comparisons, uncertain
isolation or reversibility, or any new live effect blocks merge under this
proposal. Stop and seek owner review rather than retrying with live inputs.

## Protected deployment and operation

This is future operational guidance, not permission to proceed. Complete and
record every [deferred domain review](gates.md#proposed-review-deferral) on
the resulting revision and resolve findings **before the first affected
operation or activation**, including publication and live planning. Obtain
separate human authorization for each action. Retain the independent
controller review before deployment and both activation holds.

1. Use merged helpers and trusted caller, an independently reviewed synthetic PR
   head and permission to distribute its image. Follow [prepare](contracts/evaluation.md#dispatch-and-publication).
   Verify each [hosted dependency](research.md#2-hosted-delivery-is-not-arm-only)
   in its normal job. Do not send probes from GitHub.
2. Require independent second-user review of actual controller code,
   promotion, pinned digest and scoped rights. Before any provisioning check
   FR-004/005 and #119 FR-023 inputs and joint sizing, owner approval
   and the reviewed binding. Use the existing `int` application
   workflow. Inspect the saved plan for no app changes, no public model,
   Language or state access and only reviewed control ingress. Confirm the
   plan and evidence again at protected apply. Stop
   if any check, including existing application checks, fails.
3. Activation is blocked until [#250](https://github.com/PerfectThymeTech/allegro/issues/250)
   (one Start, verified operation and scope) and [#251](https://github.com/PerfectThymeTech/allegro/issues/251)
   (preservation-only delivery) have reviewed implementations and evidence.
   Keep admission frozen until the owner reviews resource limits, priced
   exposure, alert thresholds and escalation. Verify effective rights,
   exclusive start, correlation and deployed limits before enabling.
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
   non-sensitive references. Do not report a working path without these results.
5. On failure disable admission and stop only the bound execution. The
   platform owner reconciles replica exits, outstanding operations and costs
   in Azure. Escalate missing or inconsistent proof to platform support;
   keep admission frozen and monitor ongoing compute and service charges.
   Only after confirmation re-promote a still-approved binding with a fresh plan, or
   remain off. Use [retirement](contracts/evaluation.md#plan-apply-and-outputs)
   only after detaching consumers. Verify no residual grants or endpoint
   records, preserve shared infrastructure and enforce retention/deletion.

## Handoff to #252

The [dependency decision](https://github.com/PerfectThymeTech/allegro/issues/192#issuecomment-7788079552)
moves the consumer from the original #183 plan to [#252](https://github.com/PerfectThymeTech/allegro/issues/252).
The #119 foundation and #192 proceed independently. #183 requires no AI grants,
evaluation outputs or live T033. #252 requires both increments and its own approvals.

After merge and actual deployment checks, #252's maintainer records [#193](https://github.com/PerfectThymeTech/allegro/pull/193)
and any required companion merge references, reviewed evidence and sizing references,
plan/apply reviews, protected workflow, SHA/digest proof and smoke summary.
Until those exist, report **blocked**. Use the [handoff checklist](../../docs/testing.md#protected-synthetic-evaluation-handoff-to-252):

- **Plan:** Use the protected hosted workflow and isolated application to
  verify one reviewed run with ARM lifecycle evidence. Exercise the actual transformation
  and reviewed fixtures, not the normal API or stores.
- **Dependencies:** The model integration formerly in T046 consumes `evaluation_services` for the model account,
  deployment and Language resource sized jointly with CI. Grant its own
  identity only; no CI access to application stores. T033 requires verified
  prerequisites and fresh review of #252's actual suite SHA and digest.
  Live T033 still precedes that integration and #252 merge.
- **Implementation question:** Are the merged prerequisite, evidence and
  controls verified for this exact revision? If not, keep T033 blocked.
  Smoke is not T033. Keep FR-033, SC-014, privacy and release gates unchanged.
