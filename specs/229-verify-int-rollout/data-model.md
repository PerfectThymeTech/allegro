# Synthetic evidence model

All records are local to one invocation. No deployment files, credentials or persistent state.

| Record | Fields and invariants |
| --- | --- |
| `Case.binding` | Fixed candidate commit, run number and attempt, UTC start and expected runtime and management pins (repository plus tag or digest). Only the built-in case defines these values. |
| `Case.later_failure` | Explicit simulated later check result, independent of image comparisons. Missing is not success. |
| `Replay.samples` | Independently labelled synthetic observations for that exact binding. Validate before use, including every page and named read. Reject mixed cases, missing fields, superseded attempts, times before start, backwards time or samples beyond 300 simulated seconds. Never use the machine date to age a fixture. |
| `App.snapshot` | Logical app, latest health, template comparison, completeness, explicit zero-weight rows if present and final recipients from the existing selector. Never infer history from age or absent rows. |
| `App.recipients` | Each recipient has a local label, full observed image, integer share (1–100), boolean activity, health and fixed reasons. Apply [FR-003](spec.md#functional-requirements) across all pages. |
| `Report.result` | Safe projection of the reviewed case and final app observations. Keep the simulated deployment result distinct from the image comparison. No raw checker details. |

Health polling and stale traffic share one simulated clock. A complete snapshot
at the deadline may pass. A retry replaces the app's snapshot, never unions
pages across attempts. Denied, truncated, malformed or conflicting reads fail
the case even if a later sample looks healthy. Treat conflicting fields within
an observation as invalid, not changes between legitimate retry samples.
Discard partial recipient lists. Show unavailable values explicitly; never
invent a recipient or reuse a previous successful row.
