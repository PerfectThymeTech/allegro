# Implementation Plan: Image audit fails on main: sqlite-libs 3.53.4-r0 HIGH CVEs in the Alpine base

**Branch**: `copilot/fix-image-audit-failure` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/101-fix-sqlite-image-cves/spec.md`

## Summary

The pinned `python:3.15.2-alpine3.24` base ships `sqlite-libs` 3.53.4-r0, which has three HIGH CVEs
fixed in 3.54.1-r0, so the image audit (Trivy 0.76.2, HIGH and CRITICAL, exit code 1) fails in CI and in
Publish Images. Each scanned Python Alpine stage gets one more `apk add --no-cache --upgrade` line,
`'sqlite-libs>=3.54.1-r0'`, with a comment that says why and when to drop it, exactly like the existing
`krb5-libs` and BusyBox upgrades. A parametrized static test, written first, fails until all three stages
have the line. The two maintained documents that list the base-package upgrades are updated.

## Technical Context

**Language/Version**: Dockerfile (Alpine 3.24 `apk`); Python 3.14 for the tool tests (`code/tools`)

**Primary Dependencies**: Alpine `main` repository package `sqlite-libs` 3.54.1-r0 (published, checked in
the v3.24 `APKINDEX` on 2026-12-09); no Python or Node dependency changes

**Storage**: N/A

**Testing**: pytest in `code/tools/tests/test_static_checks.py` (static Dockerfile checks), run with
`uv run --project code/tools --locked python code/tools/scripts/ci.py test`; image verification with
a local Trivy 0.76.2 scan (HIGH, CRITICAL) of all three scanned images, and the full
`code/tools/scripts/audit_dependencies.py --images` run in CI

**Target Platform**: Linux container images (runtime and management), built by Foundation CI and Publish Images

**Project Type**: Container build fix (infrastructure of two existing applications)

**Performance Goals**: N/A (one extra small `apk` layer per stage)

**Constraints**: No base-digest bump, no scanner, threshold or exception-list change (spec FR-002, FR-005)

**Scale/Scope**: 2 Dockerfiles (3 stages), 1 test file, 2 docs

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Result |
| --- | --- | --- |
| I. Azure-First | No new platform dependency; the Alpine repository is already the source of the base packages | Pass |
| II. Security-First | Removes three HIGH CVEs that block release; no exception added | Pass |
| III. Documentation | `docs/containers.md` and `docs/security.md` updated in the same change; the design diagram is below | Pass |
| IV. Bounded Microservices | No service boundary change | Pass |
| V. Python and Reflex | No application code change | Pass |
| VI. Real-time call handling | No call-path change | Pass |
| VII. Logging and monitoring | No change | Pass |
| VIII. Terraform | No infrastructure change | Pass |
| IX. Tests | Regression test that fails without the fix (T001) | Pass |
| X. Spec before code | `specs/101-fix-sqlite-image-cves/`, issue #101 | Pass |
| XI. Humans own decisions | Analyze findings and approval go to a person | Pass |
| XII. Test-first | T001 is written and seen failing before T002 | Pass |
| XIII. One issue, one feature | Only this feature directory; no shared asset changes | Pass |
| XIV. Separation of duties | Reviewed by Copilot code review and the spec-conformance reviewer | Pass |
| XV. Supply chain | Constitution 2.5.0 permits an OS-package minimum on a digest-pinned base while CI and publication scan built images and fail on HIGH or CRITICAL findings. The `sqlite-libs>=3.54.1-r0` floor is the reviewed fixing release, raised only by reviewed PR; adjacent comments explain the upgrade and its removal condition. CI audits all three stages and Publish Images scans each image before publication. | Pass |
| XVI. Simplicity | One line per stage, same pattern as `krb5-libs`; rejected alternatives below | Pass |

Post-design re-check: no change, all pass.

## Design

```mermaid
flowchart LR
    base["python:3.15.2-alpine3.24 (pinned digest)<br/>sqlite-libs 3.53.4-r0"]
    subgraph backend["code/backend/Dockerfile"]
        bfinal["final stage<br/>apk add --upgrade sqlite-libs>=3.54.1-r0"]
    end
    subgraph management["code/management/Dockerfile"]
        mbuild["build stage<br/>apk add --upgrade sqlite-libs>=3.54.1-r0"]
        mfinal["final stage<br/>apk add --upgrade sqlite-libs>=3.54.1-r0"]
    end
    alpine["Alpine v3.24 main<br/>sqlite-libs 3.54.1-r0"]
    base --> bfinal
    base --> mbuild
    base --> mfinal
    alpine --> bfinal
    alpine --> mbuild
    alpine --> mfinal
    bfinal --> scan["Image audit: Trivy 0.76.2<br/>HIGH,CRITICAL, exit code 1"]
    mbuild --> scan
    mfinal --> scan
    test["test_static_checks.py<br/>parametrized over the 3 stages"] -. guards .-> bfinal
    test -. guards .-> mbuild
    test -. guards .-> mfinal
```

- **Where the line goes**: directly after the existing `krb5-libs` upgrade in each scanned stage, with
  adjacent comments explaining the CVEs and directing removal only after verifying that a newly pinned
  base already contains `sqlite-libs` 3.54.1-r0 or later. The management `build` stage gets the same
  comments so FR-004 holds for every stage.
- **Regression test**: `test_python_alpine_stages_upgrade_patched_sqlite_libs`, parametrized over
  `("backend/Dockerfile", -1)`, `("management/Dockerfile", 2)` and `("management/Dockerfile", -1)` like
  the `krb5-libs` test, asserting
  `["apk", "add", "--no-cache", "--upgrade", "sqlite-libs>=3.54.1-r0"] in installs`.
- **Removal guidance check**: a separate parametrized static test verifies the adjacent removal
  guidance in each scanned stage. Both maintained docs state the same verification condition.
- **Failure behavior**: if the Alpine repository can't satisfy the floor, `apk` fails and the image build
  stops; no image with the vulnerable library is produced.
- **Rollback**: revert the commit; the images then fail the scan again, as on `main` today.
- **Threats**: none new. The change only raises the minimum version of a package from the same signed
  Alpine repository that the base already uses.

## Project Structure

### Documentation (this feature)

```text
specs/101-fix-sqlite-image-cves/
├── spec.md
├── plan.md              # This file
├── research.md
├── quickstart.md
├── checklists/requirements.md
├── gates.md
└── tasks.md             # /speckit-tasks
```

No `data-model.md` or `contracts/`: the fix has no data entities and changes no interface.

### Source Code (repository root)

```text
code/backend/Dockerfile                 # final stage: + sqlite-libs upgrade
code/management/Dockerfile              # build and final stages: + sqlite-libs upgrade
code/tools/tests/test_static_checks.py  # + regression test
docs/containers.md                      # base-package upgrade paragraph
docs/security.md                        # dated incident paragraph
```

**Structure Decision**: Edit the existing files in place; no new modules.

## Rejected alternatives

| Alternative | Why rejected |
| --- | --- |
| Bump the base image digest | Not needed: the package upgrade fixes the findings (FR-005 forbids an unneeded bump). A new digest would also change every other base package and need its own scan and review |
| Add a vulnerability exception | The issue requires no new exception; Principle II only allows time-limited mitigations, and a fix is available |
| Remove `sqlite-libs` from the images | Python's `sqlite3` module links it; removing a base library risks breaking the interpreter and is a larger change |
| A generic `apk upgrade` of every package | Changes unrelated packages without review, makes builds less reproducible, and hides which CVE each line fixes |
| Fold `sqlite-libs` into the existing `krb5-libs` line | Mixes two removal conditions in one line; one line per incident makes dropping each pin independent |
| Upgrade the backend `build` stage too | That stage is neither scanned nor shipped (spec edge case), so it adds no protection |

## Complexity Tracking

No violations.
