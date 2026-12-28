---
feature: 497-image-pages-match
issue: 497
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 497-image-pages-match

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

- 2026-12-28 — agent decision (visual): no visual change and no diagram — the issue excludes any change of pages, and the documentation change is a few sentences
- 2026-12-28 — clarify passed after 0 round(s); fresh scan found no remaining questions. Issue 497 settles the approach, the third selection, the tests and the limits. Checked on the image of 1c8f62e6: the notice also comes in the legacy look, and for v2 the versions in page and app are equal but the connection is compared with another one, so FR-005 also asks for a real connection
- 2026-12-28 — the first clarify check failed because spec.md had no requirement link; it now cites FR-001 of spec 295, the rescan found no question, and the gate was set to passed only after this check succeeded
- 2026-12-28 — plan created: both causes confirmed on the real image, and both corrections and the pages with drafts tried outside the repository, the drafts on the queued commit of #483
- 2026-12-28 — tasks created: 2 tasks, the failing test first
- 2026-12-28 — analyze started
- 2026-12-28 — analyze pass 1 on 93d1b6f: 4 findings, F1 and C1 MEDIUM, I1 and I2 LOW, none higher
- 2026-12-28 — agent decision Q1 (F1, MEDIUM): the drafts cases get their own commit and a new failing run before their fix — the evidence gate compares the whole test file of the failing and the passing run
- 2026-12-28 — agent decision Q2 (C1, MEDIUM; I2, LOW): T002 also runs the composition and connection tests, all from code/management — editor_asgi changes, and the plan had two ways to run the tests
- 2026-12-28 — agent decision Q3 (I1, LOW): the plan names 8 MB for the third set, as measured — the plan and the research had different sizes
- 2026-12-28 — tasks updated after analyze pass 1
- 2026-12-28 — analyze passed after 2 pass(es), the second on d5f6d719 without findings; waiting for approval
- 2026-12-28 — approval requested as Q4 for the design at d5f6d719
- 2026-12-28 — approved for implementation in https://github.com/PerfectThymeTech/allegro/pull/498#issuecomment-8157433788 (Q4: A) at d5f6d719: spec, plan and tasks, including agent decisions Q1 to Q3. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss; not a personal decision of his. No merge approval
- 2026-12-28 — scope reassessed before T001: issue 497, FR-001 of issue 295 and the design at d5f6d719 are unchanged; main has no new commits; the diff holds only this feature directory
- 2026-12-28 — reproduction {"requirement":"specs/295-activate-int-shell/spec.md#FR-001","test":"code/tools/tests/test_management_image.py::test_the_pages_of_the_image_connect_as_the_same_version","revision":"snapshot:796d7580731d96e95cfc17addf0d2aca4dafce20b2ee3d95add2b19f701298d8","expected":"A page from the image connects to the console of the same image without the update notice, and the image serves the pages with drafts when drafts are switched on.","actual":"The server answered the image's own page with state_mismatch in the legacy look and in v2, so the browser shows the update notice. The six other tests of the file passed.","result":"fail"}
- 2026-12-28 — T002, first part: with the registration context of the live app for each request and the same state modules in the export, the pages of the image connect in the legacy look and in v2, a page of another version still gets state_mismatch, and all 8 image tests pass. The pages with drafts follow after merging main, which now has 483
- 2026-12-28 — scope compared after merging main at dde52b5 with 483: issue 497, the approved design at d5f6d719 and the diff agree; the drafts setting has the name and values the plan expects; no new impact, scope unchanged
- 2026-12-28 — reproduction {"requirement":"specs/295-activate-int-shell/spec.md#FR-001","test":"code/tools/tests/test_management_image.py::test_the_pages_of_the_image_connect_as_the_same_version","revision":"snapshot:6d7e30c919a543a5410d56a8618368390c52624941e0679fd9da9d96889cc5f6","expected":"A page from the image connects to the console of the same image without the update notice, and the image serves the pages with drafts when drafts are switched on.","actual":"The image built from the merged main has no pages with drafts: the case v2-drafts fails because /app/frontends/v2-drafts does not exist, while legacy and v2 pass","result":"fail"}
- 2026-12-28 — regression {"requirement":"specs/295-activate-int-shell/spec.md#FR-001","test":"code/tools/tests/test_management_image.py::test_the_pages_of_the_image_connect_as_the_same_version","revision":"snapshot:949cf02f225be1d33d819fd66365f513f4eb6c869a079b8f4372d7a32251f5c1","expected":"A page from the image connects to the console of the same image without the update notice, and the image serves the pages with drafts when drafts are switched on.","actual":"A page from the image connects to the console of the same image without the update notice, and the image serves the pages with drafts when drafts are switched on.","result":"pass"}
- 2026-12-28 — T002, second part: the image has a third set of pages with drafts, chosen for v2 with the drafts setting; all 9 image tests pass, a start with drafts on for only one step and a damaged file in the third set are refused, and 227 named management tests pass
- 2026-12-28 — implementation complete
- 2026-12-28 — scope compared before converge pass 1: issue 497, the design approved at d5f6d719 and the full diff to main at dde52b5 agree; only the two task ticks changed in the design; docs/management-frontend.md is one more document with the same fact; scope unchanged
