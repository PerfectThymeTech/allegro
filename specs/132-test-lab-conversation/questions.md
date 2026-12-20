---
feature: 132-test-lab-conversation
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

Reply on [PR #294](https://github.com/PerfectThymeTech/allegro/pull/294) in
one comment starting with `@copilot`. For example, to choose all recommendations:
`@copilot Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`.
Use a letter, `yes` for the recommendation, or your own answer in five words
or fewer for each question. These answers clarify the [draft](spec.md);
they do not approve implementation.

## Q1: Layout and audio devices

**Question:** How should the conversation, side panel and audio device controls fit together? (FR-009, FR-019, FR-020)

Why it matters: Testers need to see who is speaking and which channel is live without losing access to their headset settings.

**Recommended:** Option A - Keep the session bar, thread and composer together, with “Behind the scenes” to the right and below at 1180 px or less. Put the device controls in a keyboard-accessible “Audio devices” popover by the mic.

| Option | Description |
| --- | --- |
| A | Use the proposed layout and popover for Microphone, Output, Refresh devices and Choose output device. |
| B | Keep the same conversation and panel layout but put device controls in an expandable row above the composer. |
| C | Stack the panel below at every width and keep the device controls inline. |

## Q2: Agent names for tester-only users

**Question:** Which agent names from the tested revision may a tester without editor access receive? (FR-001, FR-005)

Why it matters: Testers need names at handovers without gaining access to prompts, routing rules or drafts.

**Recommended:** Option A - Allow only the tested revision's name list for matching agents to replies. It supports immediate handovers without sending editor configuration or displaying IDs.

| Option | Description |
| --- | --- |
| A | Make all display names in the tested revision available for this session, with no other configuration. |
| B | Reveal names only as agents participate, showing “Agent name unavailable” while a name cannot be resolved. |

## Q3: Starting a conversation

**Question:** Should the first valid send or mic press start a session directly, or should testers always choose “New session” first? (FR-003, FR-010)

Why it matters: When optional recording is available, testers must see the disclosure and have a fresh, default-off choice before the microphone opens.

**Recommended:** Option A - Let the first send start Text and the mic or eligible Space shortcut start Voice. Show the recording choice by the composer before voice starts when available, and in the Voice choice for “New session”.

| Option | Description |
| --- | --- |
| A | Start directly from the idle composer; also offer the channel chooser through “New session”. |
| B | Start Text directly, but show a confirmation with the recording choice before Voice if recording is available. |
| C | Require “New session” and an explicit channel choice for every start. |

## Q4: Listening and microphone mute

**Question:** In a live voice session, should the large mic and Space be able to undo “Mute microphone”? (FR-007, FR-008)

Why it matters: A tester must know whether speech is being captured and which action can restart it.

**Recommended:** Option A - Use one capture setting. The mic and Space toggle listening, and the bar's mute button shows the inverse, so both controls always describe the same microphone.

| Option | Description |
| --- | --- |
| A | Either control can stop or resume capture. Listening on means mute off, and vice versa. |
| B | Treat mute as a lock. Disable the mic and Space with an explanation until the tester unmutes in the bar. |

## Q5: Space in an empty message box

**Question:** Before a session starts, what should Space do when the empty Message box has focus? (FR-006, FR-007)

Why it matters: A keyboard user beginning to type should not unexpectedly open the microphone.

**Recommended:** Option A - Insert a space even when the field is empty. Keep the voice shortcut outside text fields, buttons and selects.

| Option | Description |
| --- | --- |
| A | Always treat Space in Message as text. Whitespace alone cannot be sent. |
| B | Only when idle and Message is completely empty, treat Space as the mic action. Otherwise insert a space. |
