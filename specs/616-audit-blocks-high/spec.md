# Feature Specification: The dependency check blocks only from HIGH

**Issue**: [#616](https://github.com/PerfectThymeTech/allegro/issues/616)

**Observed behavior**: The dependency check lets two MODERATE findings in `minimatch`
pass through exceptions that are valid for seven days. When they expire, the check
stops before it looks at anything. Every pull request with code changes and the merge
queue then fail. This happened on
[21 December 2026](https://github.com/PerfectThymeTech/allegro/actions/runs/50757182363),
where both affected jobs stopped with `mirror_gap_policy_invalid`. The current
exceptions expire on 1 January 2027 at 16:24 UTC.

**Expected behavior**: The check blocks on findings rated HIGH or CRITICAL and on
findings without a known rating. It reports LOW and MODERATE findings and passes. No
date can make it fail.

```sdd-scope
{
  "repair": false,
  "expected": "The dependency check fails for HIGH, CRITICAL and unrated findings in Python and frontend packages. It reports LOW and MODERATE findings with their number and ID and passes. It needs no exceptions and no renewal.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers see another result: MODERATE findings no longer stop a pull request."},
    "intentChanged": {"value": "yes", "fact": "SC-006 of feature 008 asks for a documented exception for every known vulnerability. Issue 616 drops this for LOW and MODERATE findings of the dependency check."},
    "interaction": {"value": "no", "fact": "No page or control of an application changes."},
    "interface": {"value": "no", "fact": "Only people used the removed option for checking exceptions again. No workflow or script calls it or reads the output of the check."},
    "data": {"value": "no", "fact": "No stored data or format of an application changes. The file with the exceptions is removed."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "yes", "fact": "LOW and MODERATE findings in dependencies no longer block a merge. HIGH, CRITICAL and unrated findings still do."},
    "privacy": {"value": "no", "fact": "The check sends only public package names, versions and advisory IDs, as today."},
    "breaking": {"value": "no", "fact": "The applications and the workflow steps stay as they are."},
    "destructive": {"value": "no", "fact": "No data is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the exceptions. They would then need new dates."}
  }
}
```

**Feature Branch**: `copilot/renew-minimatch-dependency-dates` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "From 1 January, 16:24 UTC, CI fails for every code change"

**Restores**: no earlier requirement, because the check works as it was designed. The
change follows Principle II of the
[constitution](../../.specify/memory/constitution.md), which blocks on critical and high
findings. For LOW and MODERATE findings of this check, it replaces SC-006 of
[feature 008](../008-allegro-platform-hardening/spec.md).

Acceptance scenarios: User Story 1 has the MODERATE and LOW findings and the passed expiry date, User Story 2 the HIGH, CRITICAL and unrated findings and the failed lookup.

## Clarifications

### Session 2026-12-30

Both answers are from [this comment](https://github.com/PerfectThymeTech/allegro/pull/625#issuecomment-8218815634).

- Q1: Which rating counts for a Python finding whose own record has none? → A: The
  rating of the GitHub record that the finding names as the same advisory. With several,
  the highest counts. Without any, the check blocks. A rating that can't be looked up
  counts as unknown and blocks.
- Q2: What should happen to the heading "Approved Mirror-Gap Exceptions" in
  `docs/security.md`, which a finished feature still links to? → A: The heading stays,
  and below it only the sentence on what blocks and that there are no exceptions anymore.

## User Scenarios & Testing

### User Story 1 - Lower findings don't stop the work (Priority: P1)

As a maintainer, I want LOW and MODERATE findings to be reported without blocking, so
that CI doesn't fail because a date has passed.

**Why this priority**: Without it, no code change can be merged from 1 January.

**Independent Test**: Run the check with one MODERATE finding and no exception.

**Acceptance Scenarios**:

1. **Given** a MODERATE finding in a frontend or Python package, **When** the check
   runs, **Then** it passes, and the output has the number of findings and the ID.
2. **Given** a LOW finding, **When** the check runs, **Then** the result is the same.
3. **Given** the two known `minimatch` findings, **When** the check runs after 1 January
   2027, 16:24 UTC, **Then** it passes without a renewal.

---

### User Story 2 - Serious findings still block (Priority: P1)

As a maintainer, I want the check to fail for serious findings and whenever it can't tell
how serious one is.

**Why this priority**: The constitution requires it.

**Independent Test**: Run the check with one HIGH finding.

**Acceptance Scenarios**:

1. **Given** a HIGH or CRITICAL finding in a frontend or Python package, **When** the
   check runs, **Then** it fails, and the output names the package and the ID.
2. **Given** a finding without a known rating, **When** the check runs, **Then** it fails.
3. **Given** a finding whose rating can't be looked up, **When** the check runs,
   **Then** it fails.
4. **Given** a MODERATE and a HIGH finding together, **When** the check runs, **Then** it
   fails, and the output names both.
5. **Given** a Python finding whose own record has no rating, **When** the GitHub records
   that it names as the same advisory are rated, **Then** the highest of these ratings
   decides.

### Edge Cases

- The same advisory affects several packages: each one counts and is reported.
- The Python audit fails, skips a package or returns nothing: the check fails, as today.
- The advisory service answers with an error or an unexpected record: the check fails.
- A Python finding names several GitHub records and one can't be looked up: the check
  fails.
- An advisory that was MODERATE is rated HIGH later: the next run fails.

## Requirements

### Functional Requirements

- **FR-001**: The check MUST fail for a finding rated HIGH or CRITICAL, in Python and in
  frontend packages.
- **FR-002**: The check MUST fail for a finding without a known rating, and when the
  rating can't be looked up. For a Python finding whose own record has no rating, the
  highest rating of the GitHub records that it names as the same advisory counts. If it
  names none, or one of them has no rating or can't be looked up, the rating is unknown.
- **FR-003**: LOW and MODERATE findings MUST NOT fail the check.
- **FR-004**: The output MUST show the number of findings and the ID of each one, also
  when the check passes.
- **FR-005**: An incomplete audit MUST fail the check, as today.
- **FR-006**: The exceptions, their file, the code that reads them, the option to check
  them again and their tests MUST be removed. No date may decide the result.
- **FR-007**: `docs/security.md` MUST say in one sentence what blocks and what doesn't.
  The sentence stands below the heading *Approved Mirror-Gap Exceptions*, together with
  the note that there are no exceptions anymore. All other text of that section goes.
- **FR-008**: `docs/library-decisions.md` MUST keep the reason why `minimatch` stays on
  10.x, without an expiry date.
- **FR-009**: The scan of the images MUST stay as it is.

## Success Criteria

### Measurable Outcomes

- **SC-001**: The check passes in CI after 1 January 2027, 16:24 UTC, with the two known
  findings in its output.
- **SC-002**: One automated test has a MODERATE finding and passes the check. Before the
  change it fails.
- **SC-003**: One automated test has a HIGH finding and fails the check.
- **SC-004**: The documentation check passes, so no link leads nowhere.

## Assumptions

- If this can't be merged by 31 December 2026, 18:00 UTC, both dates are renewed in a
  separate pull request first, as the issue says.
- Dated records, such as acceptance reports, keep their text. A link in them to
  something that was removed becomes plain text.

## Out of scope

- An update of `minimatch` or of the packages that need it.
- Trivy, Dependency Review and the workflows.
