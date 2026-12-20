# Feature Specification: Validation catalog and revision-bound evidence

**Feature Branch**: `copilot/validation-test-catalog-evidence`

**Issue**: #230 | **Created**: 2026-12-18 | **Status**: Draft

**Input**: Make existing checks easy to find and hand off without repeating applicable work.

**Track**: Compact. This is reversible guidance in the [test guide](../../docs/testing.md).
It changes no executable behavior, access, costs or required checks.

## User Scenarios & Testing

### User Story 1 - Select a check (Priority: P1)

An implementing agent needs a useful first check without guessing at commands or prerequisites.

**Independent test**: Look up a shared control, recording fault and image scan change.
For each, locate the supported command, setup and coverage limits. With unknown impact,
select full applicable validation rather than guessing at a subset.

### User Story 2 - Hand off the result (Priority: P1)

An independent reviewer needs to know what ran and what remains unproven.

**Independent test**: Read one sample handoff. Identify the successful check and the
blocked check, who can finish it and where. Reuse equivalent evidence without asking
for a repeat; change the inputs or scope and identify what must be rechecked.

### Edge Cases

An absent evidence link is not a pass. A denied command is not a failed test.
A passing fixture does not establish human acceptance or a live result.

## Requirements

### Functional Requirements

- **FR-001**: Map each of the three changes to the smallest supported existing command,
  prerequisites and suite link. Verify references and require full applicable validation
  when impact is uncertain.
- **FR-002**: Provide one short, copyable, clearly labelled synthetic or redacted example
  with exact tested revision, platform, relevant inputs, selection, outcomes and evidence
  link when available. Include both success and a block with its reason.
- **FR-003**: Distinguish a test failure, skip, missing capability and permission denial.
  Explain the approved fallback, including outstanding human or protected checks.
  Preserve required keyboard, accessibility, speech and usability checks.
- **FR-004**: Reuse prior evidence only for equivalent inputs, platform and scope. If
  equivalence is uncertain, revalidate. Never count another revision's result as a
  required check on the current revision.

## Success Criteria

- **SC-001**: All three lookups resolve to existing commands and suite references;
  the unknown-impact case leads to full applicable checks.
- **SC-002**: From the example a reviewer can identify both outcomes, the tested
  revision and the next action without raw logs, and distinguish all four non-pass states.
- **SC-003**: A reviewer can reuse a matching result, reject a changed input or scope,
  and leave another revision's required checks outstanding.

## Assumptions

Existing suites and authorization rules remain authoritative. No new jobs, execution of
guide text, automated reuse, routing, notification changes, permissions or credentials.
Required CI, security checks and independent reviews still apply. To correct misleading
guidance, revert the guide edit and revalidate any unsupported claims.
