# Management draft contract v1

Internal to the synthetic test composition; absent from deployed routes.
Use the same guarded in-process request path as configuration. Resolve scope
from trusted deployment and session, never a request's owner, environment or
document ID. Require a current editor decision on every read and mutation,
including retries and socket events; recheck before commit. Verify origin,
session binding and CSRF for writes. Deny testers, runtime and peer access.
Use private no-store responses. On revocation invalidate open views and
in-flight responses, without deleting persisted work.

Compatibility: additive and internal; no deployed route registers `/draft/v1`, and the existing configuration API, `If-Match` rules and publication responses keep their shape.

| Operation | Input | Owner-only result |
| --- | --- | --- |
| `GET /draft/v1` | No selector | Saved view or live when absent, opaque owner version, exact live ETag, base, live number + 1, differences and update requirement |
| `GET /draft/v1/review` | Current session | Same versioned summary, warnings, blockers, required confirmations and conflict preview from [three-way comparison](../data-model.md) |
| `PUT /draft/v1` save | Operation ID, owner version, observed live ETag and either editable graph fields or conversation settings | Combine with untouched saved section, validate and return committed view; never publish |
| `PUT /draft/v1` discard | Operation ID, owner version and explicit confirmation bound to one target or all | Updated view, never a live mutation |
| `PUT /draft/v1` update | Operation ID, owner version, exact reviewed live ETag and choices keyed by conflict | Rebased view or newly required review; no partial application |
| `PUT /draft/v1` publish | Operation ID, reviewed owner version, exact live `If-Match`, existing explicit rules/voice confirmation when required | Publish server-held contents only. Return committed number and audit status; never reserve a number in advance |

Use a closed command schema. Reject wildcard, missing or stale preconditions;
never substitute the latest version. Under draft mode prevent direct editor
publication bypassing review. The [shared publication marker](../data-model.md#shared-publication-marker)
also guards independent maintenance publishes without giving them draft access.
On mismatch reload and review again; do not reuse stale choices or confirmation.
Keep existing publication checks, including
secret detection, unreachable-community warnings and invalid-community blockers.
Only the service may intersect the saved owner's keys with unexpired peer keys
in the same tenant and environment. Return matched **own** targets only, never
peer identity, count, values or arbitrary target probes.

Use existing problem responses: deny unauthorized requests without disclosing
existence; stale versions require reload (409); invalid input or missing choices
return safe field codes. On dependency failure do not claim a save. If commit
is uncertain, reconcile the operation before retry. A known commit with audit
pending is success. Correlate outcomes using fixed codes and identifiers only;
exclude payloads, summaries, conflict values and exception bodies from logs.

### Capacity refusal ([FR-009](../spec.md#functional-requirements))

In the synthetic host only, a save, discard, update or publish that would
create a new receipt while 24 unexpired receipts are pending, across all
owners, returns the existing 503 problem (`configuration_unavailable`). It
writes nothing, and the response discloses no count, owner, operation or
cause. Both editors show one "temporarily unavailable" message for any draft
503, with guidance to reload and check saved changes before trying again,
because the same 503 can also mean an uncertain commit.

- **Precondition checks come first.** A request that would otherwise fail
  them keeps its 409 or validation problem.
- **Committed operations keep today's results.** A retry of a committed
  action is never refused for capacity and never applied twice.
  Reconciliation by operation ID returns the committed result, a stale client
  retry keeps its 409 and reloads, and audit-pending success never becomes a
  503.
- **No new surface.** No route, field or status is added. Host attribution
  recovery has no request surface.

## Shell and editors

Refresh on load, accepted changes, reload and review; no polling. Keep unsaved
input distinct from saved changes and never label a failed edit saved. Clear
session state at exit. Markers expose each owner's kind, key, before/after and
accessible changed text. Use a non-color indicator in existing editors, not
new page designs. Hide empty controls. Otherwise use the existing header slots:
**Draft R14 · 4 changes** (singular for one), then **Review and publish**.
Shorten the visible pill on narrow screens but retain its accessible name.
Supply the provisional badge only if Releases is registered.

Both triggers open one labeled dialog. Announce changed counts, stale state,
errors and nonblocking overlap. If outdated, present update and labeled
mine/live choices before publication. Require a fresh review after update.
Confirm discard scope and sensitive publication explicitly. Support keyboard
navigation, visible focus, Escape to cancel and focus return to the opener
or a stable heading when it disappears. Test both themes at narrow width.
