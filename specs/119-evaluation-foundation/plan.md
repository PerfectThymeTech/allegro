# Implementation Plan: Store callers, datasets and judges

**Branch**: `marvinbuss-119-evaluation-foundation` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md) | #119

## Summary

Add one module to the management app: item formats, one store class over the
existing `evaluation-control` and `evaluation-audit` containers, and one service that
checks roles and limits. Pages call the service directly. It exists only when
`CALLER_EVALUATION_STORAGE` is `enabled`, which no environment sets.

Evidence: {"track": "high-risk", "reason": "intentChanged, data, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because every version stores the name and ID of an editor without an expiry. It changes no role, grant, trust boundary or infrastructure. It is reversible: nothing uses the containers until #273 switches the setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for versions, conflicts, limits, roles, audit and the setting (missing, invalid, upgrade and rollback), then the required CI jobs.

Impact: none in any environment on merge. Once switched on, editors and testers see who saved a version, and that name stays as long as the version.

Rollout: none in this pull request. #273 switches the setting on, after the reviews below.

Success and failure checks: tests prove the module is absent without the setting, stops the start when it is invalid, and changes nothing on upgrade and rollback; a settings test proves that Terraform sets it in no environment.

Recovery: remove the setting and restore the reviewed fingerprint from before, then revert the pull request if needed. Both restore today's behavior. Stored items stay and are read by nothing.

## Technical Context

Python 3.15, Reflex, Pydantic and the async Azure Cosmos SDK, all already in
`code/management`. No new dependency. Tests use pytest with an in-memory container
that follows the Cosmos rules for batches and ETags. The app runs as one instance.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing management app and containers. No Terraform change.
- **II**: the service checks the role on every call, before it reads. Only made-up text; secrets
  are refused by the rules that already protect prompts. Refusals, logs and audit hold no content.
- **III**: `docs/architecture.md` and `docs/configuration-guide.md` change with the code.
- **VII**: storage failures count in the existing dependency-failure metric.
- **IX**: tests come first in each task, for normal, boundary and failure paths.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred review*.
- **XI**: clarify answers were decided by Copilot under the maintainer's standing
  instruction and are marked so. Implementation waits for approval.
- **XVI**: one store class, no interface layer for a second one, no API, no settings per limit.
- **XVII, XVIII**: no screen and no agent behavior changes.

## Design

**Service** (`services/evaluation.py`). `Actor` holds the user's key, name and the
two role flags; `actor_for(principal, manager_role, test_role)` builds it, so no page
repeats the role check. Every method takes the actor first:

| Method | Role | Result |
| --- | --- | --- |
| `items(actor, kind)` | editor or tester | items that aren't archived, newest change first |
| `counts(actor)` | editor or tester | number of items per kind |
| `versions(actor, kind, item_id)` | editor or tester | version, date, author, number of cases |
| `read(actor, kind, item_id, version=None)` | editor or tester | one version, the latest by default |
| `save(actor, kind, item_id, content, expected_version)` | editor | new version; 0 creates the item |
| `archive(actor, kind, item_id, expected_version)` | editor | archived item |

`save` and `archive` also return `audit_pending`. The page makes the item ID
(`new_item_id()`), so repeating a create is a conflict, not a second item.
A refusal is one `EvaluationRefused` with a fixed code (`forbidden`, `invalid`, `not_found`,
`conflict`, `archived`, `limit_reached`, `audit_pending`, `unavailable`) and, for `invalid`, pairs of field path and code.

**Order of a change**: check the role; validate; look for secrets; read the item and compare
the version; write the audit record of the previous change if it is missing; check
the judges of a caller and the number of items; commit; write the audit record.
One lock covers a change, because the item limits span several documents.

**Store** (`adapters/evaluation_store.py`). See [data-model.md](data-model.md).
One batch writes the new version and moves the item to it, on condition of the item's ETag.

**Wiring**. `settings.py` reads the setting, `live.py` builds the service as it
builds recordings, and `composition.py` sets `api.state.evaluation`. The issue names only `composition.py` and
`settings.py`; `live.py`, `adapters/azure_clients.py` (allowed containers) and `metrics.py` (one
dependency name) also need a few lines.

## Risks and deferred review

| Risk | Answer |
| --- | --- |
| A tester learns who works on the tests | Only the name is shown, never the ID. Without a role nothing is read |
| A name stays after the editor has left | Accepted for this increment. Versions never change, and #130 shows their author. #273 decides about removal before switching on |
| Audit records stay forever | Not needed. Recommended for #273: the expiry of the other audit containers, one Terraform value. The next change of an item would write its expired record again, so #273 checks that too |
| Storage or audit fails | Fixed codes, no partial version, and the missing record is written before the next change |
| Cost | None on merge. Once on, small documents in the existing serverless account; the limits bound their size |

**Deferred with the approval of this plan:** the independent privacy review of the editor data, to
#273, which @marvinbuss owns. He names an independent reviewer; owning it isn't reviewing it. Until that review is recorded there,
nobody sets `CALLER_EVALUATION_STORAGE` in an environment, grants an identity access to
`evaluation-control` or `evaluation-audit`, or writes data to them. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere:** the setting is absent, so no evaluation container is opened. Terraform doesn't know
the setting, and no app identity has a grant on these containers.

## Project Structure

```text
code/management/management_app/
├── models/evaluation.py            new: formats and limits
├── services/evaluation.py          new: roles, limits, versions, audit order
├── adapters/evaluation_store.py    new: Cosmos documents
├── adapters/azure_clients.py       two container names
├── composition.py, live.py         a few lines of wiring
├── metrics.py                      one dependency name
└── settings.py                     one optional setting
code/management/tests/
├── evaluation_double.py            new: in-memory containers, reused by later issues
├── unit/test_evaluation_models.py  new
├── integration/test_evaluation.py  new
└── unit/test_live_settings.py, unit/test_azure_clients.py, integration/test_live_composition.py
code/tools/tests/test_application_settings_contract.py    the setting is in no environment
docs/architecture.md, docs/configuration-guide.md
```

## Complexity Tracking

None.
