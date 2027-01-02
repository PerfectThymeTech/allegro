# Contract: The summary in a conversation record

The rules of each field are in the [data model](../data-model.md).

## Runtime to console

The console asks with `Prefer: conversation-summary`, together with the existing values. List and
details then have the field:

```json
"summary": {
  "reason": "Invoice charged twice",
  "result": "The second charge will be refunded.",
  "nextStep": "The refund arrives within a week.",
  "mood": "neutral"
}
```

| Case | Answer |
| --- | --- |
| asked for, and the record has a summary | the field as above |
| asked for, and there is none | the field is missing |
| asked for, but the setting is off | the field is missing, also if the record has a summary |
| not asked for | the field is missing, also if the record has a summary |
| numbers and running conversations | never have it |

The whole contract is [version 1.6.0](conversation-records.openapi.json).

Compatibility: The contract goes from 1.5.0 to 1.6.0 (#121 took 1.4.0 and #740 took 1.5.0), and everything in it is an addition. An older console doesn't ask and gets the same answers as today. An older runtime ignores the unknown value of `Prefer`, and the page says "No summary". But it can't read a stored record that has a summary, so follow the [runbook](../../../docs/runbooks/conversation-records.md#roll-back-or-restore) before going back. The description of the contract no longer calls the records content-free.

## Exported file

Each conversation with a summary has the same field. Only editors can export, as today.

## Model to runtime

One strict answer format with `reason`, `result`, `next_step`, `open_question` and `mood`. The two
optional ones are `null` if there is nothing. Any other form is unusable, and the model isn't asked again.
