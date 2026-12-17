# Full validation diagnostic contract

Proposed for `code/tools/scripts/verify_docs.py` after approval. This contract does not
describe the broader pilot implementation still present in the draft.

## Input and defaults

Use the existing no-argument command. Only the exact process setting
`MERMAID_DIAGNOSTICS=1` requests extra output. Unset, empty, malformed and obsolete
settings leave the existing full command and output unchanged. No workflow sets it.
No candidate, partial, comparison or preparation-only mode. Old pilot options and
leftover files must never select another path, skip validation or initiate a transfer.

## Output and failure

Keep the ordinary prepare/start/pass events and sole successful `documentation_verified`
summary with `documents`, `rendered_mermaid_diagrams` and `browser_version`. With diagnostics,
add newline-delimited JSON events per [model](../data-model.md):

| `documentation_timing` phase | Boundary |
| --- | --- |
| `documents` | Discovery through title, reference, fragment and fence checks |
| `preparation` | Existing browser selection, probes and renderer version preparation |
| `rendering` | Wall time for the full sequential diagram loop including SVG checks |
| `total` | Entry through completion or failure, not a sum of nested phases |
| `launcher`, `browser_startup`, `render`, `svg` | Per fence: launcher to observed browser start, start to readiness, readiness to exit, then fresh SVG validation |

Include `phase`, `elapsed_ms`, `outcome` (`passed`, `failed` or `unavailable`) and
`document`, `line`, `diagram_index` for diagram phases. Report polling precision on
startup. If a boundary is unobserved, report null and `unavailable` for dependent
intervals, never a probe time or estimated split. Keep measured outer durations.
On failure report entered phases through interruption; omit work never attempted.

Emit `documentation_failed` in diagnostic mode with `category` and applicable location
for document, preparation, launcher, renderer, timeout, cancellation or SVG failure.
Keep the original nonzero outcome even if timing is incomplete. Use controlled codes
and JSON escaping, not exception strings, absolute paths, source, process arguments,
registry addresses, endpoints or child output. Never reuse output or retry to obtain
a timing. Clean up only owned processes. The existing 300-second renderer deadline
includes observation time.
