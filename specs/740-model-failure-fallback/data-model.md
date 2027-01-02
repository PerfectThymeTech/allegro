# Data model: A conversation goes on when a model fails

No new container, document or field in the store. Two existing values can change, and the rest is in
memory or in messages.

## Stored

### ResourceProgress (`code/backend/src/caller_runtime/domain/conversation.py`)

The state of the voice starts of a call. Its fields stay as they are.

| Field | Rule | Change |
| --- | --- | --- |
| `ResourceProgress.attempted` | 0 or more, never less than `settled` | Can be 3 for a voice |
| `ResourceProgress.settled` | 0 or more | Can be 2 before the third attempt |
| `ResourceProgress.settlement_ref` | required if all attempts are settled | Names the attempt that failed last |
| `ResourceProgress.attempt` | the open or last attempt | Its `binding_hash` names the other model for the third attempt |

Integrity: One write settles the failed attempt as unconfirmed and records the next one. The store accepts it for the repeated start as today, and after that only if the new attempt has another `binding_hash`, so the same model never gets a third start. The store doesn't count to three; the adapter does, because it has only one other model.

### RecordSummary (`code/backend/src/caller_runtime/domain/records.py`)

| Field | Rule | Change |
| --- | --- | --- |
| `RecordSummary.end_reason` | one of the fixed reasons, only after the end | New value `service_unavailable` |
| `RecordSummary.outcome` | follows from the facts and the reason | `error` for the new reason |

Transition: No migration. The new version reads every stored call and record. The version before reads a call with three attempts, but not a record with the new reason: its list of conversations then shows an error until the record expires. So a rollback keeps the one new value in `records.py`, in the records contract and in the management's `record_client.py`.

## In memory

### ModelHealth (`code/backend/src/caller_runtime/services/model_health.py`)

One count for each of the four models: main text, fast text, voice, other voice.

| Event | Effect |
| --- | --- |
| Success | The count starts again, and the model is no longer broken |
| Third failure in a row within 60 seconds | The model is broken for 60 seconds; one log entry and one alarm |
| The 60 seconds are over | The next conversation that wants this model tries it first; the others avoid it for another 60 seconds or until it works |
| Failure of a broken model | The 60 seconds start again, without a new alarm |

A restart forgets everything.

### Requests without an answer

A conversation counts its requests in a row that no model answered. An answer sets the count to 0,
and 2 end the conversation. For text, the runtime keeps this count for at most 1000 conversations.
