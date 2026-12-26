---
feature: 154-release-draft-review
gate: analyze
round: 2
status: answered
---

# Open question: approval

Reply on the pull request with `@copilot approve`, or with
`@copilot Q17: B` and what to change. In a live session, answer in chat.

## Q17: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation (design at 7675677)? Approving also confirms two points. First, every editor may read other editors' unpublished drafts and see the author's sign-in name, which replaces your "owner only" choice for #129; Copilot chose this for you and you haven't confirmed it yet. Second, the identity, security and privacy reviews happen in #298 before drafts are activated, because this works only in the test host until then. Approving also confirms these agent decisions: Q8: notices refresh on selection, after each action and with Refresh (#129 rules out rapid polling); Q9: Show more reaches history beyond 20 entries (the issue shows the newest 20 first); Q10: a revision isn't loaded while an editor page has unsaved edits (discarding works the same way); Q11: docs/security.md is corrected together with the read endpoints (it says that peers can't read drafts); Q12: a test proves that page events are refused outside the test host (they can be sent directly); Q13: the replace confirmation says that the old draft can't be brought back (the plan promises it); Q14: the existing recovery tests run too (recovery reads the changed records); Q15: a test proves that a colleague's version can't discard or load (every such attempt must fail); Q16: a test checks the logs of the read endpoints (they return prompts and names).

Why it matters: implementation starts automatically once you approve. Seven
tasks follow, one after the other. Specification 129 stays unedited, because a
pull request may change only one feature directory;
[the spec](spec.md#replaced-rules) lists the two rules it replaces instead.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**Answer:** A, approved by @marvinbuss himself for the design at 7675677
([comment](https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8088024501), 2026-12-26). He also decided personally:

- **Readable drafts:** every editor may read other editors' unpublished drafts
  and see the author's sign-in name. This replaces his "owner only" choice of
  20 December for #129, and ends the "not confirmed" note on Q3 in the spec.
- **Reviews:** the independent identity/security and privacy reviews happen in
  #298 before drafts are activated. Until then this works only in the test host.
- **Earlier answers:** Q1, Q2, Q4, Q6 and Q7 are confirmed as his own.

Q8 to Q16 stay agent decisions by Copilot. He approved the design that contains
them, but they were not put to him one by one. The approval doesn't cover
merging, activating drafts or switching v2 on.
