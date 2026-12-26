---
feature: 141-test-lab-turn-trace
gate: clarify
round: 1
status: answered
presentation_id: P141-C1
---

# Open questions: clarify round 1

Four decisions need a person before planning starts. Answer them in one pull
request comment. To accept every recommendation:

`@copilot P141-C1 Q1: A, Q2: A, Q3: A, Q4: A`

You can also answer only some of them; the others stay open. A short answer of up
to five words works too. No product code has changed yet.

```json
{"presentation": {"gate": "clarify", "revision": "spec-r1", "presentation_id": "P141-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}}
```

`spec-r1` is the [spec](spec.md) as published with this round.

## Ready

## Q1: Reading of the images

**Question:** Is the layout below the right reading of the images? (FR-001, FR-004, FR-005, FR-006)

- **Chips:** one row between the caller's message and the reply, aligned with the
  reply: handovers, tool calls, then the time.
- **Trace tab, top to bottom, for one turn:** a heading such as "Last turn · Text"
  with **Show last turn** when an earlier one is selected; the agents as a path;
  one bar per phase, with tools indented under their agent; the total; two small
  cards for time and model steps; and, for voice only, the split of the time to
  first audio with the target.
- **At a glance:** the longest bar shows where the time went.

Why it matters: the image stacks a text turn and a voice turn, but the issue describes one turn at a time. This fixes what gets built and what the visual check compares.

**Recommended:** Option A: it follows the issue text, and the voice part appears only when the shown turn is a voice turn.

| Option | Description |
| --- | --- |
| A | Yes: one turn at a time, without the judges and the buttons below them |
| B | Show the last text turn and the last voice turn together, as in the image |
| Short | Name what to change |

Depends on: none. Covers: [FR-001, FR-004, FR-005, FR-006](spec.md#functional-requirements).
Scope, premises and consequences: Test Lab in Console v2 only. With B, selecting
an earlier turn would need its own rule.

## Q2: Diagram

**Question:** Can this feature go without a new diagram in the docs? (FR-010)

Why it matters: a required diagram must be drawn, listed in the diagram index and kept up to date.

**Recommended:** Option A: the docs of #125 already show when the timing is sent, and this feature only displays it.

| Option | Description |
| --- | --- |
| A | Yes, no diagram: describe the trace in text and link to the existing diagrams |
| B | No, add a diagram of how a timing reaches the chips and the Trace tab |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope, premises and consequences: `docs/management-frontend.md`. The existing
diagrams are in `docs/conversation-endpoints.md`, section Turn timing.

## Q3: The last turn while its timing is missing

**Question:** While the newest turn has no timing yet, should the Trace tab keep showing the turn before it? (FR-007, FR-008)

Why it matters: when the voice model answers by itself, the timing arrives only when the caller speaks again or the test ends. Until then the page can't tell a late timing from a missing one.

**Recommended:** Option A: the issue says that a turn appears when its timing arrives, and the tab never claims that a timing is missing when it is only late.

| Option | Description |
| --- | --- |
| A | Yes. The newest turn replaces it when its timing arrives. If the turn ends without timing, the tab shows it with "Timing isn't available for this turn." |
| B | No. Switch as soon as the caller's message appears, and say "Timing appears after the turn" until it arrives |

Depends on: none. Covers: [FR-007, FR-008](spec.md#functional-requirements).
Scope, premises and consequences: a turn counts as ended without timing when it
fails, when the next turn starts, or when the test ends. With A, the heading of
the tab still says "Last turn" for the turn before.

## Q4: How to select a turn

**Question:** Should every turn get a small **Show trace** button that selects it? (FR-007)

Why it matters: the issue asks for mouse and keyboard but doesn't name the control. It also decides whether a turn without chips can be selected.

**Recommended:** Option A: one clear button works for mouse, keyboard and screen reader, and text in the messages can still be marked and copied.

| Option | Description |
| --- | --- |
| A | Yes, on every turn that has ended, also without timing. It selects the turn and opens the Trace tab |
| B | Make the row of chips the button. Turns without timing then can't be selected |
| C | Make the whole message clickable. Marking text to copy then gets harder |

Depends on: none. Covers: [FR-007, FR-012](spec.md#functional-requirements), [SC-003](spec.md#measurable-outcomes).
Scope, premises and consequences: the keyboard focus stays on the button, so the
tester keeps their place in the conversation.

## Blocked

None.

## Settled

None. The issue itself decided the data source, the name rule, the target, how
long timings are kept and which components are reused, so these aren't asked again.
