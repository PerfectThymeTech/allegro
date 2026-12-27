# Import file

A UTF-8 text file, normally `.jsonl`, with one case per line. This is also the template:

```json
{"name": "Lost card", "scenario": "cards", "channel": "text", "turns": ["I lost my card."], "expectedOutcome": "The card is blocked."}
{"name": "New address", "scenario": "address", "channel": "both", "turns": ["I moved.", "The street is Example Road 1."], "expectedOutcome": "The address is changed."}
```

| Field | Required | Value |
| --- | --- | --- |
| `name` | Yes | At most 128 characters, unique in the file and the dataset |
| `scenario` | Yes | At most 200 characters |
| `channel` | Yes | `voice`, `text` or `both` |
| `turns` | Yes | 1 to 50 texts of at most 4,096 bytes each |
| `expectedOutcome` | Yes | At most 1,000 characters |
| `expectedAgent` | No | The name of an agent, or `null` |

- At most 1 MB (1,000,000 bytes) and 200 cases per file. A dataset version has the same limits.
- Empty lines are skipped. Windows line endings and a byte order mark are accepted.
- Unknown and repeated fields are problems.
- Names are the same if they differ only in upper and lower case or in outer spaces.
- Made-up data only.

Compatibility: The fields are those of the case format of
[#119](../../119-evaluation-foundation/spec.md#key-entities), checked by the same code. If that
format gains an optional field, older files stay valid. No API changes.
