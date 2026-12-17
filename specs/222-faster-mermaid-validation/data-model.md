# Full validation observations

These are logical fields for one invocation, not persistent records. No schema migration,
workspace handoff or comparison database is needed.

| Field | Constraint |
| --- | --- |
| `Run.result` | One full discovery in sorted order. Success only after all documents and SVGs pass; counts reflect this corpus. Failure or cancellation terminates without success. |
| `Diagram.location` | Repository-relative document, one-based opening fence line and zero-based global index in discovery order. Duplicate bodies remain distinct. |
| `Observation.timing` | One phase of this run or diagram. Finite nonnegative elapsed milliseconds from a monotonic clock, or null for missing boundaries. Distinguish unavailable from failure. |
| `Failure.context` | Fixed category, known document and applicable diagram location only. No fabricated location or child text. |

The invocation's output stream groups its records. An unavailable observation is not a
validation state. Never persist observation data for use in a later run.
