# Implementation plan: verify configured and serving images (#104)

**Branch**: `copilot/fix-environment-check-issue` | **Date**: 2026-12-15 | [Spec](spec.md)

## Summary

Compare the reviewed full image reference with both the app template and
every revision receiving ingress traffic. Keep the newest-revision health
check separate. Give operators the served references in the existing report
instead of requiring a portal inspection.

## Technical Context

- Python 3.14 tools CLI, existing Azure CLI sign-in and `Access.arm` GETs
  (`Microsoft.App/containerApps`, `2024-03-01`). No persistent state or
  new dependency. Same invocation locally and after `app_environment` apply.
- Two apps, one application container each. Normally one app GET and one
  revision list per app per image observation; follow pagination, fetch
  details only as needed. Respect ARM read quotas: no parallel bursts,
  no new quota requests, no retries of throttled or failed reads.
- Use pytest with the existing fake ARM world, injected clock and sleep.
  The tools tests run under `ci.py check`. No Azure writes or deployment.

## Constitution Check

| Principles | Before research | After design |
| --- | --- | --- |
| I, IV–VI, VIII | Use existing Azure tooling only | Same identity, Terraform resources, manifest and workflow. No service, call path, capacity or model changes. |
| II, VII, XV | Read-only; avoid exposing settings from ARM | Restrict paging to the same ARM collection; test hostile responses and permitted output fields. Retain CI scans and locked dependencies. |
| III, IX, XVI | Regression first, document the contract | Sequence below, [decisions](research.md), [offline verification](quickstart.md) and operator documentation in the same PR. |
| X, XI, XIII, XIV | #104 owns this directory; clarification closed | No code before human approval. Require convergence, green CI, independent reviews and human merge. |
| XVII, XVIII | No frontend or agent behavior | Unchanged; no new interaction or evaluation surface. |

No constitutional exception is needed.

## Design

```mermaid
sequenceDiagram
    participant Input as Reviewed files and manifest
    participant Check as Environment check
    participant ARM as Azure Container Apps
    participant Report as JSON and job summary
    Input->>Check: Expected pins, app names and IDs
    Check->>Check: Start one 300 s deadline
    loop Latest health until ready or deadline
        Check->>ARM: Read apps and newest revisions
        ARM-->>Check: Health and running state
    end
    Check->>Report: revisions-healthy
    loop Once per app, repeat only for stale traffic within remaining time
        Check->>ARM: Read template and revision pages
        ARM-->>Check: Images, traffic, activity and health
        Check->>Check: Compare full references and collect reasons
    end
    Check->>Report: images-running with served references or failures
```

1. **US1.** Derive the expected reference from `Context.files` by app key.
   Compare it to the deployed template. Never infer a repository from the
   actual image or the manifest's version: either would miss the original bug.
2. **US2.** Apply the same comparison to every positive-weight revision.
   Reuse the health predicate from `revision_state`; do not use the latest
   name or `active` as a traffic selector. Fail on incomplete evidence.
   For `Single` mode, pair the [live serving observations](research.md#which-revisions-receive-traffic)
   with automated zero, missing and invalid historical weight cases at T015.
   Only the live historical observation remains a one-time runbook follow-up.
3. **Rollout.** Initialize the shared deadline at entry to `revisions_healthy`,
   not context construction. Bound both sleeps by remaining time. A fresh
   image observation rechecks the template too. Never reset the window for
   another app, a failed health check or a retry. See [decision rules](data-model.md).
4. **US3.** Keep the [report contract](contracts/images-running.md) and
   replace the portal check with evidence from the pass detail. Do not drop
   pre-deployment pull verification, rollback or the latest-health check.

## Project Structure

Keep the change in the existing tool and its tests. No new service or SDK.

| Path | Change after approval |
| --- | --- |
| `code/tools/tests/test_check_environment.py` | Reproduce both false passes with fake responses, then cover timing, diagnostics and the full report. |
| `code/tools/scripts/check_environment.py` | Reference comparison, revision reads, shared health and deadline, safe details. |
| `docs/runbooks/image-publishing.md` | Correct both the one-time copy warning and verification instructions. |
| `docs/environments.md` | Explain the post-apply check, timing and failure recovery; link the runbook. |
