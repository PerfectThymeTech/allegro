---
feature: 652-draft-publish-author
gate: clarify
round: 1
status: answered
presentation_id: P652C1
---

# Questions: clarify round 1

**Answered:** Q1: A, by marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238151269).

Presentation ID: **P652C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept the recommendation:

`@copilot P652C1 Q1: A`

This answer doesn't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Name of the publisher

**Question:** Should a revision published from a draft now keep the publisher's name for good, replacing your earlier answer?

Why it matters: "Author not recorded" was decided, not overlooked. For #481 you were asked the same and [answered A](https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8146189863): the name isn't kept, because it is personal data and a revision has no end date. The [security document](https://github.com/PerfectThymeTech/allegro/blob/f04357b2adee97e08b9f31a82183f89fba977145/docs/security.md) says so, and a test checks it. #652 asks for the opposite and doesn't mention that answer.

**Recommended:** Option A: It is what #652 asks for, and revisions published without a draft already keep the name. Now that drafts are on in int, every new revision would otherwise have no author.

| Option | Description |
| --- | --- |
| A | Yes, keep the name for good, as a publish without a draft does. The security document and its test change, and an independent agent reviews the privacy effect before I ask for approval. |
| B | No, the earlier answer stays. Releases keeps saying "Author not recorded" for revisions from drafts, and #652 is closed without a change. |
| Short | A different short answer (at most 5 words) |

Good to know: a stored name can't be removed later, because published revisions
are never changed. Only editors can read it, and audit records and logs stay
free of it.

Depends on: none. Covers: FR-001 to FR-006 in the [spec](spec.md#functional-requirements).

## Blocked

None.

## Settled

None.

## Record for the agent

The published list, kept unchanged until it is replaced.

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:f04357b2adee97e08b9f31a82183f89fba977145",
  "presentation_id": "P652C1",
  "ready_ids": [
   "Q1"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "652-draft-publish-author",
   "id": "Q1",
   "question": "Should a revision published from a draft now keep the publisher's name for good, replacing your earlier answer?",
   "decision": "keep-publisher-name",
   "scope": "Revisions published from a draft after this change, and the agents they change.",
   "premises": [
    "Q20 of specs/481-live-console-drafts was answered A: the name goes with the draft and is not kept with the revision.",
    "docs/security.md says that the name is stored with the draft and deleted with it.",
    "A publish without a draft stores the name with the revision for good.",
    "Published revisions are never changed."
   ],
   "consequences": "Decides whether personal data stays in published revisions without an end date, and whether this fix is built.",
   "prerequisites": [],
   "options": {
    "A": "Yes, keep the name for good, as a publish without a draft does. The security document and its test change, and an independent agent reviews the privacy effect before I ask for approval.",
    "B": "No, the earlier answer stays. Releases keeps saying \"Author not recorded\" for revisions from drafts, and #652 is closed without a change.",
    "Short": "A different short answer (at most 5 words)"
   },
   "recommendation": "A",
   "rationale": "It is what #652 asks for, and revisions published without a draft already keep the name. Now that drafts are on in int, every new revision would otherwise have no author.",
   "requirements": [
    "spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:f04357b2adee97e08b9f31a82183f89fba977145",
    "presentation_id": "P652C1",
    "status": "ready"
   }
  }
 ]
}
```
