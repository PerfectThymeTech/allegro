---
feature: 160-session-to-caller
issue: 160
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 1
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 160-session-to-caller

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

- L1 (LOW) After a lost connection, Test Lab can drop a caller that is still being written and show the button as ready, with neither the form nor an error (data-model.md, *Request in Test Lab*) — accepted on 2026-12-28 under the instruction in https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8137754436 from @marvinbuss's account: it only concerns a lost connection, and a new click is enough. Copilot decided that instruction, the agent applied it to L1, and the approval question names it

## History

- 2026-12-28 — agent decision (visual): the button directly after Save to dataset, waiting and errors beside it, and the notice above the filled form — follows the image of the issue and reuses v2 components
- 2026-12-28 — clarify round 1: 2 question(s) posted
- 2026-12-28 — clarify round 1: 2 answered (Q1: A, Q2: A), 0 deferred, and one correction to the issue (judges as for every new caller) — https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8136920823 from @marvinbuss's account; decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 (Principle XI), not personal decisions of the maintainer
- 2026-12-28 — agent decision Q3 (clarify, LOW): Keep editing on the callers page drops the filled text — no hidden copy of a conversation waits there, and it hardly happens because leaving that page already asks about unsaved changes
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: a second runtime path beside caller-turn, OwnSessions of #372 for owner and channel, one 30-second limit, and a one-time hand-over to the callers form
- 2026-12-28 — tasks created: four, in order runtime path, form hand-over, service and state, button and journey
- 2026-12-28 — analyze pass 1, own full pass and an independent agent reviewer at 8869f28d: 10 findings, none about the agreed scope. The reviewer rated one CRITICAL and five HIGH; the agent rates all of them MEDIUM, because the wanted result is already in the design and only a mechanism, a check or a wording was missing. The approval question names the difference
- 2026-12-28 — agent decision Q4 (X1, reviewer CRITICAL, agent MEDIUM): T003 and T004 name the checks that prove that the merged feature is inactive, and the record of the deferral is in this ledger before the approval is asked — the constitution asks for the record with the approval, and the maintainer already asked for the deferral, so only the checks were missing
- 2026-12-28 — agent decision Q5 (D1, reviewer HIGH, agent MEDIUM): `saved` of the filled form is the empty new caller, as for a typed one, not an empty document — an empty document breaks choosing a judge and discarding; with this, the question, Save and the checks work unchanged, which is what the answer asks for
- 2026-12-28 — agent decision Q6 (D2, reviewer HIGH, agent MEDIUM): the waiting text itself triggers the question about unsaved changes — an unsaved new caller has the same address, so comparing addresses isn't enough
- 2026-12-28 — agent decision Q7 (D3, reviewer HIGH, agent MEDIUM): the check before the form opens tolerates only an empty list of judges, Save checks everything — the spec and the data model already said so, the plan didn't
- 2026-12-28 — agent decision Q8 (S1, reviewer HIGH, agent MEDIUM): within 30 seconds Test Lab shows an error or starts to open the form; loading the callers page keeps its present limit, and the question about unsaved changes doesn't count — nobody can promise how long a person takes, and the issue's limit is about waiting in Test Lab
- 2026-12-28 — agent decision Q9 (T1, reviewer HIGH, agent MEDIUM): T003 instead of T004 connects the page state in page_registry.py, with its test — an unconnected module would fail ci.py check after T003
- 2026-12-28 — agent decision Q10 (T2 and Q1, MEDIUM): T001 names the route list, the metrics path, the log codes and the existing tests of the old path; the quickstart says that the runtime path exists but is refused without a permit — both follow from the code
- 2026-12-28 — agent decision Q11 (D4, MEDIUM): a reload empties the filled form, a short connection loss doesn't — Reflex runs the same load event for both, so the form remembers which page load opened it
- 2026-12-28 — agent decision Q12 (S2, LOW): a dialog that is open in Test Lab closes when the form opens — it belongs to the test that ends, and Test Lab announces that
- 2026-12-28 — spec changed by agent decisions Q8, Q11 and Q12: clarify, plan, tasks and analyze reopened
- 2026-12-28 — clarify passed again: fresh scan of the whole spec after Q8, Q11 and Q12 found no remaining question
- 2026-12-28 — plan created or updated: plan, data model and quickstart follow Q4 to Q12
- 2026-12-28 — tasks created or updated: T001 to T004 have the missing companions and checks
- 2026-12-28 — correction: commit 747ecca was pushed while files were still being written, so it holds an empty tasks.md and the ledger from before the redone gates; the next commit has the complete files, and analyze pass 2 reads those
- 2026-12-28 — analyze pass 2, own full pass and an independent agent reviewer, on the files of ec22d5b: 2 findings, both rated MEDIUM by the reviewer and the agent; the own pass found nothing else
- 2026-12-28 — agent decision Q13 (U1, MEDIUM): the open page has its own 30-second clock, and a ready caller opens the form only when the page confirms that its click still waits — a lost connection can delay the server's answer, so the limit of the server alone doesn't keep FR-008
- 2026-12-28 — agent decision Q14 (C1, MEDIUM): the check with the real model comes after the independent reviews, in one test environment that #273 allows, and before other editors get the button — it needs the setting, so it can't come before the setting is first switched on; the reviews stay due before that
- 2026-12-28 — agent decision (plan, persona): the model may write its own short persona text when no suggestion fits — the form allows it too, for example for a French conversation
- 2026-12-28 — planned disabled increment (constitution X), not yet approved: the button needs the v2 shell (#297) and the evaluation setting (#273), both off everywhere, so merging activates nothing. Proof: no change under code/infra or in a setting; no button and no call to the runtime without the shell or the setting (T003, T004); the runtime path refuses every request without a permit (T001); an older runtime answers 404. Undo: revert the pull request; nothing is stored. Deferred: the independent security and privacy reviews of the written-caller path and of sending a test conversation to the model, due in #273 before the evaluation setting is first switched on. Owner: @marvinbuss
- 2026-12-28 — plan updated: plan, data model and quickstart follow Q13 and Q14; the spec is unchanged
- 2026-12-28 — tasks updated: T003 and T004 cover the page's clock and late answers
- 2026-12-28 — analyze pass 3, own full pass and an independent agent reviewer at 5cc7f946: 3 findings. U1 came back after its fix Q13 (reviewer HIGH, agent MEDIUM, because it needs a lost connection in the moment between the confirmation and the opening), so a person decides it; V1 and V2 are MEDIUM for both
- 2026-12-28 — agent decision Q15 (V1, MEDIUM): the browser journey of T004 makes the second caller from a test that has ended, with a dialog open when the form arrives — the spec names both cases and no check covered them; no extra test is needed
- 2026-12-28 — agent decision Q16 (V2, MEDIUM): the quickstart and the tasks run ci.py frontend before browser tests — only that command installs the browser
- 2026-12-28 — tasks updated: the journey of T004 and the preparation of browser tests follow Q15 and Q16
- 2026-12-28 — analyze pass 4, own full pass and an independent agent reviewer at 0aceed7f: Q15 and Q16 hold, nothing new; only U1 is open
- 2026-12-28 — analyze pass 4: 1 finding posted as question (Q17, presentation P160-2)
- 2026-12-28 — resumed: apply the answer to Q17; main with #471 (1a81fb8a) merged
- 2026-12-28 — analyze: Q17 answered (presentation P160-2, U1): only the server's clock, and the server opens the form. The page's own clock, the confirmation of a click and the remembered page load go away — https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8137754436 from @marvinbuss's account; decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 (Principle XI), not a personal decision of the maintainer
- 2026-12-28 — agent decisions Q11 and Q13 are superseded by the answer to Q17; Q8 stays, but its 30 seconds are measured on the server
- 2026-12-28 — spec changed by the answer to Q17: clarify, plan, tasks and analyze reopened
- 2026-12-28 — clarify passed again: fresh scan of the whole spec after the answer to Q17 found no remaining question
- 2026-12-28 — plan created or updated: one clock on the server and no remembered page load; plan, data model, research and quickstart follow Q17
- 2026-12-28 — tasks updated: T002, T003 and T004 are shorter per Q17, and T004 names who tells the server that Test Lab was left
- 2026-12-28 — analyze pass 5, own full pass at be0db3ae, without an independent reviewer as the answer to Q17 asks: every requirement and success criterion has a task, no due evidence is missing, the size is within the limits. One finding, L1 (LOW), only about a lost connection: accepted under Accepted risks as that answer says
- 2026-12-28 — analyze passed after 5 pass(es); waiting for approval
- 2026-12-28 — approval asked in Q18, with the deferral of the independent security and privacy reviews to #273, the accepted risk L1 and all current agent decisions
- 2026-12-28 — approved for implementation (Q18: A, design be0db3ae, with accepted risk L1 and the agent decisions of Q18): https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8138153511 from the account of marvinbuss; decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 (Principle XI since 8.1.0), not a personal decision of the maintainer
- 2026-12-28 — constitution X record approved with Q18: merged switched off; the independent security review of the runtime path and of the session check, and the independent privacy review of the conversation sent to the model, are listed in issue 273 and due before the evaluation setting is switched on. It covers neither merging nor switching on
- 2026-12-28 — scope compared before T001: issue 160, the comments on the pull request, the design at be0db3ae and the diff (feature artifacts only) agree; scope unchanged. main has 471 and is merged
- 2026-12-28 — T001 done: the five named test files pass (53), ci.py check passes (1959 passed, 9 skipped)
- 2026-12-28 — scope compared before T002: issue 160, the maintainer's three comments, the approved design and the diff after T001 agree; nothing added or dropped
- 2026-12-28 — T002: the 13 new cases failed before the change because take_written was missing. After it the 77 tests of the named files pass, and ci.py check passes. test_security needed the PostCSS skeleton that ci.py quick also creates
- 2026-12-28 — T002: the callers page adds the judges when the form opens, from its own list, instead of getting them from Test Lab. The result is the same and there is one place that chooses judges
- 2026-12-28 — scope comparison before T003: issue 160, the approved design at be0db3ae and the diff of T001 and T002 match; the task adds only the approved service, client method, page state and wiring; nothing new applies
- 2026-12-28 — T003: the tests failed first because the service module was missing. After the change the 269 tests of the named files pass, and ci.py check passes (1959 passed, 9 skipped)
- 2026-12-28 — scope compared before T004: issue 160, the approved design and the diff after T003 agree; the maintainer replaced ci.py test by the named browser tests and ci.py quick, CI runs the full suite
- 2026-12-28 — T004 red run: the browser journey failed because the button Make simulated caller was not on the page. Green run on the final code: the journey in both themes at 320 px, the role and setting test, and the existing browser tests for judging a turn, 7 passed. The made-up judges that count for the gate now fit callers too, so that the filled form can be saved.
- 2026-12-28 — T004 places code elsewhere than the task names: one line in lab_trace_js.py passes the conversation on, next to the line that does the same for judging a turn. Behavior and design are unchanged, so no gate reopens.
- 2026-12-28 — Scope comparison after T004: the issue, the approved design at be0db3ae and the full diff against main agree. The diff holds the runtime path, the management service, the state, the button, the callers form, tests and docs. No new role, setting, container, dependency or Terraform.
- 2026-12-28 — implementation complete
