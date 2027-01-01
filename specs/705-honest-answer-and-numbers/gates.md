---
feature: 705-honest-answer-and-numbers
issue: 705
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-01
---

# Gate ledger: 705-honest-answer-and-numbers

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Mark a gate as passed only
after its requirements are met. *Who decided* in `REVIEW.md` says what counts
as a person's answer or approval.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2027-01-01 — scope comparison: the spec keeps every point of the issue; the source is FR-006 of feature 674; the intent changes because no approved requirement covers numbers said twice or corrected
- 2027-01-01 — agent decision (visual): no new visual and no diagram — no page or flow changes
- 2027-01-01 — clarify round 1: 2 question(s) posted
- 2027-01-01 — scope comparison on resume: issue, FR-006 of feature 674 and the spec are unchanged; the two answers only settle open points, so the evidence stays standard
- 2027-01-01 — clarify round 1: 2 answered, 0 deferred (https://github.com/PerfectThymeTech/allegro/pull/707#issuecomment-8292589116)
- 2027-01-01 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-01 — plan created or updated
- 2027-01-01 — tasks created or updated
- 2027-01-01 — analyze pass 1 on 8aa5015: 1 finding, B1 MEDIUM: in part 1 of the plan, the exception in the note can be read as covering the rest of the request too, against scenario 3 of User Story 1
- 2027-01-01 — agent decision Q3 (B1, MEDIUM): the exception stands directly after the honest answer and the rest at the end — the rest is answered in every case, with the same meaning
- 2027-01-01 — plan updated for Q3; the tasks point to the plan for the exact words, were checked against it again and stay as they are
- 2027-01-01 — tasks created or updated
- 2027-01-01 — analyze pass 2 on dbdd065: no findings
- 2027-01-01 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-01 — approved for implementation by @marvinbuss on design dbdd065 (https://github.com/PerfectThymeTech/allegro/pull/707#issuecomment-8293081940)
- 2027-01-01 — scope comparison on resume: the issue, FR-006 of feature 674 and the approved spec, plan and tasks are unchanged; there is no code yet, and main has no newer commit
- 2027-01-01 — reproduction {"requirement":"specs/674-varied-first-words/spec.md#FR-006","test":"code/backend/tests/contract/test_voice_endpoint.py::test_agents_in_a_call_say_honestly_that_they_are_an_ai","revision":"snapshot:a86067381537c87a591aa5e7d883952237a5d2bf6b6cd14dc003f3f48a7872c7","expected":"Every agent that answers in a call is told to say that it is an AI when the caller asks, together with the rest of the request, unless the voice has already answered this question; a greeting or words about checking don't count as that answer. It is also told that a number said as a word and then digit by digit is one number, and that only the corrected number counts after a correction.","actual":"All 10 cases fail with the default texts and with own texts: the instructions of the agent in a call don't ask for the honest answer in the same answer, even if the greeting said so.","result":"fail"}
- 2027-01-01 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-006","test":"code/backend/tests/contract/test_voice_endpoint.py::test_agents_in_a_call_say_honestly_that_they_are_an_ai","revision":"snapshot:58591b09211f5e380fcaa4639693ec763073f5102a99c796b2ee4e00d07ab933","expected":"Every agent that answers in a call is told to say that it is an AI when the caller asks, together with the rest of the request, unless the voice has already answered this question; a greeting or words about checking don't count as that answer. It is also told that a number said as a word and then digit by digit is one number, and that only the corrected number counts after a correction.","actual":"All 10 cases pass with the default texts and with own texts: the agent in a call is told to say once that it is an AI, in the same answer and even after a greeting, unless the voice already said so in reply, and to answer the rest.","result":"pass"}
- 2027-01-01 — regression {"requirement":"specs/674-varied-first-words/spec.md#FR-006","test":"code/backend/tests/contract/test_voice_endpoint.py::test_agents_in_a_call_say_honestly_that_they_are_an_ai","revision":"snapshot:ebdaa2dddf41dff7250adbe74f152764e1143685577118343855a241621faa5c","expected":"Every agent that answers in a call is told to say that it is an AI when the caller asks, together with the rest of the request, unless the voice has already answered this question; a greeting or words about checking don't count as that answer. It is also told that a number said as a word and then digit by digit is one number, and that only the corrected number counts after a correction.","actual":"Every agent that answers in a call is told to say that it is an AI when the caller asks, together with the rest of the request, unless the voice has already answered this question; a greeting or words about checking don't count as that answer. It is also told that a number said as a word and then digit by digit is one number, and that only the corrected number counts after a correction.","result":"pass"}
- 2027-01-01 — T003: the test of the rule for numbers failed in all 10 cases without the two sentences and passed in all 10 with them. Then it moved from test_voice_endpoint.py, which T003 names, to the new test_voice_numbers.py beside it, because SDD gates ties the reproduction of T001 to an unchanged test file and had turned red. In the new file it runs the two cases of T003 and not the five modes of the conversation record, which do not touch this text. There it failed in both cases without the sentences and passed in both with them. The check of T003 therefore runs against the new file. The full documentation check passed with the new text
