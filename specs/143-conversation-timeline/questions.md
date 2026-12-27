---
feature: 143-conversation-timeline
gate: clarify
round: 1
status: answered
presentation_id: P143-C1
---

# Open questions: clarify round 1

All four questions are answered with option A. The
[answers](https://github.com/PerfectThymeTech/allegro/pull/428#issuecomment-8112682184) came from @marvinbuss's account.
Copilot decided them under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions. They are integrated in the [spec](spec.md#clarifications).
The questions below are unchanged.

Already chosen, so say so if you disagree: the layout follows the issue's images (table
left, panel right, and below the table on narrow screens), and there is no diagram.

## Ready

## Q1: Security review

**Question:** Can the independent security review of what testers newly see wait until #297, before v2 is first switched on? (FR-012)

Why it matters: testers will see which agents, communities and tools each event of a
conversation involved, and can copy its id. The constitution (X) wants this reviewed before
implementation, unless a person postpones it while the feature is switched off.

**Recommended:** Option A: v2 is off everywhere, so nobody sees the panel before the review. #133 did the same.

| Option | Description |
| --- | --- |
| A | Yes. @marvinbuss owns the review in #297. It must be done before v2 is first switched on or used live, and findings may mean rework |
| B | No. The review comes first, and implementation waits for it |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope: this review only. Reviews of the pull request aren't postponed.

## Q2: End of a cut-off conversation

**Question:** When a finished conversation has more events than its record can hold, does the timeline still show how it ended? (FR-007)

Why it matters: the issue says the timeline ends with "Later events weren't recorded". It also
says that every timeline shows the end with its outcome, and the end is always recorded.

**Recommended:** Option A: this is the order in which things happened, and the outcome stays visible.

| Option | Description |
| --- | --- |
| A | Yes. "Later events weren't recorded" follows the last recorded event, then comes the end with its outcome |
| B | No. "Later events weren't recorded" is the last line. Only the table shows the outcome |

Depends on: none. Covers: [FR-003, FR-004 and FR-007](spec.md#functional-requirements).
Scope: finished conversations. A running one says "Still running" in both cases.

## Q3: Text conversations with a break

**Question:** When a text conversation ended after a pause and the person wrote again later, does the timeline show that it continued? (FR-003)

Why it matters: the length leaves out such breaks, but the times in the timeline include them.
A conversation of "3 min 12 s" can therefore have an event at "+45:10". The issue doesn't
mention this.

**Recommended:** Option A: one entry explains the jump in time.

| Option | Description |
| --- | --- |
| A | Yes. An entry "Conversation continued" appears at that time |
| B | No. The times jump without an explanation |

Depends on: none. Covers: [FR-002 and FR-003](spec.md#functional-requirements).
Scope: text conversations only. Voice conversations don't continue after their end.

## Q4: Running conversations

**Question:** Does the panel of a running conversation update by itself while it stays selected? (FR-006)

Why it matters: without updates, "Still running" can be out of date. With them, the server
reads the conversation again and again, and the panel can disagree with the table, which
doesn't update by itself.

**Recommended:** Option A: it matches the table and keeps the panel calm for screen readers.

| Option | Description |
| --- | --- |
| A | No. It shows the state at the time of the selection. Selecting the row again reads it again |
| B | Yes. It updates every few seconds until the conversation ends |

Depends on: none. Covers: [FR-006 and FR-014](spec.md#functional-requirements).
Scope: the panel only. The table stays as it is.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:4306186325b7d093ea690c49300be175c89ac10f", "presentation_id": "P143-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```
