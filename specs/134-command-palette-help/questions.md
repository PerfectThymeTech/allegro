---
feature: 134-command-palette-help
gate: clarify
round: 1
status: answered
presentation_id: C134-1
---

# Clarify round 1: answered

**Answers: Q1 A, Q2 A, Q3 A, Q4 A** ([reply](https://github.com/PerfectThymeTech/allegro/pull/360#issuecomment-8086192108)).
Decided by Copilot under @marvinbuss's
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
to apply recommended options, not answered by him personally. The
[spec](spec.md#clarifications) holds the results. This is not an implementation approval.

Presentation ID: **C134-1**, for the [specification](spec.md) at
[728e6097](https://github.com/PerfectThymeTech/allegro/blob/728e6097/specs/134-command-palette-help/spec.md).

Answer in one pull request comment that starts with `@copilot`. To accept every
recommendation:

`@copilot C134-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

Use a letter to choose another option, for example `Q3: B`. Questions you leave
out stay open. These answers don't approve implementation.

## Presentation

```json
{"gate": "clarify", "revision": "728e6097", "presentation_id": "C134-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Ready

## Q1: Layout

**Question:** Should the dialog and top bar follow the images in the issue?

Why it matters: it sets what people see first and the order a screen reader follows.

**Recommended:** Option A: It matches the issue, and the type label already tells results apart. At a glance: type a name, press Enter.

| Option | Description |
| --- | --- |
| A | As in the images: one flat list in a centred dialog, name on the left and type on the right, key hints below. Pages come first, then agents, then settings. Help opens a small popover from its top bar icon. |
| B | The same dialog, but with a heading above each group: Pages, Agents, Settings. |
| C | The same flat list, but agents and settings appear only after typing. |

Depends on: none. Covers: [FR-001, FR-002, FR-005, FR-007, FR-008](spec.md#functional-requirements).
Scope, premises and consequences: Layout and reading order of the dialog, search button and Help. Issue #134 and the v2 shell as merged at 10c898c. Sets what users see first and the order screen readers follow.

## Q2: Diagram

**Question:** Does this change need a new diagram in the documentation?

Why it matters: it decides whether a diagram is part of the work.

**Recommended:** Option A: One dialog with a short list of sources is easy to explain in a few sentences.

| Option | Description |
| --- | --- |
| A | Not required. Describe the dialog, its sources and the link addresses in text. |
| B | Required. Add a diagram of how the dialog gets its results and opens them. |

Depends on: none. Covers: [constitution Principle III](spec.md#functional-requirements).
Scope, premises and consequences: Documentation evidence for the feature. Issue #134 and the v2 shell as merged at 10c898c. Decides whether a diagram and its index entry are part of the work.

## Q3: Channels settings

**Question:** Which Channels settings should an editor be able to find?

Why it matters: it decides whether typing a name such as "idle timeout" finds anything.

**Recommended:** Option A: The issue says that finding a setting means knowing its page. With sections only, an editor must still know which one holds it.

| Option | Description |
| --- | --- |
| A | The four available sections (Voice, Text, Handovers, Service) and each editable setting by its name, such as Idle timeout. A setting opens its section. |
| B | Only the four available sections. |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope, premises and consequences: Channels entries in the dialog. Issue #134 and the v2 shell as merged at 10c898c. Decides whether typing a setting name such as idle timeout finds anything.

## Q4: Links and sign-in

**Question:** If someone opens a link to an agent or section while signed out, should it still be selected after they sign in?

Why it matters: keeping the selection means sign-in accepts more return addresses, which needs extra security checks.

**Recommended:** Option A: The dialog is only used while signed in, so the issue's goal is met without changing sign-in. It can be added later if people share links.

| Option | Description |
| --- | --- |
| A | No. After sign-in the page opens without the selection. Links work fully for signed-in users. |
| B | Yes. Sign-in keeps the agent or section, after checking that it is a known kind of value for that page. |

Depends on: none. Covers: [FR-003, scope fact `security`](spec.md#functional-requirements).
Scope, premises and consequences: Agent and section addresses across sign-in. Issue #134 and the v2 shell as merged at 10c898c. Keeping the selection widens the return addresses that sign-in accepts, which needs security checks.
