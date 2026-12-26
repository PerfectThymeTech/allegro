---
applyTo: ".specify/assessments/**"
---

# Idea assessment artifacts

Files under `.specify/assessments/<NNN>-<slug>/` belong to exactly one idea
issue (`NNN` is the zero-padded issue number). Spec Kit's `assess` extension
writes them, and `/speckit-agentic-assess` drives the run.

- `intake.md`, `research.md`, `problem.md`, `concept.md`, and `decision.md`
  hold evidence and a decision, never implementation. Every claim is cited or
  tagged `ASSUMPTION`, and `research.md` keeps an *Evidence Against the Idea*
  section.
- Resolve clarifications by refining these files in place. Human answers
  become cited evidence (`[source: @login in PR #N]`).
- `decision.md`'s `**Verdict**:` line must match `verdict:` in `gates.md`. A
  `go` needs adequate evidence and a recommended concept.
- `gates.md` is the assessment ledger. Change it only through
  `python3 .specify/extensions/agentic/scripts/python/gates.py`. Set
  `approval: approved` only after a person explicitly accepts the verdict.
  *Who decided* in `REVIEW.md` says what counts as that acceptance.
- An assessment pull request changes only its own assessment directory and
  references its issue with `Refs #N`. When reviewing, flag source changes,
  feature specs, or edits to another assessment.
