---
feature: 347-test-lab-revision-choice
gate: clarify
round: 1
status: open
presentation_id: P347-1
---

# Open questions: clarify round 1

Four decisions need a person before planning starts. Answer them in one pull
request comment that starts with `@copilot P347-1`. To accept every
recommendation:

`@copilot P347-1 Q1: A, Q2: A, Q3: A, Q4: A`

You can also answer only some of them; the others stay open. A short answer of
up to five words works too. No product code has changed yet.

## Q1: What testers see about earlier revisions

**Question:** What may a tester without the editor role see about earlier revisions in the list?

Why it matters: Until now these testers learn only the number of the live revision, so this widens what they can see.

**Recommended:** Option A: This is enough to find the revision from before a problem appeared. It names no colleague and no agent.

| Option | Description |
| --- | --- |
| A | Number and publish date |
| B | Number, publish date and who published it |
| C | Number only |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope: Revision list for testers without the editor role.
Premises: Editors see the same list as on Releases, with title and author. Release notes and titles stay with editors, as #166 requires.
Consequences: Decides which fields the server sends to these testers.

## Q2: Drafts behind the live revision

**Question:** May an editor test a draft that a publish would still stop because someone else has published since, or because changed platform rules aren't confirmed yet?

Why it matters: A publish refuses both cases, but neither says that the draft itself is wrong.

**Recommended:** Option A: Both steps protect callers, and a test reaches none. All content checks still apply, so a draft with real problems is refused.

| Option | Description |
| --- | --- |
| A | Yes. The page notes that the draft is behind live or changes platform rules |
| B | No. Exactly as for a publish: update the draft and confirm the rules first |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope: Checks before a test on a draft.
Premises: The issue asks for the same rules as a publish. The copy holds the draft as it is, without newer live changes.
Consequences: With A, a passed test doesn't mean the draft can be published right away.

## Q3: Earlier revisions that fail today's checks

**Question:** What happens when an earlier revision no longer passes today's checks, for example because a tool or voice is no longer approved?

Why it matters: Some old revisions can't then be tested, but no test runs on something that isn't approved any more.

**Recommended:** Option A: It keeps today's safety rules for every test. Restoring an earlier revision into a draft already works this way.

| Option | Description |
| --- | --- |
| A | The test is refused, and the page says that this revision can no longer be tested |
| B | The test runs with a warning, and only blocked tools stay blocked |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope: Tests on earlier published revisions.
Premises: Blocked tools stay blocked in both options. Published revisions never change.
Consequences: Decides whether every earlier revision can be tested. With A, editors also see the reasons.

## Q4: Outcome in the audit record

**Question:** What should the outcome in the audit record of such a test cover?

Why it matters: The record must exist before the test starts, so it can't yet say how the test ended.

**Recommended:** Option A: It shows who tried what and whether it was allowed. Only one write can fail, and it happens before the test.

| Option | Description |
| --- | --- |
| A | One record per request: allowed or refused, with a reason code |
| B | As A, plus a second record when the session ends, with how it ended |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope: Audit of tests on a draft or an earlier revision.
Premises: A test doesn't start when its record can't be written. Records hold no configuration text.
Consequences: With A, a refusal by the conversation service after the allowed record shows only in the logs, by id. With B, a crash can leave the second record missing.

# Record

The list as published. Agents use it to match answers.

```json
{
  "gate": "clarify",
  "revision": "commit:8e8ec3dcd1e9be6677a918319005192bb9556e76",
  "presentation_id": "P347-1",
  "ready_ids": [
    "Q1",
    "Q2",
    "Q3",
    "Q4"
  ],
  "prior_ids": []
}
```
