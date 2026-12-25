# Display data

Nothing is stored. Each health row is derived from `GET /v1/status`:

| Field | Content |
| --- | --- |
| `title` | Conversation service, Text model or Voice model |
| `detail` | Service: "Reachable" or "No answer". Text: model and host label. Voice: model and region. Not checked: "Needs the conversation service" |
| `prefix`, `instant` | Service and unreachable models: "checked" and its time. Not checked: "no check". Other models: "last call" and its time, or "no call yet" |
| `state` | One of the states below |

The first matching state wins:

| State | Condition |
| --- | --- |
| Not checked | Model only: the conversation service is unreachable |
| Unreachable | The last check got no answer |
| Last call failed | `lastCallOutcome` is `failure` |
| Idle N days | The last call is at least 72 hours before the check |
| Healthy | Everything else, including no recorded call |

The host label is the part of the host name before the first dot. The header
shows the live revision as "Live on revision R13",
"Nothing is live yet" or "Live revision can't be read", and "Loading live
revision" until the first answer. The reader returns only `revisionNumber` and
whether any community is enabled, and only to editors and testers.
