# Image check observations

All data is local to one environment check. No schema or stored state changes.

| Input | Fields and invariants |
| --- | --- |
| Expected pin | `files.app_environment.container_apps[key].image`: `repository` and exactly one non-null `tag` or `digest`. Join with `:` or `@` respectively. Reject missing or ambiguous inputs; do not fall back to `manifest.container_apps[key].image`. |
| App | Join both `runtime` and `management` to the manifest's `name` and ARM `id`. Missing entries must not produce a partial or vacuous pass. Read `properties.template.containers[0].image` and `properties.latestRevisionName`. |
| Revision | Keyed by app and revision `name`. Read `properties.trafficWeight` as an integer percentage (not a boolean). Zero is non-serving; positive is serving even if inactive. Missing or invalid traffic evidence is not zero. |
| Serving state | Require one application container with an image, `active` strictly true, `healthState` equal to `Healthy` and `runningState` one of `Running`, `RunningAtMaxScale`, `Processing` or absent/null, matching `revision_state`. Use `runningStateDetails` when safe, else the reported health/running states. |
| Rollout | `Context` holds one monotonic deadline reset on entry to `revisions_healthy`: start plus `wait_seconds` (default 300). An isolated `images_running` call without a prior deadline makes one observation, not a new wait window. |

For either template, split the image at the first `/`. Fold only the registry
host's case. Keep port, path, separator and version exact. A repository prefix,
different path case, or extra `@digest` on a tag is not a match.

When a named revision read completes a partial serving row, an inactive or
unhealthy state in either response prevents a pass for that observation. If
both responses report different full image references, report both and fail
with `revisions_unreadable` without retrying that app.

## One decision per app

Evaluate all recipients in each observation. Keep all applicable reasons;
an immediate failure takes precedence over retry for the same app.

| Observation | Action |
| --- | --- |
| Input, app, collection or required revision data unreadable | Fail with a fixed reason; never skip or use a partial list. |
| Template mismatch, no recipients, or inactive/unhealthy recipient on the expected image | Fail without sleeping. |
| Correct template but any recipient on another image, no immediate failure | Retry that app while time remains. On expiry fail with the last observed references and reasons, including activity/health failures. |
| Correct template and all recipients active, healthy and matching | Pass with each served reference. A non-serving newest revision is not a substitute for, or a veto on, these recipients. |

Observe both apps before sleeping. Remove terminal apps from the pending set.
Between rounds sleep `min(10, remaining)` seconds only if positive, using
the injected clock after reads. When sleep reaches the deadline, take one
final observation. If a read crossed the deadline, decide from it; never
retry it. If `revisions-healthy` failed or exhausted the window, make one
image observation per app without waiting. An observation includes any pages
and detail lookups needed to decide, not a separate rollout wait for each GET.
