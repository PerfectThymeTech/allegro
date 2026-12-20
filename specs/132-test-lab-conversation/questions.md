---
feature: 132-test-lab-conversation
gate: clarify
round: 2
status: open
---

# Open question: Test Lab, clarify round 2

Reply on [PR #294](https://github.com/PerfectThymeTech/allegro/pull/294)
with `@copilot Round 2 Q1: A` or `@copilot Round 2 Q1: B`. This is a
clarification, not implementation approval.

The [answered first round](https://github.com/PerfectThymeTech/allegro/blob/40f7cf694cbcb62749003440926fb59211899155/specs/132-test-lab-conversation/questions.md)
settled layout and tester-only access. Neither decision is reopened.

## Q1: Voice announcements

**Question:** When should a screen reader announce a speaker's words if the speaker pauses and then continues? (FR-006, SC-002)

Why it matters: Waiting for the next speaker can leave a tester unaware of a reply, but a pause can split a sentence.

**Recommended:** Option A - Announce the accumulated words once after one second without new transcript text, or sooner on speaker change or session end. This lets a tester hear a reply without having to speak first.

| Option | Description |
| --- | --- |
| A | A pause of at least one second closes the displayed turn. Later words start another; never repeat earlier words. |
| B | Keep the same speaker's words together across pauses. Announce once only when the speaker changes or the session ends. |

You can reply with the option letter (e.g., "A"), accept the recommendation by saying "yes" or "recommended", or provide your own short answer.

For example, if “Your balance” and “is zero” arrive two seconds apart,
A announces the two parts separately; B announces the full sentence later.
Neither option announces every fragment as it arrives.

The [voice service](https://github.com/PerfectThymeTech/allegro/blob/40f7cf6/docs/conversation-endpoints.md?plain=1#L334) sends timed
fragments, not a final-turn signal. This decision affects only presentation,
never [proof of speech or consent](https://github.com/PerfectThymeTech/allegro/blob/40f7cf6/docs/configuration-guide.md?plain=1#L171),
the runtime, retention or text replies.
