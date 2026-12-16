# Implementation Plan: Faster Mermaid validation

**Branch**: `copilot/ci-reduce-mermaid-setup-time` | **Date**: 2026-12-16 | **Spec**: [#222](spec.md)

**Input**: [Clarified requirements](spec.md#clarifications). Proposed design, not approval or benchmark evidence.

## Summary

Measure the existing full validator and a locked, directly launched Mermaid CLI on identical
inputs. Share document checks, browser selection, isolation, timing and SVG validation between
paths. Keep the current default until the [comparison rule](contracts/validation.md#platform-decision)
qualifies a platform.

## Technical Context

- Python 3.14 tools CLI, existing markdown-it-py, psutil, XML checks and pytest; Node 24.22.3
  with its bundled npm, Mermaid CLI 12.0.0 and the prepared sandboxed browser. No service.
- `windows-2022` and `ubuntu-24.04`. Discover the current corpus, never hard-code counts.
  Use temporary working directories and ignored `code/tools/test-results/diagrams` for output.
- Lower median and p95 independently for each cache state on each platform, with parity.
  Preserve the 55/45-minute job limits, 300-second preparation and per-diagram limits,
  30/10-second Windows/Linux browser probes and 30-second fetch timeout with no retries.

## Constitution Check

Before research and after design: no exception requested.

- II, VII, XV: treat documents, paths and restored downloads as untrusted. Keep read-only
  permissions, sandboxing, verified packages, pinned actions and fixed diagnostics. No caller
  data, raw logs, secrets, registry addresses or browser profiles in reports or caches.
- III, IX: test normal and negative cases before or with each change. Update the maintained
  guide, flowchart and recovery instructions with implementation. See [quickstart](quickstart.md).
- X–XIV, XVI: only this feature's documents now. The named Foundation CI workflow is a direct
  deliverable of #222 under [shared asset rules](../../docs/process.md). Implementation needs
  separate human approval. [Research](research.md) records alternatives. Independent review
  and green CI remain required.
- I, IV–VI, VIII, XVII–XVIII: no new Azure dependency, quota, Terraform resource, application
  contract, user interface, agent behavior or live provider access.

## Project Structure

### Documentation (this feature)

[Research](research.md) · [Data model](data-model.md) · [CLI and evidence contract](contracts/validation.md)
· [Validation guide](quickstart.md). Record measured results in the research document.

### Source Code (repository root)

| Change after approval | Responsibility |
| --- | --- |
| `code/tools/scripts/verify_docs.py` | Keep the entry point; add phase boundaries, source locations, selection and owned renderer lifecycle. |
| `code/tools/mermaid/package.json`, `code/tools/mermaid/package-lock.json` | Private, dedicated tool manifest and npm-generated lock; no frontend changes. |
| `code/tools/scripts/audit_dependencies.py` | Feed all locked npm coordinates, including nested and optional entries, into existing advisory checks. Preserve Bun coverage and dependency review. |
| `code/tools/tests/test_static_checks.py`, `code/tools/tests/test_verify_docs.py` | Retain existing regression assertions for active paths and add focused fixtures and workflow checks. |
| `.github/workflows/ci.yml` | Split native preparation from full verification after owned-host tests. Cache in required jobs only on qualified platforms. Measure separately via the temporary manual job below. No new trigger, elevated permissions or required-check changes. |
| `docs/development-setup.md` | Replace obsolete launch instructions on adoption, explain failures and include one top-to-bottom flowchart. |

## Validation flow

```mermaid
flowchart TD
    A[Prepare and time renderer] --> B{Verified downloads available?}
    B -->|No| C[Fetch from approved registry and verify]
    B -->|Yes| D[Install offline and check version]
    C --> D
    D --> E[Time all document and reference checks]
    E --> F{Explicit local shortcut?}
    F -->|No or uncertain| G[All diagrams]
    F -->|Yes| H[Affected diagrams]
    G --> I{Another diagram?}
    H --> I
    I -->|Yes| J[Time fresh sandboxed browser startup]
    J --> K[Time offline render and check SVG]
    K --> L[Close owned processes]
    L --> I
    I -->|No| M[Report counts and durations]
```

1. **Prepare.** Generate the lock through the approved registry, keeping workstation URLs
   out of source. Require exact versions and SHA-512 integrity for packages. Reject links,
   alternate origins, unpinned sources or manifest drift. Restore only the dedicated npm
   content store under runner temp with an exact, versioned key (OS, architecture, actual
   Node version and lock digest), no broad restore prefixes. Check the matched key, not just
   restore success. Discard unexpected files, links and corrupt content. Never cache installed
   trees, metadata, credentials, results or workspaces.
2. **Install.** Prove digest-only restoration with an offline `npm ci` in a clean directory;
   disable scripts, audit, funding and Puppeteer downloads. On missing downloads, discard
   the partial installation and perform one bounded cold preparation via `ci.environment()`.
   Validate integrity before use and verify the CLI version on both paths. Integrity failure
   on fresh bytes, version mismatch or a deadline is fatal. Cache service failure alone is
   a miss. Save only verified downloads. Keep setup-node automatic caching disabled.
3. **Validate.** Preserve discovery and whole-corpus checks. For local opt-in compare the
   working tree against a verified base commit, include staged, unstaged, untracked,
   deleted and renamed inputs and follow reverse references. Use NUL-delimited Git output.
   If inputs outside known independent documents change or the base, dependencies or renderer
   identity cannot be established, select all. Compare browser/tool identity to a local
   fingerprint, never to cached validation results. CI always selects all.
4. **Render.** Use Node plus the verified installed CLI entry directly, never a shell or a
   Windows batch wrapper. Keep npx offline on the existing path. Block browser network access
   as well as package fetching; test with outbound access denied. Use a new profile and output
   per diagram. Within the same deadline observe the owned Chromium process and its profile's
   `DevToolsActivePort` readiness marker, not the version probe. Record polling precision.
   If the split is unavailable, report it explicitly and withhold qualification. Clean up the
   whole owned tree on success, failure, cancellation or timeout. Never trust stale SVG files.
5. **Decide.** Use the [contract](contracts/validation.md) on the pre-switch revision.
   Keep comparison-only controls out of required runs. Remove them after evidence collection.
   Select the qualified path by platform in reviewed code, never via cached decisions or a
   failure-triggered retry. Remove unused legacy machinery if both qualify. Roll back a later
   regression by a reviewed revert with full validation, not a silent runtime switch.

## Temporary hosted benchmark

Use the existing Foundation CI `workflow_dispatch` with a default-false boolean
`benchmark_mermaid`. Only a separately authorized manual opt-in runs the extra matrix job
after successful dependency review and native checks. It uses the validated PR head, read-only
contents, no persisted checkout credentials and the native tool versions and job limits.
No required job depends on it. Leave `Project checks`, full validation and other events
unchanged. A local validator timer alone would omit the hosted cache transfers.

Bound each dispatch to two slots per OS, at most two jobs at once. Each slot runs one cold
pair then one warm pair serially on its own runner, reversing path order between slots.
Use [isolated keys and timed transfers](contracts/validation.md#hosted-benchmark-evidence)
before either platform qualifies. After measurement, retain sanitized evidence and the
measured revision; remove the input, job, benchmark cache steps and comparison switches
regardless of which platforms qualify.
