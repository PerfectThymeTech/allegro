# Feature specifications

Each directory here holds one feature, named `<NNN>-<slug>`, where `NNN` is
the zero-padded GitHub issue number (issue #42 → `042-photo-albums`). Spec Kit
commands create and maintain these directories. See
[the process guide](../docs/process.md).

| File | Purpose |
| --- | --- |
| `spec.md` | What and why: user stories, requirements (`FR-###`), success criteria (`SC-###`), and `## Clarifications` |
| `plan.md`, `research.md`, `data-model.md`, `contracts/` | How: the technical design |
| `tasks.md` | Dependency-ordered tasks (`T###`) |
| `checklists/` | Requirement-quality checklists |
| `gates.md` | Gate ledger: the state of every human-gated loop (checked by `SDD gates`) |
| `questions.md` | Open questions waiting for a human answer |

Directories stay here after their pull request merges, as the permanent record
of what was built and why. Later changes get a new issue and a new directory.

**In the template repository,** the directories here are the template's own
features (it builds its improvements through the same process). A repository
created from the template removes them in its first pull request, because its
issue numbers start again at 1 and issue #N maps to `NNN-*`
([setup](../docs/setup.md#use-this-baseline-in-a-new-repository)). Template
upgrades never copy them ([versioning](../docs/versioning.md)).

**In Allegro,** features `001` to `008` predate the harness and constitution
Principle X (Specification Before Code): they were numbered in sequence, not
by issue, and have no `gates.md`. They keep their numbers as the record of
what was built. Allegro's issue and pull request numbers are already past 500,
so new issue-numbered features don't collide with them.
