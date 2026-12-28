# Contract: Drafts in the live console

## Setting

| Name | Values | Effect |
| --- | --- | --- |
| `CALLER_DRAFT_STORAGE` | missing | No drafts, as today. Same reviewed fingerprint |
| | `enabled` | Drafts in the v2 console. The fingerprint changes and needs a review |
| | anything else, also empty | The console doesn't start: `settings_invalid` |

Without the v2 console the setting has no effect, like `CALLER_NOTIFICATION_STORAGE`. With
`CALLER_DRAFT_APPROVAL` or `CALLER_QUALITY_GATE` the console still refuses to start.

Removing the setting also stops the recovery of audit records. The runbook says what to check before.

Terraform: `app_environment.data_store.drafts_enabled`, optional, `false` by default. `true` sets the value above
for the management app only. No resource or role depends on it.

## Requests

The existing private requests below `/draft/v1` are served as in the test host, with the same fields, codes and
limits. Without the setting they don't exist. The rule for requests from outside stays: changes to
these paths are refused before they reach the app. Reads reach it and need the editor's session, the exact
origin and HTTPS.

| Who | May |
| --- | --- |
| Editor | read, save, discard, test, check and publish the own draft; read colleagues' open drafts |
| Tester, or no session | nothing below `/draft/v1` |
| Runtime | read the frozen copy that its permit names, on the existing route |

| Case | Answer |
| --- | --- |
| Draft or live version changed, or the draft expired | The existing conflict; nothing is stored |
| Store can't be reached or takes too long | The existing "unavailable"; nothing is half done |
| Overlaps can't be read in 1 second | The review without the hint (`overlapUnavailable`) |

Compatibility: only additions. Requests, texts and stored versions of today don't change. The direct update request and the default prompts command keep working and end no draft. An older console ignores the setting and the draft items.
