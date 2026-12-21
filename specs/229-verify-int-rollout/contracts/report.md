# Offline report contract

`rollout_report.py --case NAME` accepts one built-in synthetic case. No paths,
URLs, commands, targets or pin overrides. Missing, unknown or extra input:
exit 2 with fixed usage on stderr, never echo an argument. A recognized case
prints Markdown to stdout. Exit 0 only for a complete, bound match on both
checks for both apps with no later failure. Otherwise exit 1. Invalid bindings
or unsafe required fields must not yield a success or misattribute observations.

## Reading order

1. **Synthetic outcome**, any later failures, candidate commit, run/attempt,
   UTC observation time. A later failure overrides an image match in the
   headline and exit status, not in the individual comparisons.
2. One table grouped by runtime then management. One row per recipient, even
   for identical images. Show app-level failures without rows separately,
   with the expected pin and `unavailable` for missing evidence.

   | App | Revision | Expected image | Serving image | Traffic | Active | Health |
   | --- | --- | --- | --- | --- | --- | --- |
   | runtime | R1 | `ghcr.io/perfectthymetech/allegro/runtime:v2` | `ghcr.io/perfectthymetech/allegro/runtime:v1` | 1% | yes | healthy |

   The row is illustrative, not a complete observation. Use deterministic local
   labels, never Azure names. Never put the template image in the serving column.
3. **History** by app: `unknown` if absent or incomplete; only explicit observed
   zeros count as zero. **Skipped probes**: functional and private checks `not run`.
4. **Reason codes**, associated with app/label where known, then **next steps**.
   Use fixed text, not a command or raw diagnostic. Examples:

   | Code | Next step |
   | --- | --- |
   | `binding_invalid` | Compare the reviewed candidate, run, attempt and timestamps. |
   | `image_mismatch` | Compare the full pin and the affected traffic share. |
   | `pull_failed` | Check the simulated pull failure against the pin. |
   | `incomplete` / `denied` | Check page completeness or the simulated read outcome. |
   | `invalid_evidence` / `unhealthy` / `inactive` | Inspect the synthetic revision state and conflicting fields. |
   | `later_failure` | Investigate the later check; the rollout report cannot clear it. |

Only emit fixed labels, validated case metadata, permitted state values,
numeric shares and complete public references from the synthetic case's approved
image set. Withhold other values, including private or malformed images. No raw
input, settings, private plans, environment IDs, credentials, caller content, exception
text or unsafe markup in any output, including logs. A citation identifies the
synthetic case, candidate, run/attempt and time, never a live verification.
