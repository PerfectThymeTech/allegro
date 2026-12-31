---
feature: 642-missing-general-voice
issue: 642
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 3
converge_gap_passes: 2
updated: 2026-12-31
---

# Gate ledger: 642-missing-general-voice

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

- 2026-12-30 — agent decision (visual): a notice above the voice cards names the missing voice, the voice used instead and what to do — it matches the notice for the voice of a language
- 2026-12-30 — reproduced before the spec: the console refuses the published version with a missing general voice, the runtime refuses the whole version too, and a new voice of a language is refused until the status is known
- 2026-12-30 — clarify round 1: 2 question(s) posted
- 2026-12-30 — scope compared on resume: the issue, the cited requirement, the design in the pull request and the diff are unchanged, and no code has changed. The answers stay within the recorded impacts
- 2026-12-30 — clarify round 1: 2 answered, 0 deferred
- 2026-12-30 — agent decision Q3: a draft with a missing voice can be saved with other changes and tested with the default voice — only publishing is refused, as answered in Q2
- 2026-12-30 — agent decision Q4: the answer to Q2 also covers an expected language that has left the list — such a draft would otherwise stay impossible to open
- 2026-12-30 — clarify passed after 1 round; fresh scan found no remaining questions
- 2026-12-31 — scope source corrected before planning: it now cites FR-007 of feature 606, which the missing general voice breaks for calls with a voice of their language. FR-004 stays named for the saved draft. Intent and impacts are unchanged, and a fresh scan found no question
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 1 started; no earlier approval exists
- 2026-12-31 — analyze pass 1 at 6d5b60ff: 5 finding(s), 4 MEDIUM and 1 LOW, no size limit exceeded; all settled as agent decisions
- 2026-12-31 — agent decision Q5 (C1, MEDIUM): T002, T003 and T005 also correct the sentences of the configuration guide that become wrong — the constitution asks for documents in the same change
- 2026-12-31 — agent decision Q6 (C2, I1, C3; MEDIUM): one more test through both applications and one of a draft on Channels, and T007 names the test application — the spec promises these cases, and each test runs where it can pass
- 2026-12-31 — agent decision Q7 (I2, LOW): the tasks name the fields as the data model does — one name for each field
- 2026-12-31 — analyze pass 2 at 4bca8d25: 1 finding, LOW, no size limit exceeded; settled as an agent decision
- 2026-12-31 — agent decision Q8 (O1, LOW): the dependencies also say that T002 comes before T005 — its test through both applications needs the fixed runtime
- 2026-12-31 — analyze pass 3 at 51ef12ac: no findings, no size limit exceeded
- 2026-12-31 — clarify answers Q1 and Q2 came from https://github.com/PerfectThymeTech/allegro/pull/657#issuecomment-8238477970
- 2026-12-31 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-31 — approved for implementation by @marvinbuss at 51ef12ac with the agent decisions of Q9: https://github.com/PerfectThymeTech/allegro/pull/657#issuecomment-8238841785
- 2026-12-31 — approval direction: Project checks is recorded as pending with the number of its run, without waiting. The pull request stays a draft until converge is done
- 2026-12-31 — scope compared on resume: the issue, the cited requirements, the approved design and the diff are unchanged, and no code has changed
- 2026-12-31 — reproduction {"requirement":"specs/606-voice-per-language/spec.md#FR-007","test":"code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation","revision":"snapshot:a9b9a96bdd077a18312bd55bb715e8ad609e498420486fcf9a069411e7f7f71b","expected":"With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice","actual":"The runtime refuses the published version, so a text conversation, a call with a voice for its language and a call without one do not start","result":"fail"}
- 2026-12-31 — T002: the case for the voice in the record is a row of the existing table in test_voice_records, next to the same case for the voices of languages, instead of a second test in test_live_composition
- 2026-12-31 — regression {"requirement":"specs/606-voice-per-language/spec.md#FR-007","test":"code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation","revision":"snapshot:ad165120c51520e453fc164e30aaa06d43240c24e5aaaf0a7f48ee94bc88be8e","expected":"With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice","actual":"The runtime loads the published version, so the text conversation starts and the calls start with the voice of the language or the default voice","result":"pass"}
- 2026-12-31 — T003: its first commit left out the change of the check by mistake, because a stash ran during the push; the next commit adds it unchanged, and the named tests pass with it
- 2026-12-31 — T005 and T006 done: the named test files pass, the new browser test passed 10 of 10 runs, two at a time. Scope compared with the issue and the approved design: unchanged
- 2026-12-31 — paused after T006: session time budget
- 2026-12-31 — resumed: T007; issue and approved design unchanged, the branch merges without conflicts
- 2026-12-31 — T007 done: the new test failed first because the check did not know the voice list after Test Lab had read it, and passes now. The check for a speech model in evaluation runs reads the status too, so it goes through the same wrapper and its method in the status client went away. Scope is unchanged.
- 2026-12-31 — regression {"requirement": "specs/606-voice-per-language/spec.md#FR-007", "test": "code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation", "revision": "commit:d5623fe0eddf8711d51a9f5c9d24fc3aa241edb8", "expected": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "actual": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "result": "pass"}
- 2026-12-31 — implementation complete: all 7 tasks done
- 2026-12-31 — converge pass 1 at d5623fe0: 1 gap, HIGH, next repair. US3/AC4, no test proves that the server refuses to publish a draft whose voice, own voice or expected language is not offered. A change that let publishing accept the choices of the draft passed 523 tests. The code itself refuses it. All other keys match; the backend tests, the management tests of the tasks and the journey through both applications pass. T006 is reopened. Scope compared with the issue and the approved design: unchanged
- 2026-12-31 — T006 repaired after converge pass 1: a new table sends the publish command for a missing voice, own voice and expected language, each with an unknown list and with a list that lost it. It passes on the unchanged code and fails in all rows when publishing accepts the choices of the draft. One line of the guide was wrapped
- 2026-12-31 — regression {"requirement": "specs/606-voice-per-language/spec.md#FR-007", "test": "code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation", "revision": "commit:0dc7f9b294e9a0f426275d278f336c7cc9dac83f", "expected": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "actual": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "result": "pass"}
- 2026-12-31 — converge pass 2 at 0dc7f9b2: 1 gap, HIGH, next repair. T005, the job Native checks of run 52878412291 fails: an older contract test of Test Lab still expects that a missing general voice of an earlier version is refused, while the approved design allows this test. The code follows the design, the test is outdated. No earlier run of this feature covered that file. T005 is reopened. All other keys match and 13 further changes that each remove one new behavior are caught by a test. Scope compared with the issue and the approved design: unchanged
- 2026-12-31 — T005 repaired after converge pass 2: the contract test now expects that an earlier version with a missing general voice can be tested, as the approved design says. The whole management suite without the browser tests passes, and so does the quick check
- 2026-12-31 — regression {"requirement": "specs/606-voice-per-language/spec.md#FR-007", "test": "code/backend/tests/integration/test_named_revision.py::test_a_missing_general_voice_stops_no_conversation", "revision": "commit:da1ed935bdefc3435235404d5b878c11f8b2e98c", "expected": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "actual": "With a published voice that is no longer offered, the settings open, Channels names the voice and lets the editor choose another one, and calls start with the default voice", "result": "pass"}
- 2026-12-31 — paused in converge after pass 2: session time budget
- 2026-12-31 — resumed: converge pass 3; scope compared with the issue, the approved design and the full diff: unchanged, only task ticks differ from the approved design
- 2026-12-31 — outside this design, for the maintainer: the older Settings page, which every environment except int still shows, opens now and can replace the missing voice, but it has no notice and its list shows Marin as chosen while another voice is published. Observed in a browser on a temporary copy. The approved design names Channels only, so nothing was changed
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the issue, the approved design and the full diff to the base: only task ticks differ from the approved design. Backend tests 278 passed, journey 31 passed, quick check 1672 passed, management tests without the browser tests exit 0, Channels browser tests 26 passed, all fresh on 44e696f4. Native checks passed in run 52880786600; no job of that run has failed and Project checks is pending.","request":{"selection":{"snapshot":{"feature":"642-missing-general-voice","approval":"commit:ce92a51b9642aaff45f2d96edf541da5c1f93658","head":"commit:44e696f45e3197a71c36e77dfc4a588acd999c3b","tree":"commit:f097a861a9d53f753c5d0bffb771a194d232b143","base":"commit:d9687990f3b1a0e641c03fb837661c08a6f18bf1","inputs":{"spec":"sha256:f8ebd8f3a27305de4fcecda4937f0313789364f5105ab78664655adea5e88435","plan":"sha256:68133e8a251f299e2d2b32b2a04d3be847d8b935eaebbccd5e288e2fda6e3f02","tasks":"sha256:71abb21c311894ece81fd78b84866a5559779e37afe29805114c05b9482a87ee","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US3/AC1","US3/AC2","US3/AC3","US3/AC4"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:runtime","plan:console-check","plan:named-voice","plan:status-wrapper","plan:page","plan:release-rollback"],"tasks":["T001","T002","T003","T004","T005","T006","T007"],"constitution":["constitution:security","constitution:documentation","constitution:test-first","constitution:one-issue","constitution:simplicity","constitution:accessible-frontends"],"tests":["test:backend-named-revision","test:backend-voices","test:management-validation","test:management-drafts","test:management-composition","test:management-channels-browser","test:journey-both-apps"]},"checks":["quick check","backend tests","management tests","journey","Project checks"]},"ordinal":3,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"quick check":{"outcome":"success"},"backend tests":{"outcome":"success"},"management tests":{"outcome":"success"},"journey":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:ce92a51b9642aaff45f2d96edf541da5c1f93658","snapshot":"snapshot:1df8f2261bbb4a2217a088340c916cd2859f3153efe96278211058996195432a","pass":3}
- 2026-12-31 — converged after 3 pass(es); Project checks pending in run 52880786600
