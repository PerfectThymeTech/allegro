# Implementation plan: Full Mermaid validation timing and diagnostics

**Proposed 2026-12-17** · [Spec](spec.md) · [Contract](contracts/validation.md) ·
[Model](data-model.md) · [Research](research.md) · [Verification](quickstart.md)

## Summary and ownership

Continue the existing #222 draft [#237](https://github.com/PerfectThymeTech/allegro/pull/237)
and ledger; do not close the parent. The #237 implementer owns this bounded tooling
change; @marvinbuss owns renewed design approval and any separate future activation
decision. The [approved parent revision](https://github.com/PerfectThymeTech/allegro/tree/4022d7bee2c5fdd4493094b687ae26d9e25c9a22/specs/222-faster-mermaid-validation)
provides evidence, not approval of this change. Wait for renewed approval **and** #235
to land before implementation. No dependence on further measurements or #236.

## Technical context

Keep one Python 3.14 `verify_docs.py` invocation. Wrap its existing phases with a
monotonic clock and use existing Markdown tokens for source locations. Observe the
actual rendering browser with the existing process library, not the Windows sandbox
probe or Linux version check. Do not change the selected browser, enable debugging,
open ports or add a probe. Reuse a readiness signal only when tied to the owned
browser's fresh profile. Missing observations cannot change the renderer's deadline
or result. Keep the existing offline launcher, Mermaid CLI 12.0.0, browser isolation,
approved feed and SVG checks. No new dependencies or storage.

```mermaid
flowchart TD
    A[Check all documents and references] --> B[Prepare existing renderer once]
    B --> C[Launch offline for next fence]
    C --> D[Observe browser startup and render]
    D --> E[Check fresh SVG]
    E -->|More diagrams| C
    E -->|All passed| F[Full verification summary]
    A -->|Error| G[Fail with available context]
    B -->|Error| G
    C -->|Error| G
    D -->|Error| G
    E -->|Error| G
```

## Project structure and removal plan

The draft at `d4a2806c` **still contains** the broader implementation. After approval,
integrate current `main` including #235, then compare against that base, not the
pre-#253 workflow or a blanket revert of old commits.

| Draft area | Required final state |
| --- | --- |
| `.github/workflows/ci.yml`, `.github/workflows/windows-validation.yml` | Zero net diff. Drop `benchmark_mermaid`, its matrix, cache, uploads and split preparation steps. Retain the base single command, checks, deadlines, #235 history controls and #253 scheduling. |
| `code/tools/mermaid/package.json`, `package-lock.json`, `code/tools/scripts/audit_dependencies.py` | Remove draft-only manifests and Mermaid audit additions; leave all base supply-chain checks intact. |
| `code/tools/scripts/verify_docs.py` | Remove candidate install, direct launch, download handling, comparison, evidence import/export, memory sampling, handoff, split switches and unused selection state. Retain only single-path observations, location and failure handling needed by the contract. |
| `code/tools/tests/test_verify_docs.py`, `test_static_checks.py` | Retarget draft fixtures to the one path. Remove only tests exclusive to removed features; preserve all base assertions, full validation and applicable failure regressions. No benchmark fixtures in ordinary CI. |
| `docs/development-setup.md` | Explain opt-in diagnostics, limits, recovery and the single flow above. No live comparison recipe. |

## Constitution check and rollback

**Standard** (X), before and after design: local diagnostic behavior, not a restoration;
no new trust boundary, sensitive data, irreversible writes or material cost. No Azure,
call path, application, Terraform, frontend or agent behavior change. Treat documents
and process output as untrusted; use bounded, escaped records without raw input (II,
VII, XV). Keep the [owned-host rules](../../docs/testing.md). No new telemetry service,
workflow behavior, credential, artifact or cache. Unset the option to return to normal;
if validation regresses, revert the tooling change through review, never bypass checks.

Require test-first coverage, maintained docs, convergence, scans, required CI and
independent code and spec reviews (III, IX, XI, XIII–XVI). Block merge on any residual
shared-asset delta, alternate execution path or unproven safe default. Keep T018,
optimization, local selection, qualification and activation with #222; future increments
need their own sub-issues, branches, ledgers, PRs and decisions. No performance threshold
or hosted pilot is a prerequisite for this increment.
