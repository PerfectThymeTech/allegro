---
feature: 720-export-import-version
issue: 720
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
updated: 2027-01-02
---

# Gate ledger: 720-export-import-version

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

- 2027-01-02 — spec created from the issue, with the enhanced evidence because content leaves an environment and a file from outside enters one
- 2027-01-02 — agent decision (visual): the result of the check uses the card on the right of the list, because details and comparisons already appear there and the list of changes needs the room
- 2027-01-02 — clarify round 1: 5 question(s) posted
- 2027-01-02 — scope compared on resume: the issue, its text and main are unchanged, and only the answers of round 1 and the two instructions of the same comment were added
- 2027-01-02 — clarify round 1: 5 answered by the maintainer marvinbuss, all A, 0 deferred; the list of 297 replaces 298
- 2027-01-02 — agent decision Q6 (clarify): a version whose file would be larger than 2 MB is not exported and one sentence says so — the limit protects the import, and only an extreme version reaches it
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1: every requirement has a task, every constrained field is cited and the line table adds up; one LOW finding, an unclear case for another order, is fixed
- 2027-01-02 — independent security and privacy review of the design by a review agent: nothing CRITICAL or HIGH, 6 MEDIUM and 8 LOW findings, all taken into the design; the gates from clarify on were reset for this
- 2027-01-02 — agent decision Q7 (P1, LOW): the file holds fingerprints of the names of addresses and sign-ins, not the names — an import only needs to know whether one differs
- 2027-01-02 — agent decision Q8 (S3, MEDIUM): while the voices here are not known, the check is not possible and nothing is left out — otherwise every voice would count as missing
- 2027-01-02 — agent decision Q9 (S4, MEDIUM): the confirm must come to the same result as the check — otherwise a part could be left out that was never named
- 2027-01-02 — agent decision Q10 (S8, LOW): an import always ends an approval or open request of the replaced draft — an import is a new draft
- 2027-01-02 — agent decision Q11 (S1, MEDIUM): a new version is refused if input constraints refer to another document — import and publish share their rules, and stored versions still load
- 2027-01-02 — agent decision Q12 (S5, S6, MEDIUM): address and sign-in come from live or else from the approved entry, parts that depend on a missing server go with it, and content above 512 KiB is refused first — safe defaults that an environment already has
- 2027-01-02 — agent decision Q13 (S2, MEDIUM; S7, S9, S10, S11, P2 and P3, LOW): the texts now match how drafts record their audit, the export uses the existing audit service, items are sorted by ID, and recovery covers every open draft — corrections without another outcome
- 2027-01-02 — second look by the review agent: security and privacy acceptable, 13 of 14 findings resolved and 1 partly; 1 MEDIUM about the line count and 5 LOW new findings
- 2027-01-02 — agent decision Q14 (S7 rest, N2, N3, N4, N5, N6, LOW): the result digest leaves out times, the page reads the voices before a check, the synthetic host builds its audit service from its own sink, lists inside an item keep their order, and the check is refused only if unknown voices matter — corrections without another outcome
- 2027-01-02 — finding N1 (MEDIUM): the table now has 611 lines instead of 600 and work stops at 620; the maintainer decides this with the approval
- 2027-01-02 — clarify passed again after the review; fresh scan found no remaining questions
- 2027-01-02 — plan updated after the review
- 2027-01-02 — tasks updated after the review
- 2027-01-02 — analyze pass 2: no open findings; every requirement has a task, the line table adds up to 611, and the commands of the format document ran as written; the line count follows the rule of the maintainer, because the plan names what could be left out
- 2027-01-02 — the documentation check passed on the design that approval is asked for
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — approval question Q15 posted; it names the 611 lines and every agent decision
- 2027-01-02 — approval question without a presentation ID, as the template asks; the answer is a plain approve comment
- 2027-01-02 — approved for implementation by @marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8303492106 for the design at 30c39fd; 611 lines and the decisions Q6 to Q14 are accepted, and the agent review is accepted for int
- 2027-01-02 — scope compared on resume: issue, main and the approved spec, plan and tasks are unchanged; the one direction of the approval, a later field of a server without a new format version, only changes the format document, the data model and decision D7
- 2027-01-02 — scope compared before T001: the issue, the approval comment, the approved spec, plan and tasks and the diff agree; the only addition is the sentence on later fields of a server that the maintainer asked for with the approval; no obligation is lost
- 2027-01-02 — T001 evidence: unit, contract and integration tests of the export pass, also the live drafts and bootstrap audit tests, 82 in total; the quick check passes; the docs check passes with 1748 documents and 177 diagrams. The new tests were written before the product code but not run before it, so there is no observed red run
- 2027-01-02 — T001 deviations: the live host passes an equivalent audit service on the same audit container and retention instead of the existing object; and the secret scan of the tools exempts only whole digest lines of the example in the two documents of the format, with a test, because JSON cannot carry an exception comment. The second one is not named in the plan
