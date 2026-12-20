# Synthetic evidence model

All records are local to one invocation. No deployment files, credentials or persistent state.

| Record | Fields and invariants |
| --- | --- |
| Reviewed case | Fixed candidate commit, run number and attempt, UTC start, expected runtime and management pins (repository plus tag or digest), later check outcome. Only the built-in case defines these values. |
| Replay | Independently labelled synthetic observations for that exact candidate, run, attempt, pins and time window. Validate the binding before use, including every page and named read. Reject mixed cases, missing fields, superseded attempts, times before start, backwards time or samples beyond 300 simulated seconds. Never use the machine date to age a fixture. |
| App observation | Logical app, latest health, template comparison, completeness, explicit zero-weight rows if present and final recipients from the existing selector. Each recipient has a local label, full observed image, share, active flag, health and fixed reasons. Never infer history from age or absent rows. |
| Report | Safe projection of the reviewed case and final app observations. Keep the simulated deployment result distinct from the image comparison. No raw checker details. |

Health polling and stale traffic share one simulated clock. A complete snapshot
at the deadline may pass. A retry replaces the app's snapshot, never unions
pages across attempts. Denied, truncated, malformed or conflicting reads fail
the case even if a later sample looks healthy. Treat conflicting fields within
an observation as invalid, not changes between legitimate retry samples.
Discard partial recipient lists. Show unavailable values explicitly; never
invent a recipient or reuse a previous successful row.
