---
feature: 747-prepare-more-stages
issue: 747
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 3
converge_gap_passes: 2
updated: 2027-01-02
---

# Gate ledger: 747-prepare-more-stages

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

- 2027-01-02 — agent decision (visual): the document gets one picture that shows which resources the stages share, because the relations between stages are easier to see than to read. No page changes
- 2027-01-02 — clarify round 1: 2 question(s) posted
- 2027-01-02 — resumed: clarify round 1, answers from the pull request. Scope compared with the issue and the diff: unchanged. The maintainer added a firm limit of 200 new lines, one document, and a line count from a trial before the approval
- 2027-01-02 — clarify round 1: 2 answered, 0 deferred. Source https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8307830708 matched with the presented list M747A by decisions.py
- 2027-01-02 — agent decision Q3: one value names the place of all shared zones, because an incomplete set is then impossible
- 2027-01-02 — agent decision Q4: the owner of the state account creates the areas and rights for a stage that shares, because the stage then needs no right to manage that account and the plan of int moves nothing
- 2027-01-02 — agent decision Q5: the example names the real shared resources of int and nothing else that is real, because the checks can then prove them
- 2027-01-02 — checked for Q2: private connections for logs use the same names in every stage and would overwrite each other in shared zones. The code creates none today, so the answer holds. The document names this limit
- 2027-01-02 — clarify passed after 1 round: a fresh scan of the updated spec found no remaining question
- 2027-01-02 — plan done: two optional inputs for the shared state account and the shared zones of int, 80 new lines of Terraform in a full trial outside the repository, limit 200. The plans of int with its real file and mocked providers are identical before and after for all three roots
- 2027-01-02 — tasks done: 6 tasks in 4 user stories, tests first in each. The trial example still held three real IDs of int, so the example task now tests for that
- 2027-01-02 — analyze pass 1, with an independent review agent: 7 findings. F1 HIGH: one identity could be named for two stages and would reach the state of both. F2 MEDIUM: a broken state object crashed the validator. F3 MEDIUM: the bring-up runbook describes only a stage with its own account. F4 MEDIUM: the check after the merge left out the state root, and the comparison had no steps. F5 HIGH: a sharing stage may not read the account settings that the delivery script checks. F6 MEDIUM: the right for the zones was larger than needed. F7 CRITICAL: no activation issue for the deferred reviews of Principle X
- 2027-01-02 — F1 to F4 fixed in plan, contract, data model, tasks and quickstart. The requirements leave one answer for each, so nobody had to choose. Tried in the trial: 85 new lines of Terraform, limit 200, 636 Python tests with one expected change, all three plans of int still identical
- 2027-01-02 — agent decision Q8 (F6, MEDIUM): an own role that can use the zones and manage links, but not records — it protects the names of int better than the built-in role. Whether it is enough can be proven only when tst is created
- 2027-01-02 — analyze pass 2, same review agent: the four fixes hold, 2 new findings. F8 MEDIUM: a broken list of writers still crashed the validator. F9 LOW: the plan read as if all checks had passed already. Both had one possible fix and are closed
- 2027-01-02 — analyze pass 3: only F5 and F7 are left. Every requirement has a task. 2 finding(s) posted as questions Q6 and Q7 with the list M747B
- 2027-01-02 — resumed: answers to the list M747B. Scope compared with the issue, the new issue 769 and the diff: unchanged. Source https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8308415109, matched with the presented list by decisions.py, no open reply
- 2027-01-02 — Q6 (F5, HIGH) answered A by marvinbuss: only int checks the settings of the shared account, a sharing stage checks its two containers. In plan, research, contract and T003
- 2027-01-02 — Q7 (F7, CRITICAL) answered A by marvinbuss. Deferred under Principle X, disabled increment exception: the owner reviews of security, access and cost. Reason: no stage shares yet and nothing in Azure changes. Owner: marvinbuss. Activation issue: https://github.com/PerfectThymeTech/allegro/issues/769. Planned proof before the merge: identical plans of int, no real file that shares, and missing values keep the behavior of today, from T001 to T003. Undo: revert the merge
- 2027-01-02 — marvinbuss confirmed in the same answer: agent decision Q8, and that one identity can not be named for two stages
- 2027-01-02 — the plan changed for Q6 and Q7, so tasks were reopened: T003 tests the delivery script in a sharing stage, T006 starts with the reviews of issue 769
- 2027-01-02 — analyze pass 4, with an independent review agent: F5 and F7 are closed, 3 new findings. F10 MEDIUM: no task checked the limit of 200 lines. F11 HIGH by the rule of the harness: tasks did not name every field of the data model that has a rule, though the contract already covered each. F12 LOW: the proof for wrong values and for the way back was only implied. Each had one possible fix without a choice and is closed
- 2027-01-02 — analyze pass 5, with an independent review agent: clean. Its 2 remarks are no gaps: T003 already has the check of a sharing stage in check_environment.py, and a destroy is a plan with one more option that takes the same path as the plans that T003 tests
- 2027-01-02 — analyze passed after 5 passes, no accepted risk; waiting for approval with question Q9. The lists M747A and M747B are answered
- 2027-01-02 — Q9 answered A: approved for implementation by marvinbuss. Design commit 65bdabd6, unchanged since. Source https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8308603522. The picture, Q3, Q4, Q5 and Q8 are confirmed. Limit added in the answer: about 100 lines of Python for the checks; the plan has 88
- 2027-01-02 — scope compared before T001 with the issue, the answers, the approved design and the diff: unchanged
- 2027-01-02 — T001 done. The new runs failed before the change, in the module because the resources were missing and in the root because nothing was refused. Now all 258 native Terraform tests and the scan pass, and the plans of int for state, bootstrap and app_environment are identical to main with 7, 28 and 84 resources and a simulated Azure. The quick check passes. 51 new lines of Terraform without tests.
- 2027-01-02 — scope compared before T002 with the issue, the answers, the approved design and the diff: unchanged
- 2027-01-02 — correction: commit 16c459e5 has the title of a ledger update, but it holds all of T001 and the first tests of T002, which still fail there. A commit and a push ran at the same time. The pushed history stays as it is, and T002 makes the tests pass
- 2027-01-02 — T002 done. The new runs failed before the change. Now all 264 native Terraform tests and the scan pass, the plans of int are identical to main for all three roots with a simulated Azure, and the quick check passes. All tf files together have 88 new lines without tests, of 200 allowed
- 2027-01-02 — scope compared before T003 with the issue, the answers, the approved design and the diff: unchanged
- 2027-01-02 — T003 done: the new cases failed first, 28 for the validator, 8 for the delivery script and 1 for the environment check, and now pass. The three test files pass with 688 tests and the quick check with 1764. The scripts have 86 new lines of Python, of about 100 allowed, without the lines that only moved to the right
- 2027-01-02 — scope compared before T004 with the issue, the answers, the approved design and the diff: unchanged
- 2027-01-02 — T004 done: the new cases failed first because the example was missing and now pass. The validator and delivery tests pass with 475 cases, the full Terraform check with its scan passes, the quick check passes with 1770 tests, and the plans of int are identical to main. No tf file changed
- 2027-01-02 — scope compared before T005 with the issue, the answers, the approved design and the diff: unchanged
- 2027-01-02 — facts for the durations in T006, from real runs of int: app environment 7 and 8 minutes, and 25 minutes in a third run, https://github.com/PerfectThymeTech/allegro/actions/runs/53200646695, 53142845536 and 52962567239. Bootstrap 2 and 16 minutes, runs 43009557422 and 42632204371. Images 6 and 7 minutes, runs 53301087050 and 53309388636. The state workflow has no run, so its duration is an estimate. All times include waiting
- 2027-01-02 — found in T005: export and import of a version, merged on main with 720, are on the page Releases of Console v2, which Terraform refuses outside int. So no new stage can take a version yet. The document says so, and the checklist of T006 must too
- 2027-01-02 — T005 done: the docs check passed with 1789 documents and 179 diagrams. Afterwards a few sentences on moving a version changed, no picture. A second run found their links valid and was then stopped after 23 diagrams to save time. T006 runs the full check again. All 34 resource types in the plans of int belong to one of 14 rows, and the prices come from the price list of Azure. Three parts have no price for Sweden Central, which the document says
- 2027-01-02 — CodeQL ran on the code of T001 to T004 and skipped its analysis of Python because the database is too large. It found nothing, but that proves nothing
- 2027-01-02 — paused after T005: session time budget
- 2027-01-02 — resumed: T006, source https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8309632885
- 2027-01-02 — scope compared before T006: issue 747, issue 769, the approved design and the full diff are unchanged in scope, main has only 720 on top. T006 adds text only
- 2027-01-02 — T006 done: the checklist is in docs/stages.md. An agent without a part in the work went through it for tst and prd and had 13 findings, among them a third check that fails on the first run, a missing right for a stage with its own account and commands that did not fit the shell. All were fixed. Its second pass closed all 13 and had two small questions, which are fixed too. The fixes of those two were not read by it again
- 2027-01-02 — T006 tried on a computer: copies of the example as tst with the entry of int, and as prd with its own account, pass the checks together. The settings file for the fingerprint works exactly as printed. The search for leftovers finds the 11 made-up values. Not tried in Azure: the role for the zones, the right for the state account and taking a stage down. The document says that only the steps of int are proven
- 2027-01-02 — checks for T006: the full docs check passed on the final text with 1789 documents and 179 diagrams, and the quick check with 1770 tests. The picture in the stages document now says tag instead of digest, as in the files. The bring-up runbook named only one of the checks that fail on the first run and is corrected
- 2027-01-02 — scope compared after T006 with issue 747, the answers, the approved design and the full diff: unchanged
- 2027-01-02 — implementation complete
- 2027-01-02 — converge pass 1 compared code commit dae6513e with the issue, the approved design and the full diff with main: one gap of severity LOW in US3/AC1, in scope and matched to T006. Steps 3 and 11 of the checklist and the own-account half of step 6 do not say what they need from earlier steps. No gap in the Terraform code, the checks or the example. All local checks passed on that commit: repository check with 1770 tests, documentation check, Terraform check with 266 native tests, 923 targeted tests, the environment files, and the plan of int, which is the same before and after in all three roots with a simulated Azure. Next: repair, T006 reopened
- 2027-01-02 — T006 repaired: every step of the checklist now says what it needs from earlier steps. Implementation complete again
- 2027-01-02 — converge pass 2 compared code commit 0e91bd97 with the issue, the approved design and the full diff with main: the gap of pass 1 is closed, and two gaps that pass 1 missed are open, both in scope and matched to T006. MEDIUM, US3/AC3: the checklist itself does not say which features stay off outside int and what has to happen first; only the section on moving a version does. LOW, FR-010: the teardown does not say clearly that sharing stages must go before int. Passed on this commit: Terraform check with 266 native tests, the environment files and the same plan of int in all three roots with a simulated Azure. The other local checks were stopped because the text changes again. Next: repair, T006 reopened
- 2027-01-02 — T006 repaired: step 5 lists the settings that stay off outside int and what has to happen before one is opened, and the teardown says that sharing stages go before int. An independent reader went through the document again: both gaps are closed. Of its three points one was right and is fixed, the name of the stage in the command of step 6. Two did not hold: the reviewed plan shows the two rights and step 7 uses them, and the teardown destroys the resources before it deletes the state. Implementation complete again
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 3 compared every FR, AC and SC key, every plan decision, T001 to T006 and the applicable principles with the complete diff to the base. Scope, issue and approval are unchanged, and the design has no drift. The gaps of passes 1 and 2 are closed: every step of the checklist says what it needs, step 5 lists what stays off outside int, and the teardown puts sharing stages before int. Fresh checks on this commit: documentation 1789 documents and 179 diagrams, repository check 1770 passed and 12 skipped, Terraform 266 native tests with 3 roots and 14 modules, 923 targeted tests, environment files valid. The plan of int before and after is identical with a simulated Azure: state 7, bootstrap 28 and app environment 84 resources. Project checks is pending and runs after the push. Not proven here: the real plan of int in Azure after the merge, and the role for the zones, which issue 769 covers","request":{"selection":{"snapshot":{"feature":"747-prepare-more-stages","approval":"commit:62bed41dc2a8104176b6c8424ae0dff6b6686ab9","head":"commit:b1aea1af4be3e91503a4348bce65fbca6d55b543","tree":"commit:806f6e82bb5c8dbaa0a7d10138c5ae330c2d5efa","base":"commit:b85d670625c2b4af1864839971464e55b932aa5b","inputs":{"spec":"sha256:d73cc12074cb514a9b2600e249921bfcedd2fc315248ed02802d815658f3c0dc","plan":"sha256:1353213b2ed4d7252bfc2384b4e9a8ecda3d52b2446e34cc9eea93a13fd8e138","tasks":"sha256:3a6b3a1c7ecdac147c65e4d4424cac8afca94be3e2268ff69c42e9f953247a6e","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US2/AC6","US3/AC1","US3/AC2","US3/AC3","US4/AC1","US4/AC2","US4/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:lines-for-each-file","plan:state-account","plan:dns-zones","plan:roles","plan:checks","plan:example","plan:document","plan:what-sharing-opens-up","plan:risks-and-rollout","plan:no-change-for-int"],"tasks":["T001","T002","T003","T004","T005","T006"],"constitution":["constitution:I","constitution:II","constitution:III","constitution:VIII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XV","constitution:XVI"],"tests":["test:state-root","test:bootstrap-root","test:app-environment-root","test:validator","test:delivery-script","test:environment-check","test:static-checks"]},"checks":["Project checks","ci.py check","documentation check","Terraform check","targeted Python tests","environment files check","plan comparison of int"]},"ordinal":3,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ci.py check":{"outcome":"success"},"documentation check":{"outcome":"success"},"Terraform check":{"outcome":"success"},"targeted Python tests":{"outcome":"success"},"environment files check":{"outcome":"success"},"plan comparison of int":{"outcome":"success"}}},"approval":"commit:62bed41dc2a8104176b6c8424ae0dff6b6686ab9","snapshot":"snapshot:8bfc9c51392548fbd7392412721cc59f84ca313aff435019d769691575b9cd99","pass":3}
- 2027-01-02 — converged after 3 pass(es); Project checks pending
- 2027-01-02 — main is merged; one conflict in the tests of the bootstrap module, both sides only added cases. Review of def90b8e: the delivery refuses every plan container of a sharing stage but its own (test first); the checklist asks every stage for the decision on access and says which two observations replace the check that can't pass with restricted access; taking a stage down no longer removes the lock of the state account by hand, its two containers stay, and a reviewed way to delete them is a point of #769 before the first stage shares
- 2027-01-02 — review of 8b5e3a3c: with public access off, the checklist now ends after step 9 and says what to change before step 10; issue 769 separates what comes before the first step from the two proofs that can only be made while the stage is created, and the checklist follows it. Only the guide changed
