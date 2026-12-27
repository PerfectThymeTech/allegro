---
feature: 372-judge-turn
gate: clarify
round: 1
status: answered
presentation_id: P372-1
---

# Three questions about judging a turn

**Presentation ID: P372-1**

Answer in one pull request comment, for example `@copilot P372-1 Q1: A, Q2: A, Q3: A`.
Questions that you leave out stay open. `Q1: recommended` accepts the recommendation,
and a short answer in your own words (up to five words) works too.

The questions belong to the [spec](https://github.com/PerfectThymeTech/allegro/blob/a4af4b9d1dad0ab65a85e3a931312083297ef54e/specs/372-judge-turn/spec.md).

## Ready

## Q1: Missing tool results

**Question:** What should happen with a judge that uses a model and needs to see what the tools returned? (FR-004)

Why it matters: the timing of a turn names the agents and tools, but not what the tools returned. **Grounded answer** checks facts against exactly that.

**Recommended:** Option A: the result stays honest and needs only what the issue decided. The downside is that Grounded answer will often say Unsure for answers with facts from a tool.

| Option | Description |
| --- | --- |
| A | Ask it, and tell it that the tool results are missing. It says Unsure if it can't decide without them |
| B | Don't ask judges with a model that read the trace |
| C | In text sessions, also give it the stored tool results. This goes beyond what the issue decided, and voice sessions would still lack them |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).

**Answer:** A. Ask the judge and tell it that the tool results are missing. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in [this comment](https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810).

## Q2: Agent and tool names

**Question:** How should agent and tool names stay hidden from testers without the editor role, when a judge can write them in its sentence? (FR-011)

Why it matters: Test Lab shows these testers only "Agent" and "Tool" today (#141). **Try it** never had this problem, because only editors can use it.

**Recommended:** Option A: testers can use the feature as the issue says, and a name that the judge never got can't appear in its sentence.

| Option | Description |
| --- | --- |
| A | For these testers the judge gets "Agent 1" and "Tool 1" instead of the names. Editors see the real names |
| B | Only editors can judge a turn |
| C | Show the sentence as it is, even if it holds a name |

Depends on: none. Covers: [FR-011](spec.md#functional-requirements).

**Answer:** B. Only editors can judge a turn. Testers without the editor role don't see the section. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in [this comment](https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810).

## Q3: Counting the limits

**Question:** How should Try it's limit of 10 tries a minute and the limit of 20 turns count here? (FR-008)

Why it matters: one click can ask up to ten judges. If each judge were a try, a single turn could use up the whole minute.

**Recommended:** Option A: the limit then follows what a person does, and at most two judge calls still run at a time.

| Option | Description |
| --- | --- |
| A | One click on **Judge this turn** or **Retry** is one try, shared with **Try it** on the Judges page. Retry doesn't count toward the 20 turns |
| B | Each asked judge is one try, so a turn with ten judges uses up the minute |
| C | Only the 20 turns count. There is no limit per minute in Test Lab |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).

**Answer:** A. One click is one try, shared with **Try it**. Retry doesn't count toward the 20 turns. Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in [this comment](https://github.com/PerfectThymeTech/allegro/pull/462#issuecomment-8126757810).

## Good to know

These points follow from the issue or the code. Object in the same comment if one is wrong.

- **Today only Tool use would be asked.** Only the two rules can count for the release gate,
  and **Correct handover** needs the expected agent of a case. Judges with a model follow
  with #460 (PR #461).
- **The runtime needs a small change.** It reads traces only from conversations of runs, so
  it has to accept the timing of a turn instead.
- **Turns without an answer** can't be judged. Turns of an ended session can be judged while
  they are shown.
- **Unsure** counts as a result that didn't pass, for example "2 of 3 passed".
- **A judged turn isn't judged again.** Only errors can be retried.
- **Understood speech** goes from the page to the server and the judges' model for this.
  It isn't stored or logged.

## Record

```json
{"gate": "clarify", "revision": "commit:a4af4b9d1dad0ab65a85e3a931312083297ef54e", "presentation_id": "P372-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
