# Contract: Quality result before publishing

States and stored forms are in [data-model.md](../data-model.md).

## Publishing where the gate is required

| Newest run for the draft | Answer | Code | What the page says |
| --- | --- | --- | --- |
| passed on this content | published | | |
| failed | refused | `quality_failed` | The draft fails the gate |
| on other content | refused | `quality_outdated` | The draft has changed since its run |
| none, cancelled or stopped | refused | `quality_not_run` | The draft is not run |
| goes on or misses scores | refused | `quality_pending` | The run isn't finished |
| no judge that can block | refused | `quality_no_verdict` | The run has no verdict |
| something of it is missing | refused | `quality_damaged` | The result can't be read. Run all again |
| can't be read now | refused | `quality_unavailable` | The result can't be read. Try again |
| publish without a draft | refused | `quality_needs_draft` | Save the change as a draft and run it |
| first configuration of an environment | created | | |

- The refusal has the form and status of `approval_required` today: a rejected configuration with one issue,
  rule `quality_gate`. Nothing is stored except the usual audit record of a refused publish.
- If an approval is required too, each unmet condition adds its own issue.
- Role, session, version of the draft, conflicts and confirmations are checked first, as today.
- Without the setting, no result is read for a publish.

## Result of the own draft: `GET /draft/v1/review`

With the evaluation setting the answer has one more field, `quality`:

| Field | Value |
| --- | --- |
| `state` | a state of the data model, or `unavailable` |
| `passed`, `total` | conversations, only for `passed`, `failed` and `no_verdict` |
| `reason` | fixed code of a stop, or absent |
| `required` | whether this environment requires the gate |

A result that can't be read never makes this answer fail. The answer is only ever about the person's own
draft, as today. `GET /draft/v1/drafts` and the answer about one draft stay as they are.

## Who sees what

| | Owner of the draft, editor | Other editor | Tester | No role |
| --- | --- | --- | --- | --- |
| Result of a draft on Releases, Datasets, Overview | yes | nothing | nothing | refused |
| Result of the live version on Datasets, Overview | yes | yes | yes | refused |
| Notification of a run | who started it | nothing | nothing | refused |
| Publish | as today, plus the gate | as today, plus the gate | refused | refused |

## Setting

`CALLER_QUALITY_GATE` is absent or `required`; anything else is `settings_invalid`. The start is refused with
`quality_gate_needs_evaluation` without `CALLER_EVALUATION_STORAGE` and with `quality_gate_needs_drafts`
while drafts are off. The command for the default prompts reads the same setting.

Compatibility: without the two settings every request, answer and publish keeps its form of today. The field `quality` and the codes are additions, and an older page ignores them. The runtime isn't involved.
