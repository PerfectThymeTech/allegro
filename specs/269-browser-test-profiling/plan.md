# Implementation plan: Standalone offline management profiling tools

**Increment:** [#269](https://github.com/PerfectThymeTech/allegro/issues/269) |
**Parent:** [#223](https://github.com/PerfectThymeTech/allegro/issues/223), open |
**Draft:** [#238](https://github.com/PerfectThymeTech/allegro/pull/238) |
**Branch:** `copilot/ci-profile-management-browser-tests` |
**Design:** [spec](spec.md), revised 2026-12-17

## Scope and ownership

The management test tooling maintainer owns this increment. The CI integration
maintainer owns any later activation, subject to separate human approval.
These are accountable roles, not individual assignments or review evidence.
The [approved parent design](https://github.com/PerfectThymeTech/allegro/tree/6479855375e98b9539d024b51311be624424a0b2/specs/223-browser-test-profiling)
received [limited offline approval](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7790231883)
and [T024 approval](https://github.com/PerfectThymeTech/allegro/pull/238#issuecomment-7799807769)
at `00dd42c9`. Neither covers this revision. The [starting checkpoint](https://github.com/PerfectThymeTech/allegro/commit/1686b8bfba14cd17673147ee2fded51248192008)
contains the local recorder, v1 readers and T024 identity checks. It is
**not yet safe to land as an inactive increment**.

Land [#235](https://github.com/PerfectThymeTech/allegro/pull/235) first.
Before implementing, integrate its landed version and inspect the management
workspace, lock restoration and output paths in `code/tools/scripts/ci.py`
and `docs/testing.md`. Preserve its isolation and cleanup, including failures.
If that changes this design materially, reopen the affected gates. Do not
implement or dispatch validation for #235 here. No dependency on #236,
uploaded profiles, qualifying samples or a Windows PR job.

## Technical context and smallest change

Keep existing locked Python 3.14 tools, Python 3.15 management tests, pytest,
Reflex and Playwright. No new service, permission, dependency, cache, job,
network client or persistent store. Offline readers consume local files only;
the explicit local `profile` command runs the existing serial workload, not
an extra pass. See [contract](contracts/profile.md), [data model](data-model.md)
and [research](research.md).

```mermaid
flowchart LR
  N[Existing Ubuntu and Windows jobs] --> D[Unchanged default commands]
  D --> R[Original results and cleanup]
  L[Explicit local profile] --> F[One export and full run]
  F --> P[Ignored v1 files]
  P --> V[Offline validation]
  S[Local paired observations] --> V
  V --> C[Parity or safe differences]
  V --> B[Separate cohorts or gaps]
```

```mermaid
sequenceDiagram
  participant U as Caller
  participant T as Tools
  participant M as Management tests
  U->>T: Select command
  alt Default or invalid profiling input
    T->>M: Existing invocation without recorder
    M-->>T: Original outcome
  else Explicit local profile
    T->>T: Create fresh local export checkpoint
    T->>M: One full run with scoped recorder
    M-->>T: Safe phases or incomplete outcome
    T->>T: Finalize local files without CI publication
  end
  T-->>U: Preserve original exit or report evidence failure
```

**T025 is the only proposed implementation push.** Write offline regressions
first, then make the following changes together after renewed approval:

- Separate **recognition** from **activation**. Keep T024's precise repository,
  workflow, OS, job and event checks, tested directly. `frontend`, `test`,
  `quick` and direct pytest must not enable recording merely because the job
  matches. No new CI opt-in setting. Only the explicit local `profile` command
  may create a fresh local run and pass the recorder identity to its own full
  management child. Do not write `GITHUB_STEP_SUMMARY` or upload files.
- Preserve the pre-feature Playwright output location for ordinary runs.
  Remove the unconditional `--output=test-results/playwright` override from
  `code/management/pyproject.toml`; isolate Playwright cleanup only in the
  explicitly profiled child. Keep that child's invocation guard consistent
  in `code/management/tests/profile_recorder.py`. Verify an interrupted or
  stale checkpoint cannot arm a later direct run. No global recorder setting,
  host sharing, coverage, timeout, order, socket or browser assertion change.
- Leave `management_profile.py`'s schema and offline comparison rules intact.
  Keep synthetic coverage for T024, the offline tools and host lifecycle.
  Update `docs/testing.md` in the same push to distinguish recognition from
  production of evidence. Reverting the opt-in path must never restore
  automatic recording; recover by ceasing local use and removing only its
  ignored outputs. No migration or deployment is required.

## Acceptance and verification

The [quickstart](quickstart.md) names the commands and expected results.
T001-T012 and T016-T020/T024 are retained work, not instructions to replay
old commits. Their unchanged negative and positive cases remain required;
recheck the activation boundary and any dependencies affected by #235.
Use isolated doubles for scheduler identity and error paths, not live timing
runs. Existing required checks, independent code and specification reviews,
SDD approval and convergence remain mandatory. A missing, skipped or weakened
required test blocks merge. No measured speedup, deployment or reporting
access is an acceptance condition for these tools.

## Parent register

The [original task text](https://github.com/PerfectThymeTech/allegro/blob/1686b8bfba14cd17673147ee2fded51248192008/specs/223-browser-test-profiling/tasks.md)
is retained by stable ID. The following are **open, not completed or waived**.
They are not executable tasks on this increment. Track them on #223 and
use independently approved sub-issues, branches, PRs and ledgers before
starting each successor. Link the approved revision, name owners and record
evidence and rollback there. No child work is authorized here.

| Parent work | Accountable owner | Prerequisite and completion evidence |
| --- | --- | --- |
| T023: integration and qualification | CI integration maintainer | Coordinate separately with [#236](https://github.com/PerfectThymeTech/allegro/pull/236) and [#263](https://github.com/PerfectThymeTech/allegro/issues/263). W1 explicitly excludes profile upload. Dedicated wiring and activation approval must precede real artifact, retention, cache, failure and identity checks. |
| T013-T015: collect baselines and optimize | Management test maintainer | Verified organic unsplit baselines and explicit proceed decision. Preserve the exact inventory, ownership and isolation. Prove the candidate with regression tests and retain only a measured safe improvement. |
| T021: measurements and adoption | CI reporting maintainer | Comparable before/after evidence, separate Ubuntu PR and scheduled Windows cohorts, at least ten per exact group, complete manifest parity, queue and cost evidence. No manual top-ups or claims from synthetic inputs. |
| T022: integrated operator guide and rollback | CI integration maintainer | Document actual publication, optimization and any separately adopted layout only after qualification. The standalone local guide stays in #238. |
| FR-011/012/014/015 and SC-005: balanced execution | CI check-policy maintainer | Only a separately approved pilot after qualifying nightly p95 exceeds 35 minutes. Require exact whole-module coverage, no empty lanes, failure propagation and rollback. Nightly elapsed cannot substitute for PR latency. Keep unsplit absent a new decision. |

## Constitution check

**Standard** (X): a reversible, inactive extension of local test tooling,
not a bug restoration. No change to production trust, data access, credentials,
infrastructure or runner capacity. Retain closed-schema validation, safe
identities and hostile-input tests (II, VII, XV). Reassess before any later
publication or change to a trust boundary. Azure, Terraform, call paths,
agent behavior and end-user journeys are untouched; existing platform and
accessibility checks stay required (I, IV-VI, VIII, XVII-XVIII).

Documentation, test-first verification, approvals and independent reviews
apply to this increment (III, IX-XI, XIV, XVI). Under XIII, #269 owns
the existing #238 branch, PR and ledger. The [pre-transfer draft](https://github.com/PerfectThymeTech/allegro/tree/4418cf8561d25fb9413cc27134a607e7cd7cb39c/specs/223-browser-test-profiling)
preserves the original location and decisions. Reference #223 without closing
it. Before landing, verify GitHub's Development links as well as the PR body:
only the child may close. The parent register is a handoff, not evidence of
qualification or activation.
