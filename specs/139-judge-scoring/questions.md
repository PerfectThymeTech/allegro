---
feature: 139-judge-scoring
gate: clarify
round: 1
status: answered
presentation_id: P139-C1
---

# Open questions: clarify round 1

Five decisions about the [specification](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md) need a person. Answer them in one
pull request comment that starts with `@copilot`. To accept every recommendation:

`@copilot P139-C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes`

Replace `yes` with a letter or a short answer of up to five words where you want
something else. Questions you leave out stay open. In a live agent session, answer in the chat.

```json
{"presentation": {"gate": "clarify", "revision": "commit:29349e9f6400dcab039403d0109d7e92157f406c", "presentation_id": "P139-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}}
```

## Ready

## Q1: Handovers and tool calls

**Question:** Where should a judge get the handovers and tool calls of a conversation? (FR-004, FR-005)

Why it matters: A run stores only what the assistant said. Correct handover and Tool use can't work without the rest, and Grounded answer needs what the tools returned.

**Recommended:** Option A: all three kinds of judges work and no second copy of the content is made. Scoring normally follows right after the run, so 30 days are enough.

| Option | Description |
| --- | --- |
| A | From the runtime, which already keeps them with its text conversations for up to 30 days. It reads them when it judges and returns only the result. Nothing more is stored. Once they are gone, a judge that needs them gives Error |
| B | Copy them to the run when a conversation ends, including what the tools returned. Judges work as long as the run exists, but more content is stored, without an expiry yet |
| C | Copy only names and outcomes to the run. Both rules work as long as the run exists, but Grounded answer can't compare an answer with what a tool returned |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-004, FR-005](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md#functional-requirements).
Scope, premises and consequences: Scoring and Try it of issue 139: Handovers and tool calls. A run stores the assistant's texts and the conversation ID, but no handovers or tool calls. The runtime keeps tool calls, tool results and handovers of text conversations under the caller's key, for at most 30 days. The setting for trace includes what the tools returned. Decides what the new endpoint reads, what is stored and how long an old conversation can be tried. With A, a result can't be recalculated after 30 days.

## Q2: Judges of a run

**Question:** Which judges, in which version, should score the conversations of a run? (FR-002, FR-010)

Why it matters: A test case doesn't name its judges, and someone can change a judge while a run is going on.

**Recommended:** Option A: results within a run stay comparable, and nothing needs to be chosen. C needs a control on the page of #167.

| Option | Description |
| --- | --- |
| A | All judges that aren't archived and apply to datasets, in the version they have when the run starts. All conversations of a run are scored alike |
| B | The same judges, in the version they have when each conversation is scored. One run can then mix versions |
| C | The person who starts the run chooses the judges |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-002, FR-010](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md#functional-requirements).
Scope, premises and consequences: Scoring and Try it of issue 139: Judges of a run. Cases and datasets have no list of judges; only simulated callers name theirs. Judges say themselves whether they apply to datasets, callers or both. There can be at most 50 judges. Decides what a run remembers at its start and how many model calls it causes: up to one or two for each conversation and judge. A new judge scores only later runs.

## Q3: Failed tool calls

**Question:** How should a Tool use judge say whether failed calls count against it? (FR-005)

Why it matters: The issue makes this a choice of the judge, but judges have no such setting today. The page from #131 says that no call may fail.

**Recommended:** Option A: it is what the issue describes, and existing judges keep the rule they show today.

| Option | Description |
| --- | --- |
| A | Add a switch, "Failed calls count as a fail", to Tool use. It is on for new and existing judges |
| B | No switch: a failed call always means Fail, as the page says today |
| C | No switch: a failed call never matters |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-005](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md#functional-requirements).
Scope, premises and consequences: Scoring and Try it of issue 139: Failed tool calls. The stored Tool use judge has no field for failed calls. FR-007 of issue 131 says that Tool use passes when only assigned tools were called and no call failed. With A, the judge format gets one optional field and the editor one switch. Stored judges stay valid.

## Q4: Where results are seen

**Question:** Where should people see the stored results until #167 adds the page for a run? (FR-012)

Why it matters: The issue says that editors see the results and testers can read them, but it leaves the page to #167.

**Recommended:** Option A: it follows the issue's scope and avoids a list that #167 would replace.

| Option | Description |
| --- | --- |
| A | Nowhere yet: this issue stores them and checks who may read them, and #167 shows them |
| B | On the Judges page: a small list with the latest results of the selected judge, for editors and testers |
| C | In Try it: the stored result of the chosen conversation, for editors only |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-012](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md#functional-requirements).
Scope, premises and consequences: Scoring and Try it of issue 139: Where results are seen. No page shows runs or their conversations today. The page with the results of a run is out of scope and belongs to issue 167. With A, the only visible change after the merge is Try it, and testers see nothing new yet. B adds a list that the images don't show.

## Q5: When the endpoint is open

**Question:** When should the runtime's new endpoint accept requests? (FR-016, FR-017)

Why it matters: The runtime doesn't know the evaluation setting, which belongs to the management app. Merging must not change anything.

**Recommended:** Option A: without the evaluation setting nobody gets such a permit, and there is no second switch to forget. Runs from #126 are protected the same way.

| Option | Description |
| --- | --- |
| A | Always, but only with the app's sign-in and a permit signed for judging. The management app signs one only when the evaluation setting is present |
| B | Only when a new runtime setting is on, which is off everywhere. The issue wants no Terraform, so #273 would have to add the setting there before judges can be used |
| Short | Another short answer (up to 5 words) |

Depends on: none. Covers: [FR-016, FR-017](https://github.com/PerfectThymeTech/allegro/blob/29349e9f6400dcab039403d0109d7e92157f406c/specs/139-judge-scoring/spec.md#functional-requirements).
Scope, premises and consequences: Scoring and Try it of issue 139: When the endpoint is open. The evaluation setting exists only in the management app. The issue allows no new Terraform. A permit is signed for one request and lasts at most 30 seconds. With A, the endpoint exists in every environment after the merge but refuses everyone without the special permit. With B, it also stays closed if the management app is misconfigured.

## Blocked

None.

## Settled

None.
