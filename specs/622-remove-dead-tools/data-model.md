# Data model: Remove the dead tools

No stored data, setting, permission or deployed resource changes. Two structures inside the tools do:

## Recording in `check_environment.py`

| Part | Change |
| --- | --- |
| `LatestHealth`, `RecipientEvidence`, `ImageEvidence`, `RolloutCapture` | Deleted; only `rollout_report.py` reads them |
| `Context.capture` | Deleted; the command line never sets it |
| `RevisionSnapshot.zero_weight_count` | Deleted; only the recording reads it |
| Parameter `evidence` of `revision_state` and `observe_recipient` | Deleted |
| `Check`, the results and the exit codes | Unchanged |

## Note of the docs check

One JSON line on standard output for each link in a spec that lost its target:

| Field | Value |
| --- | --- |
| `event` | `spec_link_target_gone` |
| `document` | Path of the spec document, relative to the repository |
| `link` | The link as it is written in the document |

The note doesn't change the exit code. Every other broken link still raises `invalid_local_document_link`
or `invalid_local_document_fragment` and stops the check.
