---
feature: 123-shared-ui-controls
gate: analyze
round: 1
status: answered
---

# Answered questions: analyze pass 1

The seven clarification answers remain in [the spec](spec.md#clarifications).
All 32 requirements and eight success criteria map to the 37 tasks. These
two findings affect what the tests must prove. Implementation has not been
approved.

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` selects the recommendation. Only Q2 can be accepted
as a known risk, with `accept Q2: <reason>`. Answers trigger another
analysis pass, not approval.

## Q1: Rapid toast replacements

**Question:** If two results arrive before the first toast appears, should
the status region announce only the newest or both results? (I1, HIGH)

Why it matters: the [rapid-toast edge case](spec.md#edge-cases) says only
the newest shows and is announced. FR-021 and SC-006 say once per toast,
but [the model](data-model.md#confirmation-lifetime-fr-021-fr-022) and
T027 say once per result. Two results can produce only one visible toast.
An announcement already delivered cannot be withdrawn.

**Recommended:** Option A: count one announcement per displayed toast.
Skip a result replaced before display, but announce the replacement of an
already visible toast once, even if the text repeats. This preserves the
no-queue rule. Browser tests can count status updates; the manual check
verifies speech.

| Option | Description |
| --- | --- |
| A | Align the model, UI contract and T027 with the spec: test replacements before and after display separately. |
| B | Change the rapid-toast edge case and SC-006 to require a status update per result, even if not displayed. Update the contract and T027 accordingly. |
| Short | Your own resolution (10 words or fewer) |

**Answer** (@marvinbuss, PR comment 7712460882): A. Announce once per
displayed toast. Test replacements before and after display separately,
including repeated text and manual speech verification.

## Q2: Disabled control coverage

**Question:** How should the tests verify that every disabled and busy
example rejects activation in both themes? (C1, MEDIUM)

Why it matters: [SC-002](spec.md#measurable-outcomes) covers every example.
T008 checks buttons, T013 checks field states, T019 skips disabled options,
T020 checks stepper limits and T031 checks disabled styling. Those checks
could miss a muted switch or slider that still changes by pointer or key.

**Recommended:** Option A: add one shared browser matrix to T031. For each
family check the reported disabled state, attempt pointer and relevant
keyboard input, and assert no change to value, selection, navigation or
owner activation count. Check skipped Tab stops without forcing focus.

| Option | Description |
| --- | --- |
| A | Add the cross-family checks to T031 in `tasks.md` using the complete gallery. |
| B | Put equivalent checks in T008, T013, T019 and T020 so each story verifies its own examples first. |
| C | Accept the coverage risk with a reason; SC-002 still applies. |
| Short | Your own resolution (10 words or fewer) |

**Answer** (@marvinbuss, PR comment 7712460882): A. Use the shared T031
matrix for every disabled and busy example in both themes. No risk accepted.
