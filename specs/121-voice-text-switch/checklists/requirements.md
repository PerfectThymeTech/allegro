# Specification Quality Checklist: Console v2 · Switch between voice and text in one conversation

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-14
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [ ] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- Items marked incomplete require spec updates before `/speckit-clarify` or `/speckit-plan`.
- Clarify round 1 (answered by @marvinbuss in PR comment 7717855826) resolved
  the three original markers: FR-010 (a text model writes a bounded recap
  for the speaking model), FR-018 (limits per voice leg) and FR-022 (30 days
  after the last leg). It also confirmed the Test page reading and saving
  after every exchange.
- Clarify round 2 (answered by @marvinbuss in PR comment 7719184167)
  resolved the five round 2 markers: the recap's bounds and the switch-time
  targets (FR-031, SC-003), the caller-visible dialogue as the recap's only
  source (FR-032), starting voice without a recap when it fails (FR-033), the
  active revision per leg (FR-019), and ending the test after an automatic
  goodbye on today's Test page (FR-028).
- Clarify round 3 (answered by @marvinbuss in PR comment 7727891474)
  resolved the three round 3 markers: a later leg after an automatic voice
  goodbye continues with the agent from before the goodbye (FR-018), the
  "new agent" status rows for a switch that starts over at Welcome (FR-028),
  and keeping the conversation on the Test page after a lost voice leg
  (FR-028, FR-016).
- Three `[NEEDS CLARIFICATION]` markers remain for round 4, from the fresh
  scan after round 3: what the 20-leg bound counts, given that each text
  turn is a leg (FR-006), whether a leg in the other mode after a voice leg
  that ended without a switch is a switch (FR-023, FR-025), and which voice
  endings today's Test page treats as lost (FR-028, FR-016).
- Public contract values (error codes and reasons, end codes, event names)
  appear because they are the observable behaviour that clients and
  simulated callers rely on, as in feature 007; no technology choice is made.
