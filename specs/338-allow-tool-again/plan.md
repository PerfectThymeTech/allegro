# Implementation Plan: Allow a tool again after it was turned off, removed or changed

**Branch**: `copilot/feature-allow-tool-again` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

Publishing carries the three stored lists of blocks over unchanged instead of adding to them. What the
published revision allows is already checked on every call, so nothing else has to change for editors.
Managers get one read of the blocks and one action that lifts chosen ones, beside the action that sets them.
First, tests prove that the check against the published revision refuses every case that the lists cover today.

For the security review: [Design](#design), [Threat analysis](#threat-analysis) and
[Review and approval](#review-and-approval) below, with the [contract](contracts/security-blocks.md).
See also [decisions](research.md), [data](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because a rule that refuses tool calls for good goes away and blocks can be lifted. It is the smallest fix that the issue describes: no new role, no origin for each entry, no conversion of stored blocks, no new setting, dependency, Azure resource or Terraform.

Checks: the targeted tests in [quickstart.md](quickstart.md), then `ci.py check` and the required CI jobs. The proof for FR-003 comes first and runs with empty lists, so no stored block can hide a gap.

Impact: editors can allow a tool again by publishing. Turning a tool off is no longer a lasting block, so a security decision needs the security interface. Tools that earlier publications blocked stay blocked until a manager lifts them. In `int` nothing changes for calls, because the reviewed catalog is empty there. A publication writes the same three documents as today. A read costs one point read, and a lift one batch of two writes, so there is no noticeable cost.

Rollout: merging deploys nothing, because `int` runs the images whose tags are pinned in `code/infra/environments/int/int.tfvars.json`, and the deployment starts by hand. The separate change of these tags is the checkpoint, and it names the reviews of this feature. The read and the lift work as soon as the image runs, because they have no switch. Tools stay inactive in every environment, because `live.py` starts with an empty reviewed catalog. A test proves that this application refuses to publish a tool and refuses its calls, also after a block was lifted. Before tools are switched on for real data, before anybody else gets access and before any other environment, people review this change (#297).

Success and failure checks: tests prove that one publication allows each case again, that no publication changes a block, that a lift needs the manager, the current version and the browser proof, that a refused lift changes nothing, that every lift has exactly one audit record, that a missing or unreadable record refuses every call, and that an older image beside this one loses no block and no record.

Recovery: set the block again with the existing `PUT`, which works at once. To undo the change, deploy the earlier image. It reads the permission record, whose form stays the same, and it stores blocks again at the next publication. It doesn't know the audit record of a lift. So first stop lifting, then deliver the pending records, and only then go back (*Recoverable Security Audit* in `docs/runbooks/capabilities.md`). Never edit stored records by hand.

## Technical Context

Python 3.15, FastAPI, Pydantic and Reflex in `code/management`, all in use already. Storage: the
`security-authority` document and the audit outbox in the configuration store of Cosmos DB, and the audit
store. The runtime (`code/backend`) doesn't change. Tests use pytest with the local repository, the Cosmos
double and Playwright. Limits stay: 128 KiB for the permission record, 10 seconds for a request of the
security interface, three attempts for a call.

## Constitution Check

Checked before and after design. One point needs the approval: X.

- **I, IV, VIII**: existing application and storage. No Terraform.
- **II**: every decision stays on the server. A missing record, an unknown block and an old version all refuse. Logs and audit records hold identifiers and outcomes only.
- **III**: each task changes the documents and page texts that it makes wrong, and the diagram.
- **VI, VII**: existing limits, spans and the metric route `revocations`. No new telemetry field.
- **IX**: the proof comes first, then tests before code in each task.
- **X**: Enhanced. See [Review and approval](#review-and-approval).
- **XI**: the clarify answers name who decided them. Implementation waits for approval.
- **XVI**: the check, the sign-in, the version rule and the audit flow are reused. Code that only served the warnings goes away.
- **XVII**: see [Pages](#pages). **XVIII**: no agent changes.

## Design

### The check that remains

`CapabilityPolicy.authorize` doesn't change. For every call it looks at two revisions, the one that the
conversation started with and the published one. In both, the agent, its community, the tool and its
connection must be on, the agent must have the action, the reviewed catalog must permit tool and
connection, and the input must fit all constraints. Destination and connection must be the same in both, and
only output fields that both allow are returned. In addition, no stored block may cover the call.

| Change in the published revision | Refused by |
| --- | --- |
| Tool off or removed | the tool must exist and be on |
| Connection off or removed | the connection must exist and be on |
| Assignment or action removed | the agent must have the action |
| Constraints changed | the input must fit the old and the new ones; a new conversation starts with the new ones |
| Agent or its community off or removed | both must exist and be on |

The first task turns this table into tests, with empty lists, through the policy and through the gateway. If
a case isn't refused, work stops and the design comes back for approval.

### Publishing

`publication()` in `services/configuration_publication.py` takes the three lists and `policyVersion` from the
stored record as they are. A first publication starts with empty lists and version 1, also when a tool is
off in it. The comparison with the earlier revision goes away.

The record is still written in the same batch as the revision and the pointer, conditional on its version.
This stays on purpose: the write gives the record a new ETag. The gateway reads the record first and
the revision second, and it admits a call only under the ETag that it read. A publication in between
therefore makes the gateway check again. Without this write, a call could go out under the revision before.
A block that is set or lifted while somebody publishes isn't lost for the same reason: the publication
notices the new ETag and tries again with the current record.

### Reading and lifting

Both are in `api/capabilities.py` beside the `PUT`, with the sign-in `require_manager`. The
[contract](contracts/security-blocks.md) has the details.

- **`GET /v1/security/revocations`** returns the three lists, `policyVersion` and the ETag. It doesn't say who changed them.
- **`POST /v1/security/revocations/lift`** takes the same body as the `PUT` and removes exactly these entries. An empty request, or one with an entry that isn't blocked, is refused as a whole. It shares the handler of the `PUT`: `If-Match`, CSRF, time limit, audit delivery and answer.

`authority_change` in `adapters/configuration_repository.py` gets the removal as a third kind of change. It
raises `policyVersion`, like setting a block, so the ID `audit-security-<policyVersion>` stays unique. The
audit record has the action `security.lift` and the reason `block_lifted`, and it is written in the same batch
as the permission record. It names the lifted entries in the optional field `lifted_blocks`, with the three lists
of the request, whose body is limited to 64 KiB. The new path is added to the two lists of allowed paths (`composition.py`,
`reflex_security.py`) and to the metric route `revocations`.

### Studio

The two warnings go away, in `pages/studio_inspector/tools.py` and `manage_tools.py`. The value `published` of
a tool row and `_published` in `state/agent_tools.py` only decided about the first one, so they go too. The
states of tools, **Blocked** included, stay.

## Pages

Flow: Studio → agent → **Tools** → change a tool → publish → the row shows its state as before, and no longer **Blocked** because of the publication. Lifting has no page.

Layout: Two notes go away: above **Remove from agent** in an open tool row, and at the top of **Manage tools and connections**. Nothing takes their place.

Reading order: In an open row the constraints are followed by **Remove from agent**. In the dialog the description is followed by an error, if there is one, and then the tools.

Accessible use: No control, name or focus order changes. Only the two notes are no longer read out.

## Diagram

Diagram: `docs/runbooks/capabilities.md` gets a Mermaid flowchart: publishing changes the published revision, managers set and lift blocks, and each call is checked against both revisions, the blocks and the reviewed catalog. The sequence of the audit there names lifting as well.

Diagram index: `docs/runbooks/README.md` names the diagram in its row for that runbook, and *Tools tab* in `docs/configuration-guide.md` links to it. The repository has no separate index for product diagrams.

## Threat analysis

What is protected: that an agent makes only tool calls that a person has allowed, and that a security
decision lasts. Trust boundaries: browser to console, runtime to gateway, console to Cosmos DB.

| # | Threat | Control | What remains |
| --- | --- | --- | --- |
| T1 | A tool that is off can still be called, because the stored block is gone | The check against the published revision, on every call. Proven first for each case, with empty lists | None known |
| T2 | A call goes out under the earlier revision while somebody publishes | Publishing still renews the ETag, and the call is admitted only under the ETag that was read. Tested with a publication between check and admission | A call that was admitted just before may finish, as today |
| T3 | Publishing removes or overwrites a security block | The lists are copied from the stored record. A conflict reads it again. Tested with a block set during a publication | None known |
| T4 | An editor lifts a security block | Editing, publishing, setting and lifting are the same role. New roles are out of scope. Lifting is a separate action, never part of publishing, and audited | A person with this role, or their stolen session, can lift. **For the reviewer** |
| T5 | A foreign page triggers a lift in a manager's browser | The same proof as for the `PUT`: session cookie, `X-CSRF-Token` and origin. A manager's own access token needs no such proof, because no browser sends it by itself | As for all changes in the console |
| T6 | A tester, the runtime or an application token reads or lifts blocks | `require_manager` for both. Tests with these identities | None known |
| T7 | Two managers, or an old view, lift the wrong thing | `If-Match` with the current ETag: 428 without, 412 with an old one | None known |
| T8 | A typing error looks like a success | An entry that isn't blocked refuses the whole request | The answer doesn't name the entry; the runbook says to read first |
| T9 | Lifting allows more than the published revision does | Lifting only removes entries. The check and the reviewed catalog still decide | None known |
| T10 | A tool ID is used again for another tool | The reviewed catalog must permit the new definition, and a running conversation also needs the same connection and destination | None known |
| T11 | Lifting can't be traced | The audit record is written in the same batch or the lift fails. Late delivery shows as `pending` and is recoverable. Refused attempts are audited | None known. The record names the lifted entries, as the security review asked |
| T12 | The permission record is missing or damaged | Every call, read and lift is refused, nothing is written | Calls stay refused until it is repaired |
| T13 | People rely on **Off** as a security measure | The guide and the runbook say that a security decision needs a block | A later publication, also of a restored older version, can turn the tool on again. **For the reviewer** |
| T14 | Blocks leak through logs or the read | The read returns identifiers to managers only, with `no-store`. Logs have route and outcome | Managers see the identifiers of all agents, which they can already edit |
| T15 | A conversation regains a tool | Only if its own revision and the published one both allow it, and nothing blocks it | Accepted in the issue |
| T16 | An older image runs beside this one, or again after going back | It reads the permission record and stores blocks again when it publishes, so it refuses more, never less. It can't read the record of a lift and leaves it as it is. Tested with a record from before the change, with a block of an older publisher next to a new one, and with an unknown audit action | Tools can be blocked again until a manager lifts them. Records of lifts wait until this version runs again, so the runbook says to stop lifting and to deliver them before going back |

Failures: if Cosmos DB can't be reached, the answer is 503. After an error or a time limit the change may
still have been stored, so the runbook says to read the blocks before trying again. A second lift with the
old version then gets 412 and does nothing.

## Review and approval

- **Before the approval (Q4).** An independent review agent that has no part in the design or the code
  reviews this design for security. @marvinbuss starts it and records the result on the pull request. The
  approval waits for it, and findings are handled before that. The [result](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216907976):
  acceptable with two additions, which are in this plan (T11 and T16).
- **What constitution X allows.** *One person in `int`* lets a review agent do deferred reviews. It
  belongs to the exception for increments that stay inactive. Tools stay inactive everywhere, but the read
  and the lift can be reached in `int` as soon as the image runs, and publishing stops storing blocks there.
  With an empty catalog neither can allow a call. The approval has to accept this openly.
- **What stays due.** The review by people before anybody else gets access, before tools are switched on for
  real data and before any other environment. It goes on the list in #297.
- **T4 and T13** are the points where the design accepts a risk. The review accepted both.

## Project Structure

```text
code/management/management_app/
├── services/configuration_publication.py            # lists are carried over
├── services/audit.py                                # record of a lift
├── adapters/configuration_repository.py             # the removal, and its record
├── api/capabilities.py                              # read and lift
├── models/permissions.py                            # error for an entry that isn't blocked
├── composition.py, reflex_security.py, metrics.py   # the new path
├── pages/studio_inspector/{tools,manage_tools}.py   # warnings go away
├── state/agent_tools.py, services/agent_tools.py    # the value behind the warning goes away
└── live.py                                          # unchanged: empty reviewed catalog
```

Documents: `docs/configuration-guide.md`, `docs/security.md`, and in `docs/runbooks/` `capabilities.md`,
`configuration.md`, `configuration-updates.md` and `README.md`.
