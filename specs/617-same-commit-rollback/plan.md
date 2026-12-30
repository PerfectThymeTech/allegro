# Implementation Plan: Going back always means both apps, to the same commit

**Date**: 2026-12-30 | **Spec**: [#617](spec.md)

## Change

Text in three guides changes, and one existing test file checks it:

- `docs/runbooks/image-publishing.md`, *Roll back*: the rule becomes the first paragraph, with the reason in one sentence (FR-001). Step 1 asks for both images of that commit, without "independently" (FR-002). The two sentences of FR-004 go. Everything else stays (FR-005, FR-006).
- `docs/runbooks/environment-bring-up.md`, *Rollback*: only a link to *Roll back* (FR-003).
- `docs/runbooks/recordings.md`: the sentence about the way back says that both apps go back together, and keeps its link (FR-008).
- `code/tools/tests/test_static_checks.py`: a new test checks these texts, and the existing one no longer asks for "independently" (FR-007).

Rationale: One rule in one place is the smallest text that can't contradict itself. Python and pytest already check this guide, so nothing new is needed.

Checks: The new test fails before the text changes and passes after it. Then `ci.py check` and the CI check `Project checks` pass.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","current scope"]}

## Constitution Check

Before design: passed. Compact track (X): small, reversible text. The test comes first (IX), the guides change in this pull request (III), and no shared asset changes (XIII).

After design: passed, unchanged. No service, permission, data or deployment changes. Reverting the commit restores the old text.
