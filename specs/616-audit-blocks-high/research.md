# Research: The dependency check blocks only from HIGH

Tried on 2026-12-30 in a scratch copy outside the repository. The tests used made-up
advisories; the ratings below came from OSV.

## Trial of the design

| Case | Current script | Planned script |
| --- | --- | --- |
| LOW and MODERATE findings, 5 cases | fail with `frontend_vulnerabilities_detected` or `python_audit_incomplete_or_vulnerable` | pass, all IDs in the output |
| HIGH, CRITICAL, unrated, failed look-up, other record, mixed, 11 cases | fail | fail, all IDs in the output |
| OSV answer with a further page | passes | fails |
| Real frontend lock, 315 packages | not run | passes, lists both `minimatch` findings as MODERATE |
| Links in the changed pages | not run | valid |

**Ratings at OSV**: both `minimatch` advisories (GHSA-g3hv-75wg-m249 and
GHSA-c859-jr93-m5j4) are MODERATE. GHSA-2rq8-3rm6-2w8f is HIGH. An ID that doesn't
exist gives unknown.

**Real Python findings**: old versions of `virtualenv`, `filelock`, `idna`, `jinja2` and
`requests` have 65 different findings. `pip-audit` reports 21 by their `PYSEC` ID and 44 by
their `CVE` ID. None of these records has a rating. Each names one GitHub record, and all of
those are rated: 30 LOW, 31 MODERATE and 4 HIGH.

The real audit of `code/tools` passes with 68 packages and no finding.

**Not covered**: the real audits of `code/backend` and `code/management`, the image scan and
a run after 1 January. CI runs the audits and the scan on the pull request. For the date, the
planned script no longer reads the time.

## Decisions

**D1: The rating comes from OSV only.** OSV also has the GitHub records, so one service
answers both look-ups.
Rejected: the GitHub API, which would be a second service with its own limits.

**D2: A failed look-up counts as unknown and blocks.** Decided in the
[answer](https://github.com/PerfectThymeTech/allegro/pull/625#issuecomment-8218815634).
Among several GitHub records, one failed look-up is enough, because that record could be
the HIGH one. The effect: if OSV is down while there are findings, CI fails. The frontend
audit already depends on OSV today.

**D3: `PYSEC` and `CVE` records use the rating of their GitHub records.** The numbers above
show why both need it. A GitHub record without a rating stays unknown. Frontend findings
come from OSV under their GitHub ID, so the rule doesn't affect them.

**D4: No longer period for the exceptions.** The issue names 60 days as the alternative and
decides against it. CI would fail again later.

**D5: No rating from a CVSS score.** It would add a calculation that can differ from
GitHub's rating, which Dependency Review uses.
