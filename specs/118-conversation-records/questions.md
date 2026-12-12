---
feature: 118-conversation-records
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: A, Q4: B, Q5: yes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Retention periods

**Question:** How long should conversation records be kept before the store deletes them? (FR-014)

Why it matters: retention sets the privacy exposure, the store size and cost,
and the longest range the aggregates (up to 366 days for `day` buckets) can
actually fill.

**Recommended:** Option A: 90 days of production data covers quarterly
reviews, and 30 days for tests matches the existing 30-day text history rule;
both stay configurable per environment.

| Option | Description |
| --- | --- |
| A | 90 days for `production`, 30 days for `console_test`, `simulated_caller` and `quality_run`; configurable per environment |
| B | 30 days for every origin; configurable per environment |
| C | 366 days for `production` (so a full `day` aggregate range is filled), 30 days for test origins |
| Short | Provide a different short answer (<=5 words) |

## Q2: Default origin filter of the read interface

**Question:** When management lists or aggregates records without an origin filter, which origins should the runtime return? (FR-018)

Why it matters: it decides whether tests can ever leak into production figures
by accident, and what INT (which has only test conversations) shows when a
screen passes no filter.

**Recommended:** Option A: the runtime stays neutral and every consuming
screen chooses and shows its own default, which keeps the API simple and the
choice visible in the UI issues (#133, #147, #148).

| Option | Description |
| --- | --- |
| A | All origins; each consuming screen (#133, #147–#149) decides and shows its own default filter |
| B | Only `production` unless the caller asks for test origins explicitly |
| C | The origin filter is required on every list and aggregates request (`400` without it) |
| Short | Provide a different short answer (<=5 words) |

## Q3: Identity in test records

**Question:** Should records of test conversations carry a hashed owner key so a future screen can show "my tests", or no identity at all? (FR-012)

Why it matters: any owner key, even hashed, is pseudonymous personal data
under the privacy principle, so it changes the privacy test, the security
documentation and what the list filter can offer.

**Recommended:** Option A: records stay fully free of identity; "my tests"
can be added later as a separate, reviewed change if a screen needs it.

| Option | Description |
| --- | --- |
| A | No identity at all; no "my tests" filter |
| B | A salted, hashed owner key on test origins only (never on `production`), usable only as a list filter |
| Short | Provide a different short answer (<=5 words) |

## Q4: Outcome rules, bucket limits and capacity targets

**Question:** Do you accept the proposed outcome rules (FR-010), bucket range limits (FR-020) and capacity targets (SC-003, SC-004) as written? (FR-010, FR-020, SC-003, SC-004)

Why it matters: these become the acceptance and load tests; changing them
after planning reworks the outcome logic, the store layout and the load test.

The rules as written: outcomes, first match wins: `error`, `tool_timeout`,
`advisor` (never produced until #171), `ended_at_routing`, `caller_left`,
`resolved` (a proxy, not proof of the caller's goal). Buckets: `5m` up to
24 hours, `hour` up to 31 days, `day` up to 366 days. Capacity: 100 concurrent
conversations at no more than 20 record writes per second with no measurable
added turn or frame latency; list pages under 1 s and 7-day hourly aggregates
under 2 s at p95. A conversation left `active` by a runtime restart is ended
with outcome `error` once it has not been checkpointed for 30 seconds.

**Recommended:** Option A: they follow the issue's proposal and the
constitution's capacity and realtime principles.

| Option | Description |
| --- | --- |
| A | Accept all as written |
| B | Accept, but rename `resolved` to `answered` so it never suggests goal success |
| C | Change something (say what, in five words or fewer) |
| Short | Provide a different short answer (<=5 words) |

## Q5: Structure of the documentation diagrams

**Question:** Which Mermaid diagrams should the documentation use to show how records are written and read? (FR-030)

Why it matters: the diagrams are the visual output of this feature (there is
no UI); they decide what a reader sees at a glance: where a record is created,
how it gets to the store without slowing a call, and how management reads it.

**Recommended:** Option A: one sequence diagram per path matches the existing
`docs/conversation-endpoints.md` style; the write diagram shows conversation
events going to an in-memory recorder, a bounded buffer and asynchronous
checkpoint and final writes (with the drop path); the read diagram shows
management → workload check → list, record, aggregates and live reads; a small
state diagram shows `active` → `ended` with the end reasons.

| Option | Description |
| --- | --- |
| A | Two sequence diagrams (write path, read path) plus a state diagram of the record lifecycle, in `docs/architecture.md` and `docs/conversation-endpoints.md` |
| B | One flowchart that combines write and read paths, in `docs/architecture.md` only |
| C | Sequence diagrams for write and read only, no lifecycle diagram |
| Short | Provide a different short answer (<=5 words) |
