# Research

- **Decision**: leave out the `frontend` step.
  - **Rationale**: on 2026-12-30, `ci.py prepare` and then
    `ci.py test --only management-core` passed on Linux in 4:12 minutes, without
    `frontend` before them and without an installed Chromium. Every call of `ci.py`
    works in its own temporary copy, so an earlier `frontend` hands nothing over.
  - **Alternative**: keep the step as in the Ubuntu job. It would build the console and
    download a browser that no remaining test uses.
  - **Still open**: this isn't proven on Windows. The run started by hand shows it.
- **Decision**: keep the 55-minute limit.
  - **Rationale**: on Windows, the setup, preparation and checks took 10 to 13 minutes.
    To end 10 minutes before the limit, the console tests may take up to 32 minutes
    there, about 7 times as long as on Linux.
  - **Alternative**: lower it now, without a measured run.
- **Decision**: remove `ready_for_review` only from `ci.yml`.
  - **Rationale**: no job there has a condition on drafts, and pull requests opened by
    automation aren't drafts, so nothing waits for *ready* to get its CI. `SDD gates`
    and the spec-conformance review have triggers of their own.
  - **Alternative**: keep it, which repeats about 40 minutes for a tested commit.
- **Known effect**: `Harness checks` and `Dependency review` are jobs of `ci.yml` too, so
  they also no longer run again on *ready*. Their last results stay on the commit.
