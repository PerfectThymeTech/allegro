---
feature: 154-release-draft-review
gate: clarify
round: 1
status: answered
presentation_id: P154-C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P154-C1 Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

Name any or all questions in one reply. Omitted ones stay open. `Q2: yes`
accepts that recommendation. Short answers allow five words. Write
`defer Qn: <reason>` to defer a low-impact question.

Q3 matters most: it replaces a privacy rule that people approved in #129.

### Presentation

```json
{"gate": "clarify", "revision": "e042973", "presentation_id": "P154-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7"], "prior_ids": []}
```

## Ready

## Q1: Layout

**Question:** How should the draft review be arranged on the Releases page? (FR-001, FR-002, FR-005)

Why it matters: It decides the reading order on screen, by keyboard and when the cards stack.

**Recommended:** Option A: list left with drafts on top, one card right with steps, changes, lines, then history. This is the issue's image without its third column, which belongs to #166.

| Option | Description |
| --- | --- |
| A | Drafts sit above live in the list. The one card on the right shows, in order: steps, changes, lines of the selected change, history. Cards stack in the same order |
| B | As A, but history comes before the changes |
| C | As A, but history stays closed until opened |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-001, FR-002, FR-005 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md).
Premises: #138 keeps the list on the left and one card on the right.
Consequences: Sets the visual decision and the reading order.

## Q2: Diagram

**Question:** Does this feature need a diagram? (FR-006)

Why it matters: Loading has several outcomes: no draft, replace, cancel and refused.

**Recommended:** Option A: yes, one flow for loading and publishing. It makes those outcomes easy to check, and the guide already has a draft flow to extend.

| Option | Description |
| --- | --- |
| A | Yes: one flow for loading a revision and publishing it, added to the existing draft flow in the configuration guide |
| B | No: text is enough |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-006 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md).
Premises: The configuration guide already has a personal draft flow.
Consequences: Sets the diagram decision.

## Q3: Who can read a colleague's draft

**Question:** May every editor read other editors' full drafts, including unpublished prompts and the author's name? This replaces the rule in #129 that only the owner can read a draft. (FR-001, FR-003, FR-010)

Why it matters: #129 deliberately kept drafts private, and #154 asks for the opposite. Editors must know that what they save is visible.

**Recommended:** Option A: yes, read-only, with the author's name stored in the draft. The issue asks for it, every editor can already read all published prompts, and no approver role exists yet.

| Option | Description |
| --- | --- |
| A | Yes, every editor, read-only. The author's sign-in name is stored with the draft and deleted with it. Save draft says that other editors can read it |
| B | Only drafts that their author chooses to share |
| C | No: show only the author and the number of changes, not the content |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-001, FR-003, FR-010 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md), [spec 129](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/129-per-user-drafts/spec.md).
Premises: Specification 129 FR-003 grants no peer access to draft content, differences or audit; Issue #154 asks for other users' drafts, read-only, with their author.
Consequences: Changes who can read unpublished prompts and names; needs a privacy and security review before activation.

## Q4: What the history shows

**Question:** What should the draft's history show, and to whom? (FR-009)

Why it matters: #129 records the action, time and outcome, but not which item changed. The image shows item names.

**Recommended:** Option A: recorded actions with time, for everyone who can read the draft. It uses only what is recorded, as the issue says, and stores nothing more about people's work.

| Option | Description |
| --- | --- |
| A | Recorded actions of this draft, such as "Saved" or "Discarded", with time, for everyone who can read the draft |
| B | As A, but only for the author |
| C | Also name the changed item, which means recording item names from now on |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-009 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md), [spec 129](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/129-per-user-drafts/spec.md).
Premises: Draft records hold action, time, outcome and account, without item names; The issue rules out a new audit store.
Consequences: A and C let readers of a draft see when its author worked on it.

## Q5: Where it works after merge

**Question:** Should this stay in the disposable test host until drafts are activated (#298)? (FR-001 to FR-009)

Why it matters: #129's drafts run only there. No deployed environment, including int, has drafts today.

**Recommended:** Option A: yes, stay in the test host. Activating drafts needs its own review, and this keeps the first merge small and reversible.

| Option | Description |
| --- | --- |
| A | Yes: deployed environments keep today's Releases page. #298 activates drafts and this review together |
| B | No: also activate drafts in int with this feature, including the reviews #298 requires |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-001 to FR-009 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md), [spec 129](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/129-per-user-drafts/spec.md).
Premises: Personal drafts are mounted only in the synthetic test host; #298 tracks draft activation.
Consequences: With A, the merge gives deployed users nothing new yet. With B, the scope grows to storage, retention and recovery in int.

## Q6: Comparison after live moved on

**Question:** When live moved on after the draft was started, what should the changes show? (FR-002, FR-008)

Why it matters: Comparing everything with live would show a colleague's new publication as if this draft undid it.

**Recommended:** Option A: only the items this draft changed, each against live now. It answers "what did I change?" against what is live now, without blaming the draft for others' work.

| Option | Description |
| --- | --- |
| A | Only the items this draft changed, each compared with live now, plus a notice to update the draft before publishing |
| B | Every difference between the draft and live, including what others published |
| C | The changes against the revision the draft started from, with a notice |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-002, FR-008 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md).
Premises: A draft keeps the live revision it started from until its author updates it; Publishing an outdated draft is already blocked.
Consequences: Decides which changes an approver sees for an outdated draft.

## Q7: Earlier revision that fails today's checks

**Question:** What should happen when an earlier revision no longer passes today's validation? (FR-006, FR-007)

Why it matters: An old revision can use something that is no longer allowed, such as a removed tool. Today a draft with errors can't be saved.

**Recommended:** Option A: refuse to load it, say why and keep the current draft. It keeps the rule that a saved draft is always valid, and the editor learns the reason at once.

| Option | Description |
| --- | --- |
| A | Refuse to load it, say why, and keep the current draft. Problems that only block publishing still load and show at publish |
| B | Load it anyway, show the problems, and block publishing until they are fixed |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: FR-006, FR-007 in [spec 154](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/154-release-draft-review/spec.md), [spec 129](https://github.com/PerfectThymeTech/allegro/blob/e0429738ea0ec3dcf39368098968e5369a99dc3e/specs/129-per-user-drafts/spec.md).
Premises: Saving a draft already refuses an invalid configuration; The issue requires today's validation before publishing.
Consequences: With B, drafts could hold errors, which changes how both editors open and save them.

## Blocked

None.

## Settled

All answered in [one comment](https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8085369829) (P154-C1, revision e042973), posted by the
Copilot app from @marvinbuss's account under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

- Q1: A, list left with drafts on top, one card right; the third column belongs to #166. Covers: FR-001, FR-002, FR-005.
- Q2: A, yes, one flow, added to the draft flow in the configuration guide. Covers: FR-006.
- Q3: A, yes, every editor, read-only; decided by Copilot under the standing instruction and not confirmed by @marvinbuss himself; replaces [owner only in #129](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436). Covers: FR-001, FR-003, FR-010.
- Q4: A, recorded actions with time, for everyone who can read the draft; no item names. Covers: FR-009.
- Q5: A, yes, test host only; #298 activates both together. Covers: FR-001 to FR-009.
- Q6: A, only the items this draft changed, each against live now, plus the notice. Covers: FR-002, FR-008.
- Q7: A, refuse to load it, say why and keep the current draft. Covers: FR-006, FR-007.
