# Data Model: Let the console use the evaluation storage

No new container and no new kind of record.

## Storage selection (`evaluation` in `app_environment`)

| Field | Rule |
| --- | --- |
| `evaluation.storage_account` | As today: 3 to 24 lowercase letters or digits, different from the accounts for state and recordings |
| `evaluation.enabled` | Optional. Only the booleans `true` and `false`. Missing means `false` |

The object is accepted only for `int` in Sweden Central, as today.

## Expiry

| Container | Switched off | Switched on |
| --- | --- | --- |
| `evaluation-control`: datasets, judges, simulated callers and their versions | none | none |
| `evaluation-records`: runs, tries, answers, messages, results and the counter | none | 30 days (2,592,000 seconds) |
| `evaluation-audit`: who changed or started what | none | 30 days |
| Blob container `evaluation`: audio clips | none | none; the console deletes unused clips |

## Run counter (`evaluation-records`, ID `counter`, bucket `runs`)

| Field | Rule |
| --- | --- |
| `counter.recordType`, `counter.lastNumber` | As today |
| `counter.ttl` | New: always `-1`, so the counter never expires. A counter without it is still read |

Integrity: every start writes the counter with its mark in the same batch as the new run or try, so there is no start without it. A run number is never used twice, also after all runs have expired.

Transition: nothing stored has to be changed before switching on. No environment has a counter, because none could store one. A counter without the mark gets it with the next start. Switching off leaves every record in place and stops the expiry. Switching on again deletes what is older than 30 days. A console from before this change can't start runs once the mark is there.
