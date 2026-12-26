---
feature: 151-studio-toolbar
gate: clarify
round: 1
status: answered
presentation_id: P151-C1
---

# Open questions: clarify round 1

Presentation ID: **P151-C1**, for the [specification](spec.md) at
[7b24f7dc](https://github.com/PerfectThymeTech/allegro/commit/7b24f7dc).

The agent paused because these decisions need a human. Answer in one pull
request comment that starts with `@copilot`, for example
`@copilot P151-C1 Q1: A, Q2: yes`. In a live session, answer in chat.

Name any or all questions in one reply; omitted ones stay open. `Q2: yes`
accepts the recommendation. Short answers allow five words. Write
`defer Qn: <reason>` to defer a low-impact question.

## Ready

## Q1: Page structure

**Question:** Should the toolbar and the warnings bar be arranged as the images in #151 show?

Why it matters: It fixes the layout before planning. I read the images as: Add and Test agent at the right end of the toolbar; the bar below the canvas, left of the inspector, with the message on the left and its actions on the right. The images show only one problem, so with several I would show one line per kind of problem, those that block publishing first.

**Recommended:** Option A: it matches the images, and every problem is visible at once.

| Option | Description |
| --- | --- |
| A | As the images show, with one line per kind of problem below the canvas |
| B | As the images show, but only the most important problem, with a control that opens the others |
| C | The bar sits above the canvas instead, with one line per kind of problem |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [spec](spec.md#functional-requirements).
Scope: Layout of the v2 Studio toolbar and warnings bar. Premise: The images show the layout to match, with example names and numbers.
Consequence: Sets the visual decision for the plan.

**Answer:** A: as the images show, one line per kind of problem, blocking ones first ([P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), @marvinbuss)

## Q2: Diagram

**Question:** Does the documentation need a new diagram for this feature?

Why it matters: A diagram has to be maintained with every later change.

**Recommended:** Option B: the flow is one step from a problem to its fix, so text is enough.

| Option | Description |
| --- | --- |
| A | Yes, add a diagram of how a problem is found and fixed |
| B | No, the text describes it |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [spec](spec.md#user-scenarios--testing-mandatory).
Scope: Documentation of the v2 Studio page. Premise: The flow has no branches between systems.
Consequence: Sets the diagram decision for the plan.

**Answer:** B: no new diagram ([P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), @marvinbuss)

## Q3: Entry agent and reachability together

**Question:** Should a community without an enabled entry agent be listed only for its entry agent, and not also as unreachable?

Why it matters: Such a community can't be reached either, but "Add handover from Routing" wouldn't fix it: callers reach it only once its entry agent works.

**Recommended:** Option A: every action in the bar then fixes the problem beside it.

| Option | Description |
| --- | --- |
| A | List it only for its entry agent; it appears as unreachable later if it still is |
| B | List it under both problems |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [spec](spec.md#functional-requirements).
Scope: Which problems the warnings bar lists for one community. Premise: Today's reachability rule needs an enabled entry agent.
Consequence: Changes which communities the reachability message and its two actions cover; the navigation count is the same.

**Answer:** A: listed only for its entry agent ([P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), @marvinbuss)

## Q4: Selection after adding a link

**Question:** What should be selected after an editor adds a handover, community connection or Routing link?

Why it matters: The issue asks for the new item to be selected, but only communities and agents can be selected on the canvas today, not lines.

**Recommended:** Option A: the editor sees the new link in the inspector, and the canvas (#136) stays unchanged.

| Option | Description |
| --- | --- |
| A | The item whose settings list the new link: the source agent, the source community, or the community that Routing now links to |
| B | The target of the new link in all three cases |
| C | The new line itself, which needs selectable lines on the canvas |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [spec](spec.md#functional-requirements).
Scope: Selection after saving the Handover, Community connection and Routing link dialogs. Premise: Lines on the canvas can't be selected today.
Consequence: Option C adds canvas work that the issue lists as out of scope.

**Answer:** A: the item whose settings list the new link ([P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), @marvinbuss)

## Q5: Existing Add a community form

**Question:** Should the Add menu replace the "Add a community" form that the v2 inspector shows when nothing is selected?

Why it matters: #136 put the form there and left the Add menu to this issue. Keeping both gives two ways to add a community on one page.

**Recommended:** Option A: there is one place to add things. Today's page keeps its forms either way.

| Option | Description |
| --- | --- |
| A | Replace it: the empty inspector shows only Tools, and the "Add and tools" button on narrow windows becomes "Tools" |
| B | Keep the form and the button as they are |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [spec](spec.md#functional-requirements).
Scope: Empty state of the v2 Studio inspector and its button below 960 px. Premise: #136 FR-005 and FR-007 require the form and the button in v2.
Consequence: Option A changes approved behavior of #136 in v2 only.

**Answer:** A: the Add menu replaces the form; the narrow-window button becomes "Tools" ([P151-C1](https://github.com/PerfectThymeTech/allegro/pull/351#issuecomment-8083949854), @marvinbuss)

## Blocked

None.

## Settled

None. The issue's *Technical direction* already decides which state is used,
that Disable needs no confirmation, and which rules and actions are reused.

## Presentation record

```json
{"gate": "clarify", "revision": "7b24f7dc", "presentation_id": "P151-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```
