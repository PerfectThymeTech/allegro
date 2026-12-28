---
feature: 521-play-delete-recording
gate: clarify
round: 1
status: answered
presentation_id: P521C1
---

# Three questions before the plan

Answer in one pull request comment that starts with `@copilot` and names the
presentation ID, for example `@copilot P521C1 Q1: A, Q2: yes, Q3: A`. "yes" accepts the
recommendation. Questions that you leave out stay open.

They belong to the [spec at `e36bcc9`](https://github.com/PerfectThymeTech/allegro/blob/e36bcc939dc89bffccb50330aa5b0817b7a1a8d3/specs/521-play-delete-recording/spec.md).
The place on the page needs no answer unless you want another one: a "Recording" part at the
top of the **Session** tab, with "Earlier recordings" below it.

All three are answered: [answer](https://github.com/PerfectThymeTech/allegro/pull/523#issuecomment-8167717840) by @marvinbuss. Q1: A, Q2: B with the sentence "couldn't be found, may still show up after a reload", Q3: A.

## Ready

## Q1: Start time in the browser

**Question:** May the browser remember when each recording started, next to its ID? (FR-006)

Why it matters: the issue says that the browser remembers only the last ten IDs, but it also wants the day of deletion. The server doesn't send that day, and its addresses should stay as they are.

**Recommended:** Option A: Without the start time, earlier recordings have no day of deletion after a reload, and no date to tell them apart.

| Option | Description |
| --- | --- |
| A | Yes: the ID and the start time, nothing else. Earlier recordings show both dates. |
| B | No: only the ID. After a reload, recordings show their length but no date and no day of deletion. |

Depends on: none. Covers: [FR-001, FR-006 and FR-007](spec.md#functional-requirements).
Scope, premises and consequences: the last ten recordings of each user in this browser. A start time holds no conversation content.

## Q2: Waiting time

**Question:** How long after the end of a session should the page wait before it says that the recording couldn't be stored? (FR-003)

Why it matters: the server gives the same answer for "not ready yet" and "not stored", so only time tells them apart. A short wait can report a loss that isn't one, and a long wait leaves the tester guessing.

**Recommended:** Option B: The runtime takes at most 15 seconds to finish a recording, so one minute leaves room for a slow connection. A recording that arrives later still shows after a reload.

| Option | Description |
| --- | --- |
| A | 30 seconds |
| B | 1 minute |
| C | 2 minutes |
| Short | Another time, in at most five words |

Depends on: none. Covers: [FR-002 and FR-003](spec.md#functional-requirements).
Scope, premises and consequences: only the session that just ended. Each check while waiting writes an entry to the recording audit, so a longer wait writes more of them.

## Q3: Checking earlier recordings

**Question:** Should the page check the earlier recordings only when the tester opens the Session tab, instead of on every visit to Test Lab? (FR-007)

Why it matters: a recording that is gone or belongs to somebody else must not show, so the page has to ask the server about each one first. Each check writes an audit entry, and a successful one is logged as "recording played", although nobody listened.

**Recommended:** Option A: Most visits to Test Lab don't need earlier recordings, so this avoids up to ten misleading entries per visit.

| Option | Description |
| --- | --- |
| A | Only when the tester opens the Session tab. The list appears there after a short moment. |
| B | On every visit to Test Lab. The list is ready sooner, with up to ten entries each time. |

Depends on: none. Covers: [FR-007 and FR-009](spec.md#functional-requirements).
Scope, premises and consequences: remembered recordings after a reload. The recording of the session that just ended is always checked after the end.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:e36bcc939dc89bffccb50330aa5b0817b7a1a8d3", "presentation_id": "P521C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
