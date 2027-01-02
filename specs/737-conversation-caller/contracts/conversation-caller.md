# Contract: The caller of a conversation

The rules of each field are in the [data model](../data-model.md).

## Ticket request, browser to console

```json
"caller": { "name": "Anna", "level": "confirmed" }
```

The field is optional and belongs only to a test in Test Lab. The browser sends the name and the
level, never a reference or a source: an extra field is refused.

| Request | Answer |
| --- | --- |
| no `caller` | as today, and the signed start is as today |
| `caller` with a valid name and level | 201, and the signed start has `knownCaller` |
| `null`, no name, no level, an unknown level, an extra field, or a name against the rules | 422, and nothing starts |
| the same request again, with the same caller | the same ticket, as today |
| the same request again, with another caller | 409, as for another revision today |

## Signed start, console to runtime

```json
"knownCaller": {
  "reference": "<64 characters, 0-9 and a-f>",
  "level": "confirmed",
  "source": "test",
  "testName": "Anna"
}
```

| Claim | Runtime |
| --- | --- |
| not there | as today, no caller |
| valid | the conversation has this caller |
| changed after signing | refused by the signature, as with each other claim |
| unknown level, a source other than `test`, a part missing or added, `null` | refused |
| in the start of a simulated caller or a quality run (`origin`) | refused |
| in a later message of a text conversation | no effect, the stored caller counts |

## Stored conversation reads, runtime to console

The complete schema is [conversation-records.openapi.json](conversation-records.openapi.json), the
next version after the one of #121. If another feature takes 1.5.0 first, this one takes the next
free number, with the same content.

| Request | Answer |
| --- | --- |
| detail with `Prefer: test-caller` | `testCaller` if the test had a caller |
| detail without the preference | as today |
| list, with or without the preference | never `testCaller`, so the export can't have it |

Compatibility: Every new field is optional and left out when there is no caller. An older runtime refuses a start with `knownCaller`, so it gets one only when a tester chose a caller, and the runtime is rolled out first. An older runtime ignores the unknown preference. An older console never asks for `testCaller` and so never gets a field that it refuses.
