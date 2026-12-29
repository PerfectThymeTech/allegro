---
applyTo: "specs/**"
---

# Feature specification artifacts

Files under `specs/<NNN>-<slug>/` belong to exactly one feature and one
issue (`NNN` is the zero-padded issue number).

- `spec.md` describes **what** and **why**, with no technology choices.
  Requirements (`FR-###`) and success criteria (`SC-###`) must be testable.
  Record clarification answers under `## Clarifications` → `### Session YYYY-MM-DD`.
- `plan.md`, `research.md`, `data-model.md`, and `contracts/` describe **how**.
  Every rejected alternative needs a reason.
- `tasks.md` task IDs (`T###`) are stable. Add new tasks with the next free ID,
  and check a task (`[x]`) only when its work is in the branch.
- `gates.md` is the gate ledger. Change its front matter only through
  `python3 .specify/extensions/agentic/scripts/python/gates.py`, and only as
  the clarify, analyze, implement, and converge commands describe. Never set
  `clarify: passed`, `analyze: passed`, or `approval: approved` without the
  human answers and agent decisions recorded in the spec or ledger.
  *Who decided* in `REVIEW.md` says what counts as a person's answer or approval.
- `questions.md` holds open questions for asynchronous answers. Keep the
  front matter (`gate`, `round`, `status`) accurate.
- When reviewing, flag any change to a feature directory other than the one
  that the pull request's issue owns, except files that come unchanged from
  an open pull request that the description names with `Builds on #N` or in
  the status row **Builds on**.
