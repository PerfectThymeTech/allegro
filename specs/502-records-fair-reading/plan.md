# Implementation Plan: Records: fair reading, longest storage time and corrected documentation

**Branch**: `copilot/fix-fair-reading-storage-time` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

Small corrections in existing places. The console remembers the newest longer read of each person and ends the
older one. The runtime pauses every 10 records instead of every 100. The name of the starter leaves the server only
for editors. Three checks get the limits of 30 and 90 days. One test guards the start order, and
`docs/security.md` is corrected. The reasons are in [research.md](research.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security, privacy, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Each correction goes where the rule already lives, so no setting, route, dependency or stored field is added. A trial in a scratch copy ([research.md](research.md), R1) showed that an ended read frees its place and leaves no tab loading.

Checks: pytest for the console, the runtime and the tools, and Terraform's own tests with mocked providers, listed in [quickstart.md](quickstart.md). Then `ci.py check` and `ci.py test`. In CI the jobs behind `Project checks` run the same.

Flow: A person opens Conversations, changes a filter, tries again or asks for 50 more. Their older longer read ends and the new one runs. The older tab then shows the message it already has for a failed list, number or next page, and its button starts a new read when the person wants it.

Layout: No new element. The Last conversation panel shows four facts to editors and three to testers, in the same grid. The Conversations page doesn't change.

Reading order: Caller, Live version, Started and, for editors, Started by. The facts stay one description list, so a screen reader hears no empty entry.

Accessible use: The messages, their buttons and the way they are announced are the ones the pages have today. The focus doesn't move when a read is ended.

Impact: A second Conversations tab of the same person ends the read of the first. Testers lose one fact. An environment file with a longer storage time is refused; `int` has exactly the limits, so nothing changes there. No stored data changes.

Rollout: Merge, then the normal deployment of the runtime and the console, in any order. Neither needs the other's change.

Success and failure checks: The event `conversations.read` with `failure` counts ended reads too, so a few of them are normal with several tabs. The warning `record_settings_invalid` of the runtime and a failed check of the environment show a storage time above the limit.

Recovery: Revert the commit of the area and deploy again. Nothing stored has to be moved or repaired.

## Technical Context

Python with Reflex (console) and FastAPI (runtime), Terraform with mocked providers, pytest. No new dependency.

## Constitution Check

Checked before and after the design; no violation.

- **I, IV, VIII**: no new service or resource. The runtime can't see the person, so the limit per person is in the
  console.
- **II**: the server decides who gets the name, not the page. The person is the id from the signed-in session. It is
  never logged and never sent to the browser.
- **III**: every document that names the old behavior changes in the same task as the behavior.
- **VII**: no new event, and no new field in an existing one.
- **IX**: the tests come first in each task and fail without the change.
- **X**: Standard, as the issue decides. No permission is added and no data is handled in a new way; the changes only
  narrow what is possible. The harness puts them on its high-risk track, so its documents exist, and threats,
  failures and cost are below.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and they are marked so.
  Implementation waits for approval.
- **XVI**: one small class for the running read, and one number per limit.
- **XVII**: see *Reading order* and *Accessible use*.

## Design

### Console: one longer read per person (US1)

In `code/management/management_app/state/conversations.py`:

- A **turn** is one whole load of the page (the list, then the number) or one "Show 50 more".
  `ConversationsServices` keeps the newest turn of each person. Starting a turn ends the person's older one.
- An ended turn stops its running read and refuses its later reads. The code that handles a failed read today then
  shows the message. Only the read itself can be ended, never a change of the page's state.
- `load()` while the same tab still reads: it ends the running read, and the loop that is already there reads again
  with the new filters. The dropped read shows no message.
- The entry of a person disappears with their turn, so nothing grows.
- Reads of revisions that several people share go on when one turn ends.

In `state/overview.py`, `OverviewServices` gets `person(sid, token)`. It checks the roles as `authorize` does and
returns the id of the signed-in person. `composition.py` passes it to `ConversationsServices`, and so do
`tests/editor_app.py` and the unit tests.

The Overview, live now, a single record and the export don't take a turn.

### Runtime: more pauses (US1)

`_rows` in `code/backend/src/caller_runtime/adapters/record_repository.py` gives other work a turn every 10
records, not every 100. The lists, the numbers and live now go through it.

### Console: the starter's name (US2)

`_read` in `state/caller_try.py` already gets the signed-in person on the server. `_shown` fills in the name only
when that person is an editor, and an empty text otherwise. `components/caller_try.py` leaves the fact out when the
text is empty.

### Storage time (US3)

The limits are in the [contract](contracts/storage-time.md). They go into the validation in `variables.tf`, into
`_record_ttl` and its two callers in the runtime's `settings.py`, into the options in `composition.py` and into
`settings_complete` in `check_environment.py`. The runtime keeps its way of handling an invalid value.
`record_repository.py` stays able to read stored records with a longer time. Zero, negative values and fractions stay
refused in all three places.

### Start order (US4)

A test in `code/tools/tests/test_application_settings_contract.py` reads `depends_on` of the module `runtime_app` in
`container_apps.tf` and expects `module.data_store`. It also expects the container of the records and the runtime's
role and assignment in the module `data-store`, because only then does the dependency cover them.

### `docs/security.md` (US4)

- **Collection**: the id of a record is the id of the stored text conversation, or of the voice session. The entry of
  an evaluation run or a try holds this id too. The schema allows `runId` and `itemId`, but the console doesn't send
  them.
- **Deletion**: besides the two model items, the list of recently ended text conversations has no expiry. Each of its
  up to 100 entries holds the conversation's id, an order number made from the start time, and the time until which it
  counts (22 seconds after the end). There is no content. An entry that no longer counts leaves the list when a later
  test conversation ends, so the last ones can stay for a long time. The section also says that 90 and 30 days are the
  longest times that can be set, not only the defaults.

## Threats, failures and cost

| Risk | Answer |
| --- | --- |
| One person ends another person's read | The key is the person's id from the session on the server, never a value from the browser |
| Two tabs keep ending each other's reads | Nothing repeats by itself |
| An ended read keeps its place at the runtime | Ending it closes the connection, and the runtime then frees the place, as `test_four_shared_read_slots_and_disconnect_cleanup` proves today |
| All four places are taken anyway | Still possible when one person, the Overview, an export and a second person read at the same moment, but no longer through one person's tabs. More places are out of scope |
| A tab is closed, or the person signs out, while it reads | The read ends by its deadline of 10 seconds, or earlier when it finishes or the person starts a newer one. Then the place is free |
| The name reaches a tester's browser although the page hides it | The server doesn't send it, and a test checks the state of the page |
| Someone sets a longer storage time | Refused before the deployment. If it reaches the runtime anyway, nothing is recorded and the check fails |
| Cost | None. Reads take as long as before ([research.md](research.md), R2) |

## Project Structure

```text
code/management/management_app/         state/conversations.py, state/overview.py, state/caller_try.py, components/caller_try.py, composition.py
code/management/tests/                  unit/test_conversations_state.py, unit/test_overview_state.py, unit/test_callers_state.py, browser/test_callers.py, editor_app.py
code/backend/src/caller_runtime/        adapters/record_repository.py, settings.py, composition.py
code/backend/tests/unit/                test_record_repository.py, test_live_settings.py
code/infra/terraform/app_environment/   variables.tf, tests/records.tftest.hcl
code/tools/                             scripts/check_environment.py, tests/test_check_environment.py, tests/test_application_settings_contract.py
docs/                                   security.md, management-frontend.md, runbooks/conversation-records.md, runbooks/monitoring.md
```
