# Data model: Let a judge that uses a model block a release

No stored field or format changes. One rule for the existing fields changes:

| Judge | `gate: true`, before | `gate: true`, now |
| --- | --- | --- |
| Uses a model | Refused as `unchecked` | Stored |
| Rule without a model | Stored | Stored |

`gateThreshold` keeps its range of 80 to 100. "Not checked against people" isn't
stored: it follows from the type and the gate until #157.
