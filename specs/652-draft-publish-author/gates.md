---
feature: 652-draft-publish-author
issue: 652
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
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2026-12-31
---

# Gate ledger: 652-draft-publish-author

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

- 2026-12-30 — scope: the issue asks to keep the name of the publisher, which reverses Q20 of feature 481; data, privacy and irreversible effects apply, so the evidence is high-risk
- 2026-12-30 — clarify round 1: 1 question posted, with the revision of the spec in questions.md
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred: marvinbuss chose option A, the name is kept for good, which replaces Q20 of feature 481, in https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238151269
- 2026-12-30 — scope compared on resume: the issue is unchanged, the answer confirms the recorded change of intent, and only the feature directory differs from the base; no impact is added
- 2026-12-30 — clarify passed after 1 round; fresh scan found no remaining questions
- 2026-12-30 — plan and tasks written: two arguments pass the publisher name to the existing publish function; 2 tasks, reproducer first; size check found nothing over the limit
- 2026-12-30 — independent privacy review by a separate review agent with no part in the design, of commit 0c30b53a: safe to implement, nothing above LOW, 3 LOW findings; not checked were the real role assignments and backup settings in int
- 2026-12-30 — analyze pass 1 on commit 0c30b53a: 3 LOW findings, all from the privacy review; plan and tasks reopened to apply them
- 2026-12-30 — agent decision Q2 (F1, LOW): the security document also names operators with a database grant, the repeated name in later revisions and the notification — without them, only editors can read it is not exact
- 2026-12-30 — agent decision Q3 (F2, LOW): the test for places without the name also covers a changed agent, debug logs and a lost answer of the store — the planned test could miss a leak
- 2026-12-30 — agent decision Q4 (F3, LOW): two code comments name the published revision, and two places in the security document say account ID instead of author — they would be ambiguous now
- 2026-12-30 — privacy review repeated on the corrected design, now commit 74bac21e: all 3 findings resolved, no new finding, safe to implement
- 2026-12-30 — analyze passed after 2 passes, no finding left at commit 74bac21e; waiting for approval, asked as Q5
- 2026-12-30 — approved for implementation by marvinbuss, who also confirmed Q2 to Q4, at commit 74bac21e, in https://github.com/PerfectThymeTech/allegro/pull/653#issuecomment-8238477506; the check Project checks is to be recorded as pending with its run number
- 2026-12-30 — scope compared before T001: issue, linked specs and approved design are unchanged, and only the feature directory differs from the base; no impact is added
- 2026-12-30 — reproduction {"requirement":"specs/138-releases-history/spec.md#FR-002","test":"code/management/tests/integration/test_draft_review.py::test_a_published_draft_names_its_publisher","revision":"snapshot:8be549895650b1e7d96787a7ecaf3bcfbebdc719565e832827ec9099bea85d86","expected":"A revision published from a draft shows the name of the person who published it on Releases, in the history of each changed agent and in Last published.","actual":"After publishing a draft, the revision and the changed agent have an empty name, so the pages show that the author is not recorded.","result":"fail"}
- 2026-12-30 — scope compared before T002: the issue, the answers and the approved design are unchanged, and the diff has only the failing test and the feature files; nothing to reopen
- 2026-12-31 — reproduction {"requirement":"specs/138-releases-history/spec.md#FR-002","test":"code/management/tests/integration/test_draft_review.py::test_a_published_draft_names_its_publisher","revision":"snapshot:2bec6692eda8150411087d8f2146b04f0af8d3dae10db0e89c0cf378b66d87f1","expected":"A revision published from a draft shows the name of the person who published it on Releases, in the history of each changed agent and in Last published.","actual":"With the complete tests and without the fix, the revision and the changed agent still have an empty name after a draft is published, so the pages show that the author is not recorded.","result":"fail"}
- 2026-12-31 — a new test failed once in many runs with a conflict: the shared test helper hides an error of the list of drafts, which gives up after 100 ms of real time; an existing test fails the same way without the fix; the new tests now take the ID of the draft from the store
- 2026-12-31 — regression {"requirement":"specs/138-releases-history/spec.md#FR-002","test":"code/management/tests/integration/test_draft_review.py::test_a_published_draft_names_its_publisher","revision":"snapshot:65bededd8b7b2299df05b0416f30dcf5fae37f99b2f190b4434910cf9651f49d","expected":"A revision published from a draft shows the name of the person who published it on Releases, in the history of each changed agent and in Last published.","actual":"A revision published from a draft shows the name of the person who published it on Releases, in the history of each changed agent and in Last published.","result":"pass"}
- 2026-12-31 — T002: the four test files of the quickstart pass with 291 tests, the new tests passed 10 more runs, and the quick check passes with 1672 tests and 12 skipped; the tests are unchanged since the reproduction
- 2026-12-31 — scope comparison after T002: the diff has two arguments, two comments, the tests and the three documents of the plan; issue 652 and the approved spec, plan and tasks are unchanged, and no field, permission, setting or cost is new
- 2026-12-31 — implementation complete
- 2026-12-31 — scope comparison in converge pass 1: issue 652, the approved design and the full diff match, no obligation is new and no approval drift exists
- 2026-12-31 — final-reassessment {"type":"full","changes":"All obligations of the spec, plan, tasks, constitution and tests were compared with the full diff at 3f28fc05: no gap, and nothing outside the approved scope. 447 management tests and the quick check with 1672 tests and 12 skipped passed on this commit. A temporary look at the read side after a publish from a draft showed the name in the revision list and in the history of the changed agent. Testers get the configuration without the publication record. CodeQL skipped its analysis because the database is too large. Project checks is pending in run 52868406603 for 3f28fc05, and no job had failed.","request":{"operation":"assess","selection":{"snapshot":{"feature":"652-draft-publish-author","approval":"commit:6011d7ba3282738e36dc7016c50f306eba9362fa","head":"commit:3f28fc058d908a0bb2b1edb60dfeea75da21ee49","tree":"commit:b901ee71ff6ab62c6f518a7afcf75b6456732ee1","base":"commit:8ae2032a67010135f9b99db6e7fbd8a942edf879","inputs":{"spec":"sha256:b2729ab99a131e726e30f63c973295f6ced94608a65dc5aba367b50a615093d5","plan":"sha256:11cd50989fd27b450a604df82ac8b94224a7d7939e401daea982e657503bc8f8","tasks":"sha256:cd50994f9c93a434ac5bb5eb6869ab356732b75a74633f68fc3e62fcccdccf5b","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2"],"success":["SC-001","SC-002","SC-003"],"plan":["plan:name-from-session","plan:security-document","plan:other-documents","plan:comments","plan:rollout"],"tasks":["T001","T002"],"constitution":["constitution:II","constitution:III","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XVI"],"tests":["test:publisher-name","test:name-nowhere-else","test:later-publishes","test:no-name","test:lost-answer","test:approver"]},"checks":["management draft, release and history tests","ci.py check","SDD gates (draft)","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"management draft, release and history tests":{"outcome":"success"},"ci.py check":{"outcome":"success"},"SDD gates (draft)":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:6011d7ba3282738e36dc7016c50f306eba9362fa","snapshot":"snapshot:65bededd8b7b2299df05b0416f30dcf5fae37f99b2f190b4434910cf9651f49d","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending in https://github.com/PerfectThymeTech/allegro/actions/runs/52868406603 for commit 3f28fc05, not waited for as the maintainer asked; the push of this ledger starts a new run for the same code
