# Data model: The dependency check blocks only from HIGH

Nothing is stored. A finding exists only while the check runs and in its output.

## Finding

| Field | Values | Rule |
| --- | --- | --- |
| `Finding.package`, `Finding.version` | text | as today |
| `Finding.id` | `GHSA-…`, `PYSEC-…` or `CVE-…` | as today; any other ID fails the check |
| `Finding.fix_versions` | list, Python only | as today |
| `Finding.severity` | `LOW`, `MODERATE`, `HIGH`, `CRITICAL`, `UNKNOWN` | new; see below |

| `Finding.severity` | When | Result |
| --- | --- | --- |
| `LOW`, `MODERATE` | the record has this rating | reported, passes |
| `HIGH`, `CRITICAL` | the record has this rating | reported, fails |
| highest rating of the GitHub records | a `PYSEC` or `CVE` record has no rating, and every GitHub record it names has one | as that rating |
| `UNKNOWN` | no rating, another value, or a failed look-up | reported, fails |

## Result

`vulnerabilities` still counts every finding. `approved_mirror_gaps` goes, and the result is
always `dependency_audits_passed`.
