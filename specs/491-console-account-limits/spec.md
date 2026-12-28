# Feature Specification: Limits per account in the console, and removing saved evaluation content

**Issue**: [#491](https://github.com/PerfectThymeTech/allegro/issues/491), part of [#176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Observed behavior**: 100 sign-ins that were started and never finished stop
everybody from signing in for up to five minutes. The console remembers every page
until it restarts, and after 5,000 pages nobody can open a new one. One account can
also use up all open connections and all places for finished sign-ins. No document says
how to remove a dataset, judge or simulated caller that was saved by mistake.

**Expected behavior**: An unfinished sign-in makes room for a new one, closed pages
are forgotten, one account can use up only its own share, and the runbook says how
to remove one dataset, judge or simulated caller with all its versions.

```sdd-scope
{
  "repair": false,
  "expected": "Unfinished sign-ins and open pages of one person no longer stop others, closed pages are forgotten, and the runbook says how to remove one saved dataset, judge or simulated caller.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People can sign in and open pages where the console refuses them today, and one account gets limits of its own."},
    "intentChanged": {"value": "yes", "fact": "Issue 491 replaces the refusal of new sign-ins when 100 are unfinished, and adds limits per account for pages and finished sign-ins."},
    "interaction": {"value": "no", "fact": "No page, text or control changes. A page over the limit is refused in the way the console refuses one today."},
    "interface": {"value": "no", "fact": "No API path, field, status or event contract changes; the sign-in start only refuses less often."},
    "data": {"value": "yes", "fact": "The runbook leads to deleting stored items and versions. The code changes no stored field or format; its lists live only in the memory of the console."},
    "access": {"value": "yes", "fact": "The change is in the sign-in and in the check that ties a page to its account. The runbook needs temporary access for the person who deletes."},
    "security": {"value": "yes", "fact": "The limits decide who can sign in and connect, and forgetting a page too early could give its state to another account."},
    "privacy": {"value": "yes", "fact": "The runbook removes content that should not have been saved, and names the copies that stay."},
    "breaking": {"value": "no", "fact": "Normal use stays far below the limits of one account, and the totals don't change."},
    "destructive": {"value": "yes", "fact": "The code deletes nothing that is stored, but the runbook leads a person through deleting stored documents."},
    "irreversible": {"value": "yes", "fact": "A document deleted with the runbook can't be restored once the backups no longer contain it. The code change itself can be reverted."}
  }
}
```

**Feature Branch**: `copilot/feature-console-limits-per-account` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Feature]: Console · Limits per account, and removing saved evaluation content"

"Account" means one person's account in the tenant. "Page" means one browser tab of
the console with its own state. "Item" means one dataset, judge or simulated caller.

Acceptance scenarios: a full list of unfinished sign-ins with one that still works; a closed page forgotten and one in use kept; one account at its limit while another one connects; a 21st sign-in of one account; one item removed with all its versions by following the runbook.

## Clarifications

### Session 2026-12-28

- Q: Should one account also have a limit for finished sign-ins, so that it can't use
  up the 1,000 places that all accounts share? (Q1, FR-010) → A: Yes, at most 20.
  Another one ends the oldest of the same account, and nobody has to wait.
  ([answer](https://github.com/PerfectThymeTech/allegro/pull/493#issuecomment-8156438796),
  decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
  not a personal decision of the maintainer)
- Q: Which sign-in of an account is the oldest? (Q2, FR-010) → A: The one that was
  finished first, even if it is still in use. (agent decision Q2)

## User Scenarios & Testing

### User Story 1 - I can always start to sign in (Priority: P1)

As an editor, I can sign in, no matter how many sign-ins others started and never finished.

**Why this priority**: Today, 100 unfinished sign-ins lock out everybody.

**Independent Test**: Fill the list with unfinished sign-ins, start one more and finish it.

**Acceptance Scenarios**:

1. **Given** the list of unfinished sign-ins is full, **When** a person starts another
   one, **Then** it works and the oldest unfinished one is dropped.
2. **Given** a person finishes a sign-in within 300 seconds and it wasn't dropped,
   **When** the answer arrives, **Then** it works as today, and only once.
3. **Given** a sign-in was dropped or is older than 300 seconds, **When** its answer
   arrives, **Then** the person is back on the sign-in page, as today after a failed
   sign-in, and can start again.
4. **Given** one account has 20 finished sign-ins, **When** it finishes another one,
   **Then** that works, its oldest one ends, and the sign-ins of other accounts stay.

### User Story 2 - The console forgets closed pages (Priority: P1)

As the operator, I don't have to restart the console because it remembers pages
that were closed long ago.

**Why this priority**: Without it, the console stops accepting pages after a while, for everybody.

**Independent Test**: Close a page, move the test's clock past the time its state is kept and look at what is remembered.

**Acceptance Scenarios**:

1. **Given** a page was closed and its state has expired, **When** another page
   connects, **Then** the console has forgotten the closed one.
2. **Given** a page is still open or its state hasn't expired, **When** time passes,
   **Then** the console still knows whose page it is, and no other account can use it.

### User Story 3 - One account can't use up everybody's pages (Priority: P1)

As an editor, I can open pages, no matter how many somebody else has open.

**Why this priority**: The totals are shared, and one account can use them up today.

**Independent Test**: Bring one account to its limit and connect with it and with another one.

**Acceptance Scenarios**:

1. **Given** one account has 100 open connections or 500 remembered pages, **When** it
   opens another page, **Then** that page is refused and its open ones keep working.
2. **Given** the same situation, **When** another account opens a page, **Then** it works.
3. **Given** an account at its limit, **When** it closes a page and the reason for the
   limit ends, **Then** it can open a new one.

### User Story 4 - Remove what was saved by mistake (Priority: P1)

As the operator, I can remove one item with all its versions and check that it is gone.

**Why this priority**: A new version doesn't remove the text from the older ones.

**Independent Test**: Follow the section with made-up items and compare what is stored before and after.

**Acceptance Scenarios**:

1. **Given** an item with several versions, **When** the operator follows the runbook,
   **Then** the item and all its versions are gone, and other items haven't changed.
2. **Given** the item is gone, **When** the operator does the check in the runbook,
   **Then** it shows that nothing of the item is left in the store of the items.
3. **Given** the runbook, **When** the operator reads it, **Then** it names what stays
   and for how long: audit records, runs and backups.

### Edge Cases

- A page whose state is renewed while its connection is lost is still in use. The
  console must not forget it before the state itself is gone.
- An account that opens and closes many pages can reach 500 remembered ones without
  many open. It has to wait until the oldest state expires. Forgetting one earlier
  could give its state to another account.
- A page that reconnects within its state's time counts as the same page, not as another one.
- The browser whose sign-in was ended because of the limit has to sign in again, as after
  a sign-in that has expired. Tabs of one browser share one sign-in.
- Two pages of one account connect at the same moment with one place left: only one gets it.
- A connection that is refused for another reason leaves nothing remembered.
- Somebody who starts more than 10,000 sign-ins within the time a person needs to sign
  in can still push that person's sign-in out. The limit for requests that wait for the
  sign-in service slows this down. The issue accepts it.
- An item is used by a run that hasn't ended, or a judge by a simulated caller.
- Deleting stops halfway: some versions are gone and others aren't.

## Requirements

### Functional Requirements

- **FR-001**: The console MUST keep up to 10,000 unfinished sign-ins. When the list is
  full, a new one MUST replace the oldest instead of being refused.
- **FR-002**: An unfinished sign-in MUST end after 300 seconds and MUST work at most
  once. The limit for requests that wait for the sign-in service MUST stay as it is.
- **FR-003**: The console MUST forget a page when it has no connection and its state
  has expired. The time MUST come from the setting that controls the state, not from a second number.
- **FR-004**: The console MUST NOT forget a page that has a connection or whose state still exists.
- **FR-005**: As long as a page is remembered, no other account may use it.
- **FR-006**: One account MUST have at most 100 connections at the same time and at
  most 500 remembered pages. Over a limit, only the new page of this account is refused.
- **FR-007**: The totals for all accounts together MUST stay as they are: 2,000
  connections and 5,000 remembered pages. The memory for every list MUST stay limited.
- **FR-008**: Logs MUST NOT contain tokens, names or addresses because of this change.
- **FR-009**: The runbook for evaluation MUST have a short section, next to the one for
  audio clips, on removing one item. It MUST say:
  - who may do it: only with approval and temporary access of their own that ends with the work,
  - how to find the item and all its versions, also when it is archived,
  - what must be done first: runs that use it have ended or are cancelled, and no
    simulated caller that is in use has the judge,
  - how to delete exactly this item with all its versions, and how to go on when it stops halfway,
  - how to check that nothing of it is left and that other items are untouched,
  - what stays and for how long: audit records, runs with their conversations and
    results, backups, and audio clips until the clean-up; and that a restored backup
    brings the item back.
- **FR-010**: One account MUST have at most 20 finished sign-ins at the same time.
  Another one MUST end the oldest of the same account, never one of somebody else, and
  MUST work even when the total is reached. The total for all accounts MUST stay at 1,000.
- **FR-011**: The security documentation MUST describe the limits.

Visual decision: no change on any page. A page over the limit is refused exactly as the console refuses one at the total limit today.

Diagram decision: not required

## Success Criteria

### Measurable Outcomes

- **SC-001**: With 10,000 unfinished sign-ins, a new one can be started and finished.
- **SC-002**: After the state of all closed pages has expired, the console remembers only pages in use.
- **SC-003**: With one account at each of its limits, another account can still sign in and open a page.
- **SC-004**: A person who doesn't know the store can remove one item and prove it with the runbook alone.

## Assumptions

- Out of scope: limits by address, a delete button, an expiry for items, the runtime and roles.
- No new dependency, setting or service.
- [#483](https://github.com/PerfectThymeTech/allegro/pull/483) merges first, because it changes the same file.
- "Until they expire" for runs means the 30 days that
  [#482](https://github.com/PerfectThymeTech/allegro/pull/482) brings together with the
  switch for the storage. Before that, runs have no expiry. The runbook follows what is
  merged when it is written.
- Runs that used a removed item stay. Their answers, conversations and reasons can
  repeat parts of its content until the runs expire. The runbook says so.
- The limits count in each running copy of the console, like today's totals.
- As today, a refused page leaves no log entry.
