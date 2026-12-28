# Research: insights on the Conversations page

Read in `main` at `9f52e33` and in #507.

## R1 Where the numbers come from

**Decision**: the list of whole records from `GET /v1/conversation-records`, evaluated in the management app.

**Rationale**: it has handovers, interruption times, origin and revision, and the app reads it already.

**Alternatives**: the aggregates have no interruptions for each agent and no second move. A new endpoint in the runtime
would do the work beside live calls, and the scope changes no interface.

## R2 How it reads

**Decision**: one page of 100 after another with a pause of 0.2 seconds, and 60 seconds for each rule.

**Rationale**: the maintainer's comment asks for pages with pauses and at most one of the four places. The runtime
refuses a fifth read at once, so a long read must leave places free for the list. The export has the same page size
and the same 60 seconds; the time counts for each rule, because the issue skips single rules.

**Alternatives**: reading both rules side by side takes two places. Reading once for both rules saves pages only while
the live revision is older than a week, and a slow read would then skip both. A larger page isn't allowed.

## R3 What is kept

**Decision**: one result in memory for the live revision, for an hour, as `OverviewKpis` does for 60 seconds.

**Rationale**: the app runs with one replica, and the issue wants one calculation for everybody.

**Alternatives**: a timer would also calculate when nobody looks. Storing the result needs a new stored form.

## R4 Real or test conversations

**Decision**: read all origins, and let the rule leave out tests as soon as there is a real conversation.

**Rationale**: one pass, and the choice is part of the function that is tested.

**Alternatives**: asking first whether there is a real conversation adds a read for each period, for a few test records.

## Facts about the existing code

- `RecordClient.list_records` allows 31 days and 100 records for each page. It returns `continuationToken`.
- The runtime has four places for record reads and answers 503 when all are taken.
- The filter `revisionId` also finds conversations that only later used the revision, so the rule checks
  `revisionsUsed`.
- `createdAt` of a revision is the time of its publication. A test of a draft names a frozen copy, whose ID doesn't
  start with `revision-`.
- `origin` is `production`, `console_test`, `simulated_caller` or `quality_run`. All conversations are console tests
  today.
- Handovers and interruptions both count milliseconds from the start of the conversation.
- `OverviewServices.pages` says which pages a user can open. `/studio?agent=` opens an agent.
