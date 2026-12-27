---
feature: 355-release-approval
gate: clarify
round: 1
status: answered
presentation_id: P355-C1
---

# Open questions: clarify round 1

Presentation ID: **P355-C1**, for the [specification at 314d6e6](https://github.com/PerfectThymeTech/allegro/blob/314d6e6/specs/355-release-approval/spec.md).

Answered with option A for all four in [this comment](https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115612160).

Reply in one pull request comment that starts with `@copilot`, for example
`@copilot P355-C1 Q1: A, Q2: A, Q3: A, Q4: A`. `Q2: yes` accepts that
recommendation. Questions you leave out stay open.

## Q1: Where it works after the merge

**Question:** Should approval work only in the test host after this pull request, with the independent security and privacy reviews moved to #298? (FR-001, FR-013)

Why it matters: drafts can't be used in any real environment yet; #298 switches them on. Approval adds a new role, names and a free-text reason, which the constitution wants reviewed independently.

**Recommended:** Option A: the same rule as for the publish card (#166). Nothing real can use approval before #298, and the reviews then judge the whole flow at once.

| Option | Description |
| --- | --- |
| A | Test host only. The setting, role and code are merged, switched off everywhere. Both reviews must be finished in #298 before drafts are switched on. You own them and name the reviewers. |
| B | Test host only, but both independent reviews must be finished before this pull request is merged. |

Depends on: none. Premise: Drafts are composed only in the test host (composition.py, compose_synthetic_drafts).

## Q2: Publishing without a draft

**Question:** Where approval is required, should the server also refuse every publish that doesn't come from an approved draft? (FR-008, SC-001)

Why it matters: today's editing pages, scripts with an access token and the default prompts command publish directly, without a draft. An editor could use them to go around the approval.

**Recommended:** Option A: otherwise the approval is only a convention, not a control. Someone who runs the maintenance command can switch the setting off first, and that is visible.

| Option | Description |
| --- | --- |
| A | Refuse all of them, including the default prompts command. Only the very first configuration of a new environment is exempt. The console refuses to start if approval is required while drafts are switched off, because nobody could publish. |
| B | Refuse the editing pages and access tokens, but let the operator's default prompts command publish without approval. |
| C | Check only drafts. The documentation says that direct publishing goes around the approval until it is removed. |

Depends on: none. Premise: PUT /v2/configuration and apply_default_prompts publish without a draft.

## Q3: Open request and a changed draft

**Question:** If the owner changes the draft while a request is still open, should that request end? (FR-003, FR-004)

Why it matters: the issue says what happens to an approval, but not to a request that nobody has answered yet.

**Recommended:** Option A: an approver never decides on something that changes while they read, and the owner says when it is ready again.

| Option | Description |
| --- | --- |
| A | Yes. The card says why, and the owner asks again, which notifies the approvers again. |
| B | No. The request stays open for the new content without a new notification. An approver who has the older version open must load the new one before deciding. |

Depends on: none. Premise: The approval is bound to the content that the approver saw.

## Q4: Notification of a lost approval

**Question:** Should anyone get a notification when an approval is lost because the draft changed? (FR-007, FR-011)

Why it matters: the acceptance criteria ask for notifications of a request and its result, but the scope can also be read as including the lost approval.

**Recommended:** Option A: the owner made the change and sees the reason on the card, and approvers hear about it when the owner asks again.

| Option | Description |
| --- | --- |
| A | No. The card and the audit log show it. |
| B | Yes, the approver whose approval was lost. |
| C | Yes, the owner and that approver. |

Depends on: none. Premise: Only the owner can change a draft.

## Presentation record

```json
{"gate": "clarify", "revision": "314d6e6", "presentation_id": "P355-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

The short revision stands for the full commit linked above.
