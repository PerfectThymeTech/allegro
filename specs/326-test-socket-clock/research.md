# Research: A small clock correction doesn't end a test session

A throwaway prototype and probe, neither of them committed, ran the end-to-end
journey through both applications on 2026-12-28 and moved the system clock back
at chosen points. The allowed skew was one second.

## Does the steady clock fix it?

**Decision**: yes, together with the admission deadline below.

| Steps | Current code | Prototype |
| --- | --- | --- |
| 1, 20, 500 and 900 ms; before connecting or during the session; on either application or both | Most fail, see the table in the [spec](spec.md) | Session completes, no log entry |
| 1500 ms, same places | Fails | Closes with 1008, one log entry |

## Why isn't the clock alone enough?

**Decision**: the runtime takes the earlier of the signed admission deadline and
its own start plus ten seconds.

**Why**: the deadline comes from the management application's clock and the start
from the runtime's. `TestSlot` requires at most ten seconds between them, so a
runtime behind by more than the time since the ticket fails with
`invalid_conversation_deadlines`. The browser sees `upstream_unavailable`.

**Alternative**: allow the skew in `TestSlot`. Rejected, because the limit could
then exceed ten seconds.

## What does the prototype not show?

- The management unit and contract tests had 4215 passes and 11 failures. The
  failures name files that the copied folder lacked, but weren't compared with
  the unchanged code.
- The backend tests didn't finish in the prototype.
- The probe doesn't prove that the clock caused the CI failure.

The implementation runs the project's complete checks.
