# Implementation Plan: Console v2 · In-app notifications

**Branch**: `copilot/feature-console-v2-in-app-notifications` | **Date**: 2026-12-27 | [Spec #146](spec.md)

## Summary

One new service stores events and each person's reading state in one new
container. Features add an event with one call that never waits and never fails.
Two requests list the notifications and mark them as read. A bell with a popover
shows them in the v2 top bar. Everything is off until one Terraform value is set.
See [decisions](research.md), [data](data-model.md) and the
[contract](contracts/notifications.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, access, security, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Existing Python 3.15, FastAPI and Reflex management application, Cosmos DB for
NoSQL and Terraform. No new dependency, service, push channel or page.

Rationale: The console already has a database, protected requests and a one-minute
timer pattern, so a stored event and a slow poll are enough. Rejected: a push
service (more infrastructure for a P3 feature), one copy of an event per person
(needs a list of people, which the console doesn't have), sending before or inside
the publish (it could fail or delay it), and a reading time instead of read events
(it would mark rows nobody saw).

## Design

Flow: An editor publishes → the publish succeeds and its answer goes out → the
event is stored in the background → colleagues' open consoles read the list within
about a minute → the bell shows a dot and the number → the person opens the panel
→ opens a row (read for this person, panel closes, page opens) or chooses **Mark
all read**. If storing fails, the publish still counts and the log has a failure
without content.

Layout: The bell follows Help in the top bar. The panel is the existing popover,
aligned to the bell's end, up to 360 px wide and never wider than the window minus
24 px. It scrolls inside. Each row has an icon tile, title, detail, time and, while
unread, a dot.

Reading order: Bell, then in the panel: heading, **Mark all read**, an error with
**Retry** if there is one, then the rows from newest to oldest. In a row: "Unread",
title, detail, time.

Accessible use: The bell is a button named "Notifications" or "Notifications,
3 new". Rows are links in a list. Escape and closing return the focus to the bell;
opening a row moves it to the new page as the sidebar links do. "Unread" is text,
so the dot isn't the only sign. The number changes without a live region. Marking
all as read keeps the focus on the button, which then says it has nothing to do
(`aria-disabled`).

Diagram: A new Mermaid sequence in `docs/management-frontend.md` shows publish,
background store, minute read, role filter, marking as read and the failed write.

Diagram index: The diagram sits in the new section "Notifications" under "Console
v2 candidate" in `docs/management-frontend.md`, after "Help".

1. `models/notifications.py` (new): the stored event and reading record.
2. `adapters/notification_store.py` (new): create an event once, list the newest
   100 for given roles, read and change one person's record with its ETag.
3. `services/notifications.py` (new): `send()`, the text templates, the list for a
   person and marking as read.
4. `api/notifications.py` (new): `GET /v2/notifications` and
   `PUT /v2/notifications/read`.
5. `components/notifications.py` and `state/notifications.py` (new): bell, panel,
   timer and state. `components/frame.py` only fills the free slot.
6. `api/configuration.py` and `services/drafts.py`: one `send()` each, after the
   write succeeded.
7. `state/releases.py`: select the revision that the address names.
8. `settings.py`, `live.py`, `composition.py`, `adapters/azure_clients.py`,
   `security.py` (one field in the session answer), `observability.py` (one event
   name).
9. Terraform: `modules/data-store`, `app_environment` (`variables.tf`,
   `data_store.tf`, `container_apps.tf`).
10. Docs: `docs/management-frontend.md`, `docs/configuration-guide.md`,
    `docs/architecture.md`, `docs/security.md`, `docs/runbooks/platform.md`,
    `docs/runbooks/platform-security.md` and the module's README.

**Sending.** `send()` is a plain function without a result. It starts a background
task with a two-second limit and catches everything. The task isn't tied to the
request, because the pages call the API in the same process and would wait for work
that belongs to an answer. The event ID comes from the type and the revision, so a
second event is refused by the database and counts as sent. There is no retry; a
restart in these seconds loses the event.

**Who sends.** Every successful publish request and every draft's publish. Both
always belong to a signed-in person: an access token needs the delegated scope. The
script that applies the default prompts writes to the store itself and sends
nothing. Where the console has no display name, as with an access token, the detail
says "Published by a colleague".

**Roles.** Every request takes the roles from the current sign-in, like the other
pages. An event names its roles. A person with both roles gets it once.

**Reading at most once a minute.** The page state keeps the time of the last read
and moves with the person from page to page. A page change, a tab shown again and
the timer all ask the same question: is the last read a minute old? Hidden tabs have
no timer. **Retry** reads at once, and marking as read answers with the new list.
A failed read keeps the last number.

**Selected revision.** `/releases?revision=13` loads further pages until R13 is
listed, ten pages at most, and selects it. Otherwise the page says that R13 isn't
in the list and selects live. The parameter leaves the address after use, like the
one for datasets. Releases checks the editor role as before.

**Off.** Without `CALLER_NOTIFICATION_STORAGE=enabled`, or in the older console, the
service isn't created: no routes, no event, and no field in the session answer, so
the bell isn't rendered and nothing asks. Any other value stops the start, as for
the evaluation storage. An absent value keeps the reviewed fingerprint. One
Terraform value, `data_store.notifications_enabled` (default `false`), adds the
container, the console's access and the setting together, so they can't differ.

Impact: Testers learn who published which revision number. An event holds a
colleague's name for 30 days, and the reading record says what a person has read.
Continuous backups can keep both for up to the backup period longer (seven days by
default), as for all data in this account; #297 reviews this. Threats and answers:
reading another role's events (the server filters by the current roles); changing
another person's record (its key is always the signed-in person, never a value from
the request); marking events one can't see (ignored); a forged request (origin and
CSRF check); a name shown as markup (always plain text); content in logs (only type,
outcome and duration); a slow or broken store (publishing never waits). Cost while
on: two small reads per open, visible tab and minute.

Rollout: Merged switched off everywhere. No environment file sets the value and
nothing is created in Azure. #297 turns it on only after the independent security
and privacy reviews, and after one check of the list and of marking as read against a
real account with synthetic data, because the tests use a stand-in for the database.

Success and failure checks: Two people keep separate reading state; two tabs lose
nothing; a lost role hides its events; a double event gives one row; a failed or
slow write leaves the publish as it was; a failed read offers **Retry**; a replaced
revision still opens; switched off there is no bell, request, event or resource.

Recovery: While off, revert the change; no data exists. Later, set the value to
`false`: the container, its access and the setting go, only notifications are lost,
and publishing is unaffected. An older console skips event types it doesn't know.

Checks: unit, contract and integration tests, Terraform tests, one keyboard browser
journey in both themes, `ci.py check` and CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design: one disabled-increment exception (X), proposed in the
[ledger](gates.md#enhanced-review-decision--proposed) and granted only with the
approval. Session, role, origin and CSRF checks are reused (I, II, IV, V). Names
aren't logged (VII). Terraform owns the container and least access (VIII). Tests come
first (IX), docs change with the code (III), nothing is added without a use here
(XVI), and the panel meets WCAG 2.2 AA (XVII). Shared assets and other features stay
unedited (XIII). A person's decision comes before code (XI).
