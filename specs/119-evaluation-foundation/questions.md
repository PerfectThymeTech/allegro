---
feature: 119-evaluation-foundation
gate: implement
round: 2
status: open
---

# Implementation round 2: T033 blocked

T049 passed the offline image, import, fixture and dependency checks at
`e16341b`. These checks do not qualify the protected path or the live suite.

## Q1: Protected evaluation handoff

**Question:** Can you link the merged #193 and shared workflow PRs, protected deployment checks, private connectivity and synthetic smoke results so offline T033 suite preparation can begin?

**Recommended:** Wait until all handoff requirements pass.

On [#183](https://github.com/PerfectThymeTech/allegro/pull/183) reply
`@copilot Q1: proceed with offline T033 preparation — <links>` using normal
[protected review and workflow records](quickstart.md#protected-verification).
No separate certification is needed.
Do not post logs, sample data or credentials. Publication and live execution
still require independent review of the exact candidate and separate authorization.

## Analysis pass 5: revised evaluation prerequisite

At `ccf86d9`, 33 requirements and 17 success criteria map to 49 tasks;
all 70 constrained fields have implementing citations. No unresolved design
findings or accepted risks. The requirements checklist remains 16/16.

### Fresh implementation approval (answered)

**Answer:** [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7753346448)
the revision at `6a8260f` on 2026-12-15. Resume with offline T049 only;
the protected handoff and separate authorization for T033 remain outstanding.

### Handoff reviewed against [#193 at 447c02c](https://github.com/PerfectThymeTech/allegro/blob/447c02c/specs/192-azure-synthetic-evaluation/quickstart.md#handoff-to-183)

- **Ordering:** T049 brings forward only T044's synthetic target and checks.
  #192 smoke needs no #183 service or T046 stores. The [live suite](quickstart.md#protected-verification)
  still needs its own reviewed source, image binding and authorization.
- **Ownership:** T046 consumes #192's `evaluation_services`, not a duplicate
  allocation. Use #192 FR-004/005 configuration, freshness checks and protected
  review once. Its reference to the previous FR-023 does not reinstate a
  separate #119 report. A path requiring one is not the agreed handoff.
- **Reporting:** the PR receives only the verified summary, not per-case or
  per-field results. Detailed comparisons stay in regional Azure.
- **Limits:** Luna only today. A Sol comparison needs a demonstrated quality
  deficit and separately reviewed pin support and sizing. Neither a live result
  nor a compatible merged path is established by this analysis.

## Implementation Q1 — revise, do not proceed

[Maintainer answer](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7751973267):
use the [#193 protected path](https://github.com/PerfectThymeTech/allegro/pull/193#issuecomment-7751694124)
and normal FR-023 checks, not a dedicated runner or separate certification.
T001–T032 remain complete. Their offline tests cannot qualify the live path.
T033 stays blocked until the compatible handoff and deployment checks exist.
The full synthetic run still must pass before T046 and merge.

## Prior approval: analysis pass 4

[Pass 3 decisions](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7711910395)
Q1 B and Q2 A are recorded in [clarifications](spec.md#clarifications).
Pass 4 found no unresolved findings. No risks were accepted. All 16
[checklist items](checklists/requirements.md) pass.

- **C1:** Only Luna availability was confirmed. The new Q1 supersedes the
  earlier reporting mechanism, not the checks or joint sizing.
- **U2:** The [contract](contracts/evaluation.md#case-inputs) now specifies
  independent UTF-8 byte limits for case names and expected results at draft
  write and publication, in addition to the full conversation allowance.

[@marvinbuss approved implementation](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7713516404)
on 2026-12-14 against `53de805` only. This approval does not cover the revision.
