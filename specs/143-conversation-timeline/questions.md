---
feature: 143-conversation-timeline
gate: analyze
round: 3
status: answered
presentation_id: P143-A1
---

# Open question: analyze round 3

The analysis of the [spec](https://github.com/PerfectThymeTech/allegro/blob/0c734ecca7ff3337ae2794c9dba145d89671ed73/specs/143-conversation-timeline/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/0c734ecca7ff3337ae2794c9dba145d89671ed73/specs/143-conversation-timeline/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/0c734ecca7ff3337ae2794c9dba145d89671ed73/specs/143-conversation-timeline/tasks.md) left one important finding. The constitution (XI) reserves it for a
person. Answer in one comment on [the pull request](https://github.com/PerfectThymeTech/allegro/pull/428), for example
`@copilot P143-A1 Q13: A`. The approval to implement is asked separately after that.

### Analysis scan

```json
{"revision": "commit:0c734ecca7ff3337ae2794c9dba145d89671ed73", "pass": 3, "finding_ids": ["F8"]}
```

## Ready

## Q13: Id after a lost role

**Question:** When may the browser receive a conversation's id for **Copy id**? (FR-009, FR-012; F8, HIGH)

Why it matters: the design offers **Copy id** for every selection, also when the server
refuses the read. Someone who has just lost the editor or tester role could then still get
the id of one more conversation, although the server must return nothing.

**Recommended:** Option A: nobody without the role gets an id, and an editor or tester can still report a conversation whose timeline can't be read.

| Option | Description |
| --- | --- |
| A | Once the server has checked the role for this selection, also if the timeline can't be read or is gone. Without the role: "Timeline unavailable", no id and no **Copy id** |
| B | Only once the timeline was read. A conversation whose timeline can't be read or is gone has no **Copy id** |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-009 and FR-012](https://github.com/PerfectThymeTech/allegro/blob/0c734ecca7ff3337ae2794c9dba145d89671ed73/specs/143-conversation-timeline/spec.md#functional-requirements); F8 (HIGH),
[data model, Panel state](https://github.com/PerfectThymeTech/allegro/blob/0c734ecca7ff3337ae2794c9dba145d89671ed73/specs/143-conversation-timeline/data-model.md#panel-state).
Scope, premises and consequences: only the panel of #143, while v2 is off everywhere. The
answer changes the data model, the plan and T003 or T004, not the spec.

## Blocked

None.

## Settled

- Q1 to Q4: option A each, [answered](https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8112682184) from @marvinbuss's
  account and decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). The
  [questions and options](https://github.com/PerfectThymeTech/allegro/blob/21517f3/specs/143-conversation-timeline/questions.md) are unchanged.
- Q5 to Q12: small points that the agent settled. They are in the [ledger](gates.md), and
  the approval question will list them.
