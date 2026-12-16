# Validation data model

All records are local to the tooling. No service storage or migration is involved.

The constrained fields below are logical names, not new public types.

| Record | Identity and fields | Invariants |
| --- | --- | --- |
| `Package.identity` | Lock path, package name, exact version, approved origin, integrity digest | Check every package, including nested versions. A missing digest or a mismatch against newly fetched bytes is fatal. |
| `Downloads.key` | Cache schema, OS, CPU architecture, exact Node version, lock digest | Only verified package bytes persist. An absent, unavailable, incompatible or corrupt set means cold preparation, not a pass. |
| `Renderer.identity` | Job-local directory, current lock digest, CLI version and resolved entry | Created once, used only by this run, then discarded. No credentials in the handoff. |
| `Document.references` | Repository-relative path, titles, heading fragments and local references | Discover and check all documents even when the render set is empty. |
| `Diagram.location` | Document path and one-based opening fence line; stable discovery index | Identical source at two locations means two renders. Preserve original indices when filtering. |
| `Run.identity` | Revision, pair ID, path (existing or candidate), OS, architecture, cache state, tool and browser versions, scope | Partial runs cannot establish parity or speed. Never mix cold, warm or platform identities. |
| `Observation.timing` | Run, phase, optional diagram identity, elapsed time, outcome and safe error category | Monotonic durations are non-negative. Missing or interrupted phases are not zero-duration successes. |
| `Comparison.pairs` | One platform and cache state, paired runs, timings, counts, results and resource costs | Compare by location, not just totals. A platform needs two complete qualifying comparisons. |

Preparation moves from unverified to verified or failed. Each selected diagram moves from
pending to started to passed (only after SVG validation) or failed. Failures stop the run
and trigger cleanup. Only a complete full run can report full verification. A local tool
fingerprint records input identity only, never validation outcomes.

Keep temporary profiles, logs and installed trees outside the download set. Publish only
sanitized comparison records and aggregate costs; discard transient state on exit.
