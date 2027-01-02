---
feature: 721-move-version-stages
gate: clarify
round: 1
status: answered
presentation_id: C721-1
---

# Open questions: clarify round 1

Five decisions are needed before the plan. Presentation ID: **C721-1**.

**How to answer:** add one comment to the pull request that starts with `@copilot`.

- To accept every recommendation: `@copilot C721-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes`
- To choose yourself: `@copilot C721-1 Q1: B, Q2: A, Q3: yes`. Questions you leave out stay open.

```json
{"gate": "clarify", "revision": "commit:8be7be6b70304961e56e93c009ebf8b555d72824", "presentation_id": "C721-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```

The questions refer to the [spec](spec.md) at this revision.

## Ready

## Q1: What the public summary shows

**Question:** How much of a version may the summary of a run show, although everybody can read it? (FR-004, FR-016)

Why it matters: This repository is public, and so are the summaries and logs of its runs. Prompts of a later production stage would be public, too.

**Recommended:** Option A: the approver sees what is affected, and the texts stay behind the sign-in of the console.

| Option | Description |
| --- | --- |
| A | Names and kinds of changes, without texts: for example "Agent Billing: prompt changed". Whoever needs the texts imports the file in the console of the target and compares there. |
| B | Everything, also the old and new texts of prompts. This is the easiest to approve, but everything becomes public. |
| C | Only numbers, for example "3 agents changed, 1 voice missing". Names of agents and tools stay private, too, but an approval is almost blind. |

Depends on: none. Covers: [FR-004, FR-016](spec.md#functional-requirements).
Scope, premises and consequences: The repository is public today. A also makes names of agents, tools and voices public. In every option the file itself is never stored in the run.

## Q2: Which quality check counts

**Question:** Which passed quality check in the target allows the workflow to publish, if the target requires one? (FR-009)

Why it matters: Today a result belongs to the draft of one person. The check that an editor starts would therefore never count for the workflow.

**Recommended:** Option A: this is what the issue describes, and it still proves that exactly this content was tested in this stage.

| Option | Description |
| --- | --- |
| A | The latest check of exactly the same content in the target counts, whoever started it. An editor imports the file there as a draft, starts the check, and then the workflow is started again. |
| B | None. If the target requires a check, the workflow always stops, and an editor publishes in the console. |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope, premises and consequences: Matching by content changes the rule only for the workflow, not for editors. It holds for going back, too: a version without a passed check there needs one first. No stage requires a check today.

## Q3: Missing parts

**Question:** What happens if something that the version uses, such as a voice or a tool, is missing in the target? (FR-005)

Why it matters: The import in the console leaves such parts out after an editor has confirmed it. The target would then not get the same version.

**Recommended:** Option A: the issue asks for the same version in every stage, and nobody can overlook a missing tool.

| Option | Description |
| --- | --- |
| A | The run fails and names what is missing. Somebody adds it in the target and starts the workflow again, or an editor uses the import in the console. |
| B | The version is published without these parts. The summary names them, and the approval covers them. |
| C | As A, but the person who starts the workflow can allow missing parts with an extra input. |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: A different address or sign-in of a tool isn't missing: the target uses its own, and the summary names the tool.

## Q4: Access before and after the approval

**Question:** Should the workflow have two separate accesses, one that can only export and check and one that can also publish after the approval? (FR-006, FR-012)

Why it matters: GitHub ties a sign-in to an environment. With one access that is protected by the approval, nobody could see the changes before approving.

**Recommended:** Option A: a run without an approval then can't publish, even if the workflow has a mistake.

| Option | Description |
| --- | --- |
| A | Two accesses for each stage. The first can only export and check and needs no approval. The second can publish and works only in the GitHub environment with the approval. Both work only from the main branch. |
| B | One access with one role, without the approval on the sign-in. Only the order of the steps in the workflow makes it wait. |
| C | One access with the approval on the sign-in. The reviewer approves twice: once to see the changes, and once to publish. |

Depends on: none. Covers: [FR-006, FR-012](spec.md#functional-requirements).
Scope, premises and consequences: A splits the one narrow role of the issue into two and needs a second GitHub environment for each stage, which an administrator creates once. The access that deploys Azure resources is never used, because it can do far more.

## Q5: Confirmations of the console

**Question:** Does the approval in GitHub also count for the two confirmations that the console asks for: a change of platform rules, and the approval by a second person? (FR-010)

Why it matters: An editor must confirm a change of platform rules or voice instructions. A stage can also require that a second person approves in the console.

**Recommended:** Option A: a platform rule can move this way, and the stricter rule of a stage is never replaced by a setting in GitHub that the console can't check.

| Option | Description |
| --- | --- |
| A | Only for the platform rules, and the summary names them clearly. If the stage requires a second person in the console, the run stops and says that an editor has to publish there. |
| B | For both. The GitHub environment must then have a reviewer who isn't the person who started the run. |
| C | For neither. The run stops in both cases, and an editor publishes in the console. |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope, premises and consequences: No stage requires a second person today. In a stage without an approval in GitHub, with A or B the person who starts the run with check only switched off confirms the platform rules.

## Blocked

None.

## Settled

None.

## Answers

Q1 to Q5: A, by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561), with further instructions for Q2,
Q4, the line count, the runbook and the stages document. They are in the
[spec](spec.md#clarifications).
