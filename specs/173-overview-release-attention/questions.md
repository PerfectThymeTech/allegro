---
feature: 173-overview-release-attention
gate: clarify
round: 1
status: answered
presentation_id: P173-C1
---

# Answered question: clarify round 1

## Ready

## Q1: Testers and Releases

**Question:** What should the Release card offer testers, who can't open Releases today? (FR-005)

Why it matters: the issue gives testers **Open Releases**, but that page refuses them, so the button would lead nowhere.

**Recommended:** Option A: testers still see what is live, and nobody gets new access.

| Option | Description |
| --- | --- |
| A | Only the live revision, no button |
| B | Open Releases, and testers may read the revisions there |
| Short | Provide a different short answer (5 words) |

**Answer:** A, in [this reply](https://github.com/PerfectThymeTech/allegro/pull/443#issuecomment-8117126419).
Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
not a personal decision of @marvinbuss.

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/4a829ae3c9f7fc6d32b2172dfcc16b19403d97b7/specs/173-overview-release-attention/spec.md#functional-requirements), [SC-002](https://github.com/PerfectThymeTech/allegro/blob/4a829ae3c9f7fc6d32b2172dfcc16b19403d97b7/specs/173-overview-release-attention/spec.md#measurable-outcomes).

Scope, premises and consequences: this concerns only testers who aren't editors. Releases is
for editors only since [#138](https://github.com/PerfectThymeTech/allegro/blob/4a829ae3c9f7fc6d32b2172dfcc16b19403d97b7/specs/138-releases-history/spec.md),
and so are drafts since [#154](https://github.com/PerfectThymeTech/allegro/blob/4a829ae3c9f7fc6d32b2172dfcc16b19403d97b7/specs/154-release-draft-review/spec.md).
A drops one button from the issue. B shows testers past prompts and the names of past
publishers; it makes this change high-risk and needs a security and privacy review.

## Blocked

None.

## Settled

None.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:4a829ae3c9f7fc6d32b2172dfcc16b19403d97b7", "presentation_id": "P173-C1", "ready_ids": ["Q1"], "prior_ids": []}
```
