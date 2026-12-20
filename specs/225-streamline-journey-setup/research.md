# Evidence for #225

**Decision:** Let the existing locked command prepare its own environments.
The [historical job](https://github.com/PerfectThymeTech/allegro/actions/runs/49609665041/job/152775166752)
reported one test. Use the current suite, not that run, as the coverage baseline.

## Call trace at `4855144`

- `.github/workflows/ci.yml:332–355` sets up Node and calls `ci.py prepare`.
  In CI, `code/tools/scripts/ci.py:766–785` syncs backend and management
  including dev groups, tools and e2e, then calls `verify_terraform.py prepare`.
  That helper initializes roots and modules (`verify_terraform.py:105–148`).
- The next step's `uv run --project code/tools --locked` already prepares
  tools. `ci.py:1080–1092` runs `uv run --directory code/e2e --locked python
  -m pytest -q --tb=short`. `code/e2e/pyproject.toml` supplies both apps from
  local paths. No test filter, infrastructure operation or separate app
  environment is needed. `code/e2e/tests/conftest.py` disables compilation
  and fails on frontend package installation.
- `ci.py:274–278,1099–1105` raises on subprocess failure. The job feeds
  the unchanged [aggregate check](contracts/journey.md).

## Feasibility check, 2026-12-18

In a disposable export of `4855144` without existing environments or
infrastructure files, the unchanged command created only tools and e2e
environments. With cached packages offline and no frontend preparation,
all six cases passed. Removing the journey lock and then supplying a
malformed lock each gave outer exit 1, even with warm environments.
A deliberate reply mismatch in the disposable test gave one failure, five
passes and outer exit 1. Restoring it gave six passes; both locks matched
the checkout byte for byte. This is local evidence, not a cold-download
benchmark or a substitute for CI on the final revision.

**Alternatives rejected:** A separate sync or new preparation mode duplicates
locked setup. Direct pytest would bypass the shared launcher. Reusing source
checks or changing audit order is unnecessary for this job.
