# Tasks: Correct the guides that are wrong today, security pages first

**Input**: [plan.md](plan.md), [spec.md](spec.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

One task in one commit, as the maintainer asked in round 1. It covers both user stories: only texts
change, and the security pages come first in it. There is no setup, no dependency and nothing to
run in parallel.

## Phase 1: User Story 1 - A security reviewer starts from true pages (Priority: P1)

**Goal**: The security pages and the other named guides say what is true today. This also delivers
User Story 2.

**Independent Test**: The five steps of [quickstart.md](quickstart.md).

- [X] T001 [US1] Put the texts of plan.md, *New texts*, items 1 to 11, into docs/security.md, docs/runbooks/platform-security.md (rights as in data-model.md), docs/runbooks/terraform-delivery.md, docs/runbooks/scaling.md, README.md, docs/conversation-endpoints.md, docs/development-setup.md and docs/configuration-guide.md (FR-001 to FR-010).
  - Read each place in the current `main` first. If #594 has merged, keep its texts and correct only what is still wrong. Leave row 34 of docs/runbooks/scaling.md to #594 unless it was closed without that change (FR-007).
  - Check: the search in quickstart.md step 1 finds 11 lines before the change and none after it; step 3 prints nothing; `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (from `.github/copilot-instructions.md`) passes; the diagram in *Roles* shows on GitHub.
  - Log both search results with `gates.py log`.
