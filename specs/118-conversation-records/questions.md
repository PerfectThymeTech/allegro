---
feature: 118-conversation-records
gate: clarify
round: 1
status: answered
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

**Re-checked on 2026-12-14** against constitution 3.0.0 and harness v1.4.0
(including #185). Q4 now also covers the availability, recovery and cost
targets that Principle VI requires before implementation. Q1, Q2, Q3 and the
options of Q5 are unchanged. The spec's new *Constitution applicability*
section records how Principles II (write-capable tools), XVII and XVIII apply;
those follow from the constitution and the scopes of #118 and #170. If you
disagree with any of them, say so in your answer and the next round asks about
it.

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

## Q4: Outcome rules, bucket limits, and capacity, availability, recovery and cost targets

**Question:** Do you accept the proposed outcome rules, bucket range limits, and the capacity, latency, availability, recovery and cost targets as written? (FR-010, FR-020, FR-026, FR-033, SC-003, SC-004, SC-008, SC-009, SC-010)

Why it matters: these become the acceptance, load and failure tests, and
Principle VI (constitution 3.0.0) requires capacity, latency, availability,
recovery and cost-per-call targets before implementation; changing them after
planning reworks the outcome logic, the store layout and the load test.

The rules as written:

- **Outcomes**, first match wins: `error`, `tool_timeout`, `advisor` (never
  produced until #171), `ended_at_routing`, `caller_left`, `resolved` (a
  proxy, not proof of the caller's goal).
- **Buckets**: `5m` up to 24 hours, `hour` up to 31 days, `day` up to 366
  days.
- **Capacity and latency** (from the issue): 100 concurrent conversations at no
  more than 20 record writes per second with no measurable added turn or
  frame latency; list pages under 1 s and 7-day hourly aggregates under 2 s at
  p95.
- **Availability** (new): with a healthy store, every ended conversation has
  exactly one final record and nothing is dropped. With the store
  unavailable, record reads answer `503` with a fixed code within 5 s, and
  `GET /v1/status` still answers, falling back to the replica's own last call.
- **Recovery** (new): writes resume within 30 s after the store recovers,
  without a restart; dropped records are not backfilled. A conversation left
  `active` by a runtime restart is ended with outcome `error` once it has not
  been checkpointed for 30 seconds.
- **Cost per conversation** (new): no extra model call or token; at most one
  create, one checkpoint per 10 s and one final write of at most 32 KiB; at
  most one last-call write per model per minute per replica. The load test
  reports the store's write cost per conversation in `docs/capacity.md`.
- **Where the targets are shown**: CI load and failure tests with test
  doubles. The same tests on a deployed environment, and an alert-delivery
  test, are required before the first production release and are out of
  scope here.

**Recommended:** Option A: the outcome rules, buckets and capacity targets
follow the issue's proposal, and the new targets are the smallest ones that
keep a call unaffected and make the bounded buffer and write budget testable.

| Option | Description |
| --- | --- |
| A | Accept all as written |
| B | Accept, but rename `resolved` to `answered` so it never suggests goal success |
| C | Accept the outcome rules, buckets and capacity targets; set the availability, recovery and cost targets in the plan instead, for approval at the analyze gate |
| Short | Change something else (say what, in five words or fewer) |

## Q5: Structure of the documentation diagrams

**Question:** Which Mermaid diagrams should the documentation use to show how records are written and read? (FR-030)

Why it matters: the diagrams are the visual output of this feature (there is
no UI); they decide what a reader sees at a glance: where a record is created,
how it gets to the store without slowing a call, and how management reads it.

Documentation diagrams aren't a frontend, so Principle XVII (WCAG 2.2 AA)
doesn't apply to them. If you want each diagram to carry a Mermaid `accTitle`
and `accDescr`, as `docs/vision.md` does, add `with alt text` to your answer.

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
