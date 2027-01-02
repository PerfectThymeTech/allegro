---
feature: 721-move-version-stages
issue: 721
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 721-move-version-stages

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

- 2027-01-02 — spec created from the issue, with the enhanced evidence because a sign-in from outside can publish a version
- 2027-01-02 — agent decision (visual): the summary goes from the result to changes, missing parts and the next step, and Releases shows the run next to the origin — both use places that exist already
- 2027-01-02 — clarify round 1: 5 question(s) posted
- 2027-01-02 — resumed after the answers. Scope comparison: the issue is unchanged, main has newly the MCP servers of 725 in the version file and the attack set of 752, and was merged because the design builds on both; the answer adds five instructions and no new impact
- 2027-01-02 — clarify round 1: 5 answered, 0 deferred, all with the recommended option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561; also a review of the two accesses before the approval, nothing set up in int, a limit of 500 lines counted by file, and a link to the stages document
- 2027-01-02 — agent decision Q6 (scope of check only): it ends successfully and names what a publish still needs, otherwise the run fails before an approval is asked, because the issue ends check only after the summary
- 2027-01-02 — agent decision Q7 (release note): the published version gets the note of the moved version, because the import suggests the same
- 2027-01-02 — clarify scan 2: no open question; the whole spec was read again against the issue and the answers
- 2027-01-02 — plan: the sketch has 498 new lines with option B for the quality check. With option A it had 526, so the second part of the answer to Q2 applies, and FR-009 with its scenario, assumption and clarification says so. The maintainer decided this in advance in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8311412561, so no question is open again
- 2027-01-02 — design review of the two accesses by a separate agent: two HIGH, four MEDIUM and three LOW findings, none CRITICAL. Both HIGH ones and one MEDIUM one are corrected in the design, the others are steps in the runbook or named openly. The reviewer confirmed the corrections. All of it is in research.md
- 2027-01-02 — analyze pass 1 on 71650891, by me and a separate agent: two CRITICAL (an invalid setting has no stated outcome; the review that the owner owes under Principle X isn't named), nine HIGH and six MEDIUM findings. The separate agent also rated the workflow file in this pull request as CRITICAL under Principle XIII; I don't count it, because docs/process.md allows it for a feature about such a file and the issue asks for it. The CRITICAL and HIGH ones go to the maintainer
- 2027-01-02 — agent decision Q8 (M1, MEDIUM): a run without any change ends successfully without a publish, also if a publish would need something — there is nothing left to publish
- 2027-01-02 — agent decision Q9 (M2 to M4, MEDIUM): the contract names the shared request body, the answer for a too large file and the sentence for a newer file, and the tests cover the highest version number — the sketch grew by one line to 499
- 2027-01-02 — agent decision Q10 (M5 and M6, MEDIUM): T006 names its folders, and the plan says why the runbook comes last — the order of the tasks stays
- 2027-01-02 — analyze pass 2 on 329e145e, a full read of all documents: the two CRITICAL and nine HIGH findings of pass 1 are still there as expected, nothing new, and the corrections of the MEDIUM ones hold
- 2027-01-02 — analyze pass 2: 11 finding(s) posted as questions, grouped into Q11 to Q15
- 2027-01-02 — analyze round 2: Q11 to Q15 answered with the recommended option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312221750. The comment also raises the limit to 580 lines, defers the reviews of the owner for security and privacy to 297 and says that the workflow file belongs to this feature
- 2027-01-02 — scope comparison: the issue is unchanged, main has nothing new, and the answers add no new impact. The spec changed in FR-008, FR-013 and SC-007, so all design gates were opened again
- 2027-01-02 — clarify scan 3: the whole spec was read again with the answers Q11 to Q15, no open clarify question
- 2027-01-02 — agent decision Q19 (K5, MEDIUM): the quickstart also wants nothing missing in the check after a publish, as Q14 says — only one sentence was behind the contract
- 2027-01-02 — analyze pass 3 on d818c45c, by two separate agents and me: nothing CRITICAL, four HIGH findings. Spec and plan disagree about two runs for one target (K1), a stage without stored drafts has no stated outcome (K2), switching on misses the reviewed fingerprint (K3), and the contract wants a file also for the export (K4). One MEDIUM finding is fixed as Q19
- 2027-01-02 — approval not recorded: marvinbuss approved in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312221750 on the condition that the fresh check finds nothing above MEDIUM, and it found four HIGH ones
- 2027-01-02 — analyze pass 3: 4 finding(s) posted as questions, grouped into Q16 to Q18
- 2027-01-02 — analyze round 3: Q16 to Q18 answered with the recommended option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312513669. The comment also approves the spec, the plan and the tasks with these corrections, and decides in advance that HIGH points which only correct a gap or a contradiction between the documents take the recommended option. I ask again only if a point changes the scope, who may do what, which data is stored or shown, or the limit of lines
- 2027-01-02 — scope comparison: issue, main and rules are unchanged, and the answers add no new impact. Q17 restricts where the access can be switched on. The spec changed, so the design gates were opened again
- 2027-01-02 — clarify scan 4: the whole spec was read again with the answers Q16 to Q18, no open clarify question
- 2027-01-02 — analyze pass 4 on 7bf05f87, by a separate agent: nothing CRITICAL, two HIGH findings, both gaps between the documents. The spec promises an order for the publishes that no document says how to get, and GitHub keeps at most 100 waiting (I1). No task names the field DraftOrigin.run clearly (C1)
- 2027-01-02 — decided in advance by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312513669, Q20 (I1, HIGH): the publish job waits in the queue of GitHub with the setting queue max, as in azure.yml, and the spec names the limit of 100 and that the order is the one in which they begin to wait. I checked it in the documentation of GitHub. Access, data and lines stay the same
- 2027-01-02 — decided in advance by marvinbuss in the same comment, Q21 (C1, HIGH): T003 names both fields for the run with their files, and an import by an editor leaves them out. The design stays the same
- 2027-01-02 — analyze passed after 4 pass(es): the separate agent confirmed on b44a79bb that both corrections hold and that nothing above MEDIUM is left
- 2027-01-02 — approval by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/773#issuecomment-8312513669 for the spec, the plan and the tasks at b44a79bb, the commit with the corrections of Q16 to Q18 and the two gaps that the comment lets me close. It includes the two accesses as the independent review describes them with finding F5, option B for the quality check, at most 580 lines, and the reviews of the owner for security and privacy deferred to 297 with marvinbuss as owner of both. Agent decisions in it: Q6 to Q10 and Q19
- 2027-01-02 — T001 done: 41 tests of the access and the existing sign-in, settings and fingerprint tests pass. Two tests that need the built frontend could not run in the checkout and are left to CI
- 2027-01-02 — T006 done before T002, because it needs only T001: the Terraform tests of the app environment (145) and the Pester tests of the identity script (33) pass, the quick check passes. The Terraform tests were written with the code and not run before it. No test states that the two identities have no Azure role, the code assigns none. 73 new product lines, about 140 of 580 so far. The docs check is left to CI
- 2027-01-02 — T002 done: export and check through the routes. The 11 new integration tests and the existing export, import, draft and audit tests pass, and so does the quick check. The line in the list of changes that the task names isn't needed yet, because titles already come from names only; it comes with the run in T003. One privacy test that starts the whole console needs the built frontend. It fails in this checkout also without the change and is left to CI, as is the docs check. 308 of 580 product lines are used.
- 2027-01-02 — T003 done: the workflow's publish access publishes exactly the checked version, once, and the version keeps the address of its run. The 18 integration tests of the move, 339 affected management tests in total, 32 backend tests of the identity and the quick check pass. Releases gets the address in its row, the link comes with T004. The docs check is left to CI. 378 of 580 product lines so far
- 2027-01-02 — paused after T003: session time budget
- 2027-01-02 — resumed: T004. Scope compared on resume: issue 721, the approval and the approved spec, plan and tasks are unchanged since the approval apart from ticked boxes, and the diff so far stays within them. No new impact, high-risk evidence kept
- 2027-01-02 — T004 done: a moved version links to its run in Releases, in light and dark, by keyboard and for axe. The browser test failed first. Releases tests passed locally, and the quick check passed after a format and a type fix, whose hooks I ran again alone. 390 of 580 product lines. The docs check is left to CI.
- 2027-01-02 — T005 done: the workflow and its client. 46 tests of the client and the workflow file pass, and three tests that run the client between two local consoles passed ten times in a row. Eight deliberate mistakes in the client were each caught by a test. The quick check passes. A wrong sentence was found and fixed: if a publish worked but the last check could not be reached, the run now says that the publish can't be confirmed. The first version would have passed the limit, so I shortened the code without dropping behavior. 580 of 580 product lines, counted as the plan says, without the 13 generated lines of the schema. The earlier counts included those.
- 2027-01-02 — T007 done: the runbook with its flowchart, linked from the list of runbooks, the version file, the security page and the configuration guide. Each refusal in it is in the client or the contract. The docs check passes with 182 diagrams. I ran the job that shows the claims against a local stand-in, and it prints only the three claims. The values of int with the new setting pass the check of the environments, in a copy outside the repository. T006 had no test that the two identities get no Azure role. I added it, and it fails if another Terraform file uses one of them. Still 580 of 580 product lines.
- 2027-01-02 — merged main, because docs/security.md conflicted and the change of the version file with MCP servers touches a move. Scope, approved design and accesses are unchanged. A new test moves a version with such a server between two consoles: it goes live if its tools only read, and the workflow is on record as the one who allowed them. If a server does not say so, the run stops before the publish and an editor does it in the console. The runbook says both.
- 2027-01-02 — implementation complete
- 2027-01-02 — final-reassessment {"type":"full","changes":"Issue, approved design and the full diff to main agree, scope unchanged, no gaps. 580 new lines of product code, limit 580. With main merged: the quick check passed with 1760 tests of the tools, the docs check passed with 182 diagrams, 47 tests of the workflow and 178 tests of the move and the version file passed. Not run here: the complete management suite, the browser tests and the Terraform tests. Project checks is pending; the jobs of its last run, https://github.com/PerfectThymeTech/allegro/actions/runs/53338215201, were cancelled because the pull request was a draft with open tasks, so no run has tested this code yet","request":{"selection":{"snapshot":{"feature":"721-move-version-stages","approval":"commit:0accb1020d3833531318f289af654923dff55374","head":"commit:3a20eef2f33fa8bf8cee2348509cc3b454b5ab90","tree":"commit:a16f61b4b252e8e08eff814b1ae625c95f27d6e9","base":"commit:35607e4d95ccda8fcbc06d84c818ce7b723d8458","inputs":{"spec":"sha256:b6b783d2445e250762ae582c69824a0be09c6538200ee672a23288e7a39c6c0e","plan":"sha256:03a0e33dd3c654cce5bcbeeb492426b67dd992672c9acc1b8bccdeb2c6180b01","tasks":"sha256:a5dc381acd9b1edc8a200b6936c8e1ec9727a1f6d5fb80f869527ac81014e57a","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016","FR-017"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US2/AC6","US2/AC7","US3/AC1","US3/AC2","US4/AC1","US4/AC2","US4/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006","SC-007"],"plan":["plan:workflow","plan:server","plan:origin","plan:terraform","plan:identity-script","plan:runbook","plan:option-b","plan:size-limit","plan:recovery"],"tasks":["T001","T002","T003","T004","T005","T006","T007"],"constitution":["constitution:security","constitution:documentation","constitution:test-first","constitution:enhanced-track","constitution:humans-decide","constitution:scope","constitution:accessible-frontends"],"tests":["test:workflow","test:version-move","test:move-access","test:terraform","test:identity-script","test:releases-origin"]},"checks":["ci-check","docs-check","workflow-tests","version-move-tests","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"ci-check":{"outcome":"success"},"docs-check":{"outcome":"success"},"workflow-tests":{"outcome":"success"},"version-move-tests":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:0accb1020d3833531318f289af654923dff55374","snapshot":"snapshot:afe981b7199d5c3dc270eb277ed118139416a5b0558dc16b8a255b63cf7f92b9","pass":1}
- 2027-01-02 — converged after 1 pass(es); Project checks pending
- 2027-01-02 — merged main again after convergence, because the prepared stages conflicted in the Terraform tests. Both sides only added tests, and all of them stay. The merge changes nothing of this feature: still 580 product lines and no gap. The runbook and the page about the stages now link each other. The docs check did not finish again after this merge, and the Terraform tests did not run here, so Project checks has to show both.
- 2027-01-02 — independent security review of the built code: may be merged while it is off everywhere, nothing above MEDIUM. Fixed with tests: each route has its role and its action in one place; a run refuses to publish when another run has replaced its draft in the same moment; after a conflict, a run no longer says Published when another run made the same version live. Open points before a switch are in #297. The maintainer raised the limit to 620 new lines for this
