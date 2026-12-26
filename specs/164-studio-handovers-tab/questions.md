---
feature: 164-studio-handovers-tab
gate: clarify
round: 1
status: answered
presentation_id: P164-C1
---

# Clarify round 1: four decisions for the Handovers tab

Presentation ID: **P164-C1**, for the [specification](spec.md) at revision ef57e386.
Answer in one comment on the pull request, for example:

`@copilot P164-C1 Q1: A, Q2: A, Q3: B, Q4: A`

`Q1: yes` accepts a recommendation. Questions you leave out stay open.

## Answers

Q1: A, Q2: A, Q3: B, Q4: A, posted from @marvinbuss's account on 2026-12-26
([comment](https://github.com/PerfectThymeTech/allegro/pull/405#issuecomment-8104048981)). Copilot decided them under his
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685);
they aren't his personal decisions. All are integrated in the
[specification](spec.md#clarifications).

## Ready

## Q1: Layout and reading order

**Question:** Is this the right structure for an ordinary agent's tab: one flat list with colleagues first, then connected communities, then one locked Routing row, then locked Goodbye, and "Add a handover target" below?

Why it matters: the image shows only a colleague and Goodbye, so the place of
the other rows is open. At a glance, an editor should see who the agent can hand
over to, and which rows can be removed.

**Recommended:** Option A: It keeps the image's look and puts what the editor can change first.

| Option | Description |
| --- | --- |
| A | One flat list in that order. The Routing row names the communities it reaches from here in its second line. A row that isn't offered keeps its place and says so. |
| B | The same order under headings: Same community, Connected communities, Always available. |
| C | As A, but each community that Routing reaches gets its own locked row below Routing. |

## Q2: Diagram

**Question:** Does this feature need a new diagram in the documentation?

Why it matters: without your decision, the process requires a diagram and an
entry in the diagram index.

**Recommended:** Option A: The rules for handovers don't change, so text in the two guides is enough.

| Option | Description |
| --- | --- |
| A | Not required. Describe the tab in the management and configuration guides. |
| B | Required. Add a diagram of the four kinds of handover and who controls them. |

## Q3: Removing a community from Routing

**Question:** Should a dialog ask for confirmation before a community is removed from Routing's list?

Why it matters: the issue asks for a dialog only for connected communities. This
removal reaches further: agents of every community that isn't connected to it
lose the way there.

**Recommended:** Option B: The effect is wider than for a connection, which does get a dialog.

| Option | Description |
| --- | --- |
| A | No dialog. The change stays in the draft until publishing, and the community can be added again. |
| B | A dialog that says that Routing no longer leads callers to this community. |

## Q4: Welcome's handover to Routing

**Question:** Should Welcome's row say that the handover happens automatically, and be left out of the comparison with the call runtime?

Why it matters: the runtime moves callers from Welcome to Routing itself, so
its list of offered handovers for Welcome is empty. The issue wants the row shown,
and also wants the offered rows to equal the runtime's list.

**Recommended:** Option A: Both criteria hold, and the runtime stays unchanged.

| Option | Description |
| --- | --- |
| A | Show it as locked with "Happens automatically after the greeting". It doesn't count as offered, so the comparison expects none for Welcome. |
| B | Show it as offered like the other rows, with Welcome as a named exception in the comparison. |

## Settled

These follow from the issue or #150, so they aren't questions:

- Handovers from colleagues *to* the selected agent leave this tab, where today
  they can also be removed. They stay on the colleague's own tab. The number in
  the header changes accordingly.
- The header's "Changed in draft" label doesn't react to handover changes (#150,
  FR-003).

<!-- presentation: {"gate": "clarify", "revision": "ef57e386", "presentation_id": "P164-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []} -->
