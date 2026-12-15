# Validate protected synthetic evaluation

Future verification procedure, not a deployment authorization or a test report.
Start the operator runbook with these two views:

```mermaid
flowchart LR
    subgraph GitHub
        Build[Reviewed SHA] --> Publish[Separate GHCR publisher]
        Publish --> TF[Review evidence, plan and apply]
        Run[Protected int-evaluation]
    end
    subgraph ARM[Azure control plane]
        Deploy[Resource deployment]
        Gate[Fixed start gate] -->|bodyless start| Control[Job control]
    end
    subgraph Private[Private workload in Sweden Central]
        Worker[Synthetic worker] -->|private endpoint| Model[Evaluation model]
        Worker -->|private endpoint| Language[English detection and PII]
        Worker --> Logs[Regional diagnostics]
    end
    TF --> Deploy
    TF <-->|authenticated Blob| State[State and saved plans]
    Deploy -->|pin template| Control
    Run -->|invoke| Gate
    Run <-->|read and stop| Control
    Control --> Worker
    Publish -.->|pull by digest| Worker
    Model -->|inference only| Global[Global processing]
```

```mermaid
sequenceDiagram
    actor Owner as Reviewer
    participant GH as Protected workflow
    participant ARM as Azure control plane
    participant Job as Private job
    Owner->>GH: Approve exact source SHA
    GH->>GH: Build without Azure, publish separately, verify digest
    Owner->>GH: Review binding, evidence and sizing on main
    GH->>ARM: Plan via existing root and save privately
    Owner->>GH: Review plan and confirm evidence at apply
    GH->>ARM: Revalidate and apply exact saved plan
    Owner->>GH: Approve run for SHA and digest
    GH->>ARM: Verify deployed binding and invoke fixed start
    ARM->>Job: Start once without overrides
    Job->>Job: Probe, evaluate and validate complete result
    loop Until terminal or deadline
        GH->>ARM: Observe bound execution
        ARM-->>GH: Execution metadata
    end
    alt Verified completion
        GH-->>Owner: Content-free summary
    else Failure, timeout or cancellation
        GH->>ARM: Stop known active execution
        GH-->>Owner: No passing result
    end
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

## Protected qualification, separately authorized

1. Require the merged trusted caller, an independently reviewed synthetic PR
   head and permission to distribute its image. Follow [prepare](contracts/evaluation.md#dispatch-and-publication).
   Verify each [hosted dependency](research.md#2-hosted-delivery-is-not-arm-only)
   in its normal job. Do not send probes from GitHub.
2. Before any provisioning require dated platform evidence, joint sizing,
   owner approval and the reviewed binding. Use the existing `int` application
   workflow. Inspect the saved plan for no app changes and disabled public
   endpoints. Confirm the plan and evidence again at protected apply. Stop
   if any check, including existing application checks, fails.
3. Verify effective rights, exclusive start, correlation and deployed limits.
   From a separately approved Azure network outside the VNet without app
   access, require explicit network-policy refusal at both public service
   front doors using content-free connectivity checks, not inference or text
   analysis. A DNS failure, timeout or missing credential alone proves nothing.
   Require private DNS answers matching endpoint addresses inside the job.
4. Dispatch `run` on main for that exact unmerged SHA. Approve the displayed
   binding in `int-evaluation`. Expect one successful private inference,
   English detection and PII check, matching completion and only the
   [allowed summary](contracts/evaluation.md#result-v1). Verify regional
   diagnostics, alert delivery and retention locally in Azure. Prove denial
   of changed inputs before start and failure on cancellation. Record only
   non-sensitive references. Unproven checks keep qualification blocked.
5. On failure disable admission, stop and reconcile active work, check spend
   and re-promote the last still-approved binding through a fresh plan, or
   remain off. Use [retirement](contracts/evaluation.md#plan-apply-and-outputs)
   only after detaching consumers. Verify no residual grants or endpoint
   records, preserve shared infrastructure and enforce retention/deletion.

## Handoff to #183

After merge and verification, provide [#193](https://github.com/PerfectThymeTech/allegro/pull/193)
and companion merge references, reviewed evidence and sizing references,
plan/apply reviews, protected workflow, SHA/digest proof and smoke summary.
Until those exist, report **blocked**. Proposed wording for #183 to apply:

- **Plan:** Use the protected hosted workflow to start and observe the private
  Azure workload via ARM. Only the workload uses the evaluation services.
- **Dependencies:** T046 consumes `evaluation_services` for the model account,
  deployment and Language resource sized jointly with CI. Grant its own
  identity only; no CI access to application stores. T033 requires verified
  prerequisites and fresh review of #183's actual suite SHA and digest.
- **Implementation question:** Are the merged prerequisite, evidence and
  controls verified for this exact revision? If not, keep T033 blocked.
  Smoke is not T033. Keep FR-033, SC-014, privacy and release gates unchanged.
