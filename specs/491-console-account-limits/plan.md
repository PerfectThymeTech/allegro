# Implementation Plan: Limits per account, and removing saved evaluation content

**Branch**: `copilot/feature-console-limits-per-account` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

The list of unfinished sign-ins drops its oldest entry instead of refusing. One account can have 20 finished
sign-ins, 100 connections and 500 remembered pages. Closed pages are forgotten once Reflex has no state for
them any more. The runbook gets one section on removing a dataset, judge or simulated caller. The reasons are
in [research.md](research.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, data, access, security, privacy, destructive, irreversible", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: The lists, limits and clocks exist already in `security.py` and `reflex_security.py`. This changes when an entry leaves them, and counts them per account. No timer, dependency, setting, service or Terraform. The runbook uses the access and tools that its section on audio clips uses.

Checks: pytest for the tests in [quickstart.md](quickstart.md), then `ci.py check` (Ruff, types and the other static checks) and `ci.py test`. In CI the application jobs behind `Project checks` run the same.

Impact: Active for everyone with the next deployment of the management app. Normal use stays far below the limits of one account. A 21st browser of one account signs out its first one. An account that opens more than 500 pages within the time a state is kept has to wait. The runbook changes nothing by itself.

Rollout: With the normal deployment of the management app, in any order with the runtime. The lists are in memory and start empty, as at every restart. #483 merges first.

Success and failure checks: A full list still lets a person sign in, a closed page is forgotten, and an account at its limits doesn't stop another one. After a deployment, the event `auth.sign_in` with the reason `capacity` shows that finished sign-ins reached the total; it must not appear in normal use. Refused pages leave no log entry, as today: people would report a page that doesn't connect.

Recovery: Deploy the previous image, or revert the commits. The code changes nothing that is stored. An item that was deleted with the runbook comes back only from the continuous backup, while that goes back far enough.

## Technical Context

Python 3.15, Reflex 0.11.0 with its state manager in memory, FastAPI and MSAL 1.39.0, all in use already. One
container with 1 GiB. Evaluation items are documents in Azure Cosmos DB. Tests use pytest with clocks that the
test sets.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and image. No Terraform and no new service.
- **II**: an account can't take over a page of another one, before and after this change. Nothing new is logged.
- **III**: the documents change in the same commits as the code.
- **IX**: tests come first in each task and fail without the change.
- **X**: Standard. The code adds limits, gives nobody more access, stores and deletes nothing, and can be
  reverted. The runbook describes a deletion that can't be undone, but merging it deletes nothing and grants
  nothing: every use needs its own approval and access. The harness asks for high-risk evidence because of the
  facts in the spec, so threats, failures, cost and recovery are below. The approval question names this choice.
- **XI**: Copilot decided the clarify answer under the maintainer's standing instruction, and it is marked so.
  Implementation waits for approval.
- **XVI**: no new class or module. Counting goes through the existing lists.

## Design

The fields and rules are in [data-model.md](data-model.md).

### Sign-ins (US1)

`create_auth_router` in `security.py`:

- It gets a `clock` with `time.monotonic` as default, so that a test can set it.
- `/auth/login` refuses only when 100 requests wait for the sign-in service. Before it adds an entry, it drops
  the oldest until there is room. All entries live 300 seconds, so the oldest is also the first one to expire,
  and the clean-up stops at the first valid entry instead of reading all 10,000.

`MsalCodeFlow` in `adapters/entra_oidc.py`:

- An unfinished sign-in keeps only the data of its flow. `finish` builds the MSAL application again with the
  factory, inside the same background job and the same five seconds.

`SessionStore.issue` in `security.py`:

- When the account (tenant and actor) has 20 sign-ins, its first ones end until 19 are left. This comes before
  the check of the total, so it also works when the total is reached. An open page of an ended sign-in stops at
  its next event, as after signing out. Signing in again in the same browser replaces its own sign-in first,
  as today.

### Pages (US2, US3)

`ReflexEventGuard` in `reflex_security.py`:

- For each remembered page it keeps the account and the time of its last connect or disconnect. It uses the
  clock of the session store, which is wall time like Reflex's own.
- `connect` checks origin, sign-in and token as today. Then it forgets every page that has no connection, was
  last used longer ago than `get_config().redis_token_expiration`, and has no state in Reflex any more. Then it
  checks the owner, the totals and the limits of the account.
- A limit of an account gives the same refusal as the totals today: the page doesn't connect, and nothing is
  logged.
- `install_reflex_security` tells the guard how to ask Reflex which states it still has. The guard compares
  hashes, and asks only when a page is due. When Reflex keeps its states in another way than in memory, no page
  is forgotten, because forgetting one too early is the dangerous side.

`DraftEventGuard.connect` removes the page of a denied person if it wasn't known before. Today it compares the
number of pages, which no longer works when `connect` also forgets pages. It will look at the known pages
instead. `LiveDraftGuard`, which #483 adds, uses the same `connect` and needs nothing.

### Runbook (US4)

A section "Remove a dataset, judge or simulated caller" in `docs/runbooks/evaluation.md`, next to "Audio clips":

1. **Access**: approval for each use, a named person, and temporary data access of their own, from a host that
   reaches the private endpoint: write access to the container `evaluation-control`, and read access to
   `evaluation-records` only for the query that shows whether a run is open or still to be scored. Without it
   nobody could check that no run needs the item. Both have an end date and end with the work.
2. **Find**: a query by name over the stored versions, because older versions can have another name, and archived
   items aren't in the lists of the console. It gives the ID of the item. A second query by this ID returns the
   item and all its versions. Its result is written down as the list to delete.
3. **First**: no run is open or still to be scored, because both still read the item. A judge is first removed
   from the simulated callers that use it.
4. **Delete**: the item document, then each version of the list. In this order the console never shows an item
   that has lost a version. If the work stops halfway, the query by ID still finds the rest.
5. **Check**: the query by ID returns nothing, the list of ID and `_etag` of all other documents is as before the
   deletion, and the pages work.
6. **What stays**: the table of the data model.

`docs/security.md` describes the limits (FR-011).

## Threats, failures and cost

| What can go wrong | Answer |
| --- | --- |
| Somebody floods `/auth/login` to push out others | They need 10,000 within the time a person takes to sign in. At most 100 requests wait at once. The issue accepts the rest |
| Many people start or finish a sign-in in the same second | At most 4 of them talk to the sign-in service, and the others are refused and can try again. This limit in `MsalCodeFlow` is as today and not part of this change |
| A page is forgotten while its state exists, and another account takes it over | Three conditions, and the last one asks Reflex itself. A test keeps the state alive after the time has passed |
| Reflex changes how it keeps states | A test uses Reflex's real state manager, so an update that changes this fails |
| An account signs in again and again | It only ends its own sign-ins. Other accounts are never touched |
| Building the MSAL application again fails | The sign-in fails as for any problem with the sign-in service, and the person can start again |
| The wrong item is deleted | The query by ID comes first and its result is the list. The backup can restore |
| The person who deletes reads other runs and conversations | The role covers all of `evaluation-records` and can't be limited to one query. So each use needs an approval, and the access is personal and has an end date |
| A run still uses the item | Runs end first. A run that starts in between fails and says so; it changes nothing |
| 10,000 sign-ins and 5,000 pages fill the memory | They need about 16 MB and 2 MB of 1 GiB |

Cost: none in Azure. One more request to the sign-in service for each finished sign-in.

## Project Structure

```text
code/management/management_app/
├── security.py                 list of unfinished sign-ins, limit of finished ones
├── adapters/entra_oidc.py      keeps only the data of the flow
└── reflex_security.py          forgets pages, limits per account
code/management/tests/          see tasks.md
docs/                           security.md, runbooks/evaluation.md
```
