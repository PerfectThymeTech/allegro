# Contract: origin in the text start permit

The management app signs the start permit and the runtime verifies it.

| Field | Value | Present | Meaning |
| --- | --- | --- | --- |
| `origin` | `quality_run`, the only one | Only in text permits of an evaluation run | The runtime records the conversation with this origin |

- Without the field the origin is `console_test`. The app leaves it out completely and never sends `null`.
- The runtime refuses a permit with another value, with `null`, or with the field in a voice permit,
  like every other invalid permit.
- The field gives no rights. It changes no limit, no agent and no access to a conversation.
- `actorId` is `evaluation-1`, `evaluation-2` or `evaluation-3`. For the runtime it's a caller like
  any other.

Compatibility: permits without the field stay byte for byte the same, so either app can be deployed first while runs are off. An older runtime refuses a permit with the field, so the runtime must be deployed before runs are switched on. If the runtime is rolled back later, runs are switched off first; otherwise their items fail as `refused`.
