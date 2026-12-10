---
feature: 101-fix-sqlite-image-cves
issue: 101
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 1
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 5
review_rounds: 3
updated: 2026-12-10
---

# Gate ledger: 101-fix-sqlite-image-cves

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

- A3 (LOW) Repository file paths in FR-002 and FR-006 of spec.md — accepted by @marvinbuss on 2026-12-09: the paths come from the issue's acceptance criteria

## History

- 2026-12-09 — spec created from issue #101; local Trivy 0.76.2 scan of the main backend image confirms only the three sqlite-libs 3.53.4-r0 HIGH CVEs
- 2026-12-09 — clarify passed after 0 round(s); fresh scan found no remaining questions (issue fixes scope, versions, test, comment and non-goals)
- 2026-12-09 — plan created or updated
- 2026-12-09 — tasks created or updated
- 2026-12-09 — analyze pass 1: 3 finding(s) posted as questions
- 2026-12-09 — spec.md added: the first write failed silently before the directory existed; the content is the same spec that the clarify scan and analyze pass 1 reviewed
- 2026-12-09 — analyze pass 1 answers from @marvinbuss applied: Q1 A (SC-002 reworded), Q2 A (T005 scans all three images locally), Q3 accepted as risk
- 2026-12-09 — analyze pass 2: 0 findings (A3 accepted risk ignored)
- 2026-12-09 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-09 — approved for implementation by @marvinbuss
- 2026-12-09 — T005: local Trivy 0.76.2 scans (HIGH,CRITICAL) of backend, management and management build images all exit 0 with sqlite-libs-3.54.1-r0; dependency-mirror-gaps.yaml unchanged
- 2026-12-09 — T004: ci.py check passed (554 passed, 4 skipped) and the 137 tool static tests pass; ci.py test locally blocked only by missing Playwright Chromium in the sandbox, CI runs it (T004, T008 open)
- 2026-12-09 — T004/T008: Foundation CI run 48383471906 (attempt 2, head a4642cf) passed, including Linux image health and browser smoke, both native jobs and Project checks; attempt 1 Windows Mermaid timeout (diagram_renderer_timeout) was unrelated
- 2026-12-09 — code/management/reflex.lock/bun.lock confirmed identical to origin/main (rewritten in 7be287e, restored in a4642cf)
- 2026-12-09 — initial SQLite upgrade implementation complete (T001–T009)
- 2026-12-09 — converged after 1 pass(es); tests green (137 tool static tests locally, full CI run 48383471906)
- 2026-12-09 — review round 1: 0 applied, 0 rejected, 1 escalated
- 2026-12-09 — review round 2: 1 applied, 0 rejected, 2 escalated
- 2026-12-09 — review follow-up: maintainer declined an exact APK pin and retained the SQLite floor (APK pinning policy tracked in #107); at that point, the removal-guidance finding still needed plan and task revision
- 2026-12-09 — analyze pass 3: revised removal guidance and tasks; 1 critical Constitution XV pinning conflict posted for human direction; prior approval no longer applies to the revised plan
- 2026-12-09 — review round 3: 2 applied, 0 rejected, 0 escalated; @marvinbuss confirmed the removal-guidance fix in 889c059. The separate Constitution XV pinning question (analyze Q1) remains open; renewed approval is pending.
- 2026-12-09 — analyze Q1 answered by @marvinbuss: Constitution 2.5.0 (#109) permits the SQLite minimum-version floor under Principle XV; retain the floor and re-run analyze
- 2026-12-09 — analyze pass 4: 1 CRITICAL finding posted; CI smoke images are built and removed separately from the audited images, so Constitution XV scanning of every built image is not demonstrated; renewed approval remains pending
- 2026-12-09 — analyze pass 4 Q1 answered by @marvinbuss: scan each actual smoke image with the shared audit policy; revised spec, plan, and tasks require renewed approval before implementation
- 2026-12-09 — analyze pass 5: 0 unresolved findings; accepted risk A3 excluded; planned smoke-image scans resolve pass 4 finding, implementation and fresh CI verification pending
- 2026-12-09 — analyze passed after 5 pass(es); waiting for renewed approval
- 2026-12-09 — renewed approval for revised plan (T010–T013) by @marvinbuss in PR comment 7568482707 (@copilot approve)
- 2026-12-09 — T010: added code/tools/tests/test_image_scans.py (stubbed Docker); 11 of 17 cases fail before T011 (smoke images not scanned; audit not fail-closed on invalid JSON or non-object reports)
- 2026-12-09 — T011: scan_arguments/scan_image and the pinned SCANNER now live in code/tools/scripts/test_images.py (already imported by audit_dependencies.py, so no cycle); audit_images and the smoke run both call scan_image; smoke scans both built images (runtime, management with PUBLIC_API_URL) before any container starts and always removes images and its scan cache; test_image_scans.py 17 passed
- 2026-12-09 — T012: docs/testing.md gains 'Actual-image smoke scans' (shared policy, fail-closed cases, cleanup, stubbed tests)
- 2026-12-09 — T013: test_image_scans.py 17 passed and Ruff passed on the touched Python files; Foundation CI run 48425663938 attempt 2 (head b4cdff1) passed Linux image health and browser smoke, both native jobs and Project checks; attempt 1 Windows failed unrelated test_owned_socket_rejects_expired_session_even_for_heartbeat (4403 instead of 4401), then passed on rerun
- 2026-12-09 — converge pass 2: build failure before smoke scan may be masked by removal of a nonexistent scan cache volume; append T014 for failure handling and regression coverage
- 2026-12-09 — T014: both build-failure regression cases reproduced the masked error before the fix; smoke scan cache is explicitly created after successful builds and removed only when created; 18 image scan tests and Ruff passed
- 2026-12-09 — converge pass 3: converged; T014 closes the build-failure cleanup gap; 18 focused image scan tests and Ruff passed; Foundation CI passed on b4cdff1, fresh CI for T014 is pending
- 2026-12-10 — converge pass 4: converged; T015 documentation checks and initial implementation history correction complete; 149 static tests and Ruff passed; fresh CI for the current head remains pending
- 2026-12-10 — T016: validated Trivy result entries and realistic clean-report shapes; focused image scan tests passed (24), and Ruff passed
- 2026-12-10 — T017: scan each smoke and audit image after its build; first-scan and later-build failure regressions passed; 28 focused tests and Ruff passed
- 2026-12-10 — T018: require a Trivy Alpine OS-package result; missing or different OS results fail both callers; 32 focused tests and Ruff passed
- 2026-12-10 — T019: attempt all smoke cleanup independently and attach cleanup failures to the original error; 35 focused tests and Ruff passed
- 2026-12-10 — T020: create both scan caches before building; cache-creation failure tests reproduced the unscanned build and cover cleanup.
- 2026-12-10 — T021: isolate the malformed entry, missing target, and wrong vulnerability type regression fixtures.
- 2026-12-10 — T022: update smoke-scan documentation to match ordering, report validation, and cleanup behavior.
- 2026-12-10 — converge pass 5: converged; T014–T022 verified by Foundation CI run 48460876708 on be63787 (Linux image health and browser smoke, Native checks on ubuntu-24.04 and windows-2022, Project checks all passed); earlier "fresh CI pending" notes are superseded
- 2026-12-10 — Constitution XVI landing message decided by @marvinbuss: the merge queue squash-merges with the PR title and body (squash_merge_commit_title=PR_TITLE, squash_merge_commit_message=PR_BODY), so only that message is kept on main. The PR title is the Conventional Commit "fix(images): upgrade sqlite-libs and scan every built image for HIGH/CRITICAL CVEs" and the body ends with "Refs #101"; branch commits such as 4a41f78 and a4642cf are not retained
