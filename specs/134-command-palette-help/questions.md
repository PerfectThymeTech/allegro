---
feature: 134-command-palette-help
gate: analyze
round: 2
status: open
presentation_id: A134-2
---

# Analyze round 2: one open question

Presentation ID: **A134-2**, for the [plan](plan.md) and [tasks](tasks.md) at
[66012829](https://github.com/PerfectThymeTech/allegro/blob/66012829/specs/134-command-palette-help/plan.md).

Answer in one pull request comment that starts with `@copilot`, for example:

`@copilot A134-2 Q11: A`

This answer doesn't approve implementation. That question follows once a new
check of the plan finds nothing open.

## Analysis scan

```json
{"revision": "66012829", "pass": 4, "finding_ids": ["F7"]}
```

## Presentation

```json
{"gate": "analyze", "revision": "66012829", "presentation_id": "A134-2", "ready_ids": ["Q11"], "prior_ids": ["C134-1"]}
```

## Ready

## Q11: Agents in the dialog

**Question:** Should the dialog offer exactly the agents that Agent Studio would show in this browser tab?

Why it matters: Agent Studio can keep showing an older version after another
editor publishes. The dialog could then offer an agent that Agent Studio can't open yet.

**Recommended:** Option A: The issue asks for the agents that Agent Studio shows, and every result then opens.

| Option | Description |
| --- | --- |
| A | Yes. The dialog uses the same rule as Agent Studio: whatever this tab already has open and would keep, otherwise the stored version. An agent that someone else published later appears once Agent Studio loads that version. |
| B | Only for unpublished edits, as the plan says now. Without edits the dialog lists the newest stored agents, so one that Agent Studio hasn't loaded yet opens as Item unavailable. |
| Short | Provide a different short answer (10 words or fewer) |

Depends on: none. Covers: [FR-003](https://github.com/PerfectThymeTech/allegro/blob/66012829/specs/134-command-palette-help/spec.md#functional-requirements); F7 (LOW), [plan design](https://github.com/PerfectThymeTech/allegro/blob/66012829/specs/134-command-palette-help/plan.md#design) and T004.
Scope, premises and consequences: which agents the dialog lists for editors.
F7 is F5 (MEDIUM) back after a fix: I first covered only unpublished edits
(agent decision Q9), and that left this case open. A person therefore decides it.
The server's role check stays the same with both options.

## Settled

These are agent decisions, not human answers. The approval question will list
them again, and you can overturn any of them there.

- Q5 (F1, MEDIUM): each kind of result names the page it needs, so later results for testers need no dialog change.
- Q6 (F2, LOW): Help says that Esc closes the Agent Studio settings only when they cover the canvas.
- Q7 (F3, LOW): sections and settings show different types, because Voice is the name of both.
- Q8 (F4, LOW): opening a result moves the focus to the page content.
- Q9 (F5, MEDIUM): the dialog shows agents with this tab's unpublished edits, after the server's role check. Q11 may extend this.
- Q10 (F6, LOW): the shortcut does nothing while another dialog is open, but works from open Help.

Clarify round 1 (C134-1, Q1 to Q4) is answered. Its results are in the
[spec](spec.md#clarifications), and the original list is in
[questions.md at 9d516397](https://github.com/PerfectThymeTech/allegro/blob/9d516397/specs/134-command-palette-help/questions.md).
