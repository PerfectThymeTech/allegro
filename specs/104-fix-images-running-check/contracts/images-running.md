# `images-running` contract

The existing CLI accepts the same arguments. `run_checks` still emits one
`Check` after `revisions-healthy` even when that step failed. A failure fails
the report and the CLI exits 1; successful checks do not mask other failures.

## ARM reads

Use the caller's Azure CLI sign-in, the existing ARM endpoint and Container
Apps API version `2024-03-01`. No additional writes or registry calls.

| GET path | Use |
| --- | --- |
| `{appId}` | Compare the app template to the file and identify the newest revision for diagnostics. |
| `{appId}/revisions` | Consume `value` across all pages, without an active-only filter. Apply the [selection and health rules](../data-model.md). |
| `{appId}/revisions/{name}` | Complete missing serving details by validated name; obtain the newest reason on failure when needed. Reuse the app read, not a second template observation. |

For `nextLink`, accept only the same HTTPS ARM origin and app collection.
Compare the ARM collection path case-insensitively and use the original
collection path with the validated continuation query in `Access.arm`, accounting
for its automatic `api-version` parameter. Reject unexpected versions,
malformed, cyclic or excessive paging with a fixed failure; bound page
reads even if every continuation is different. A failed page, timeout,
throttle or invalid JSON fails that app, not the rest of the report.

## Result

`id: images-running`, `service: container-apps`, `status: pass|fail`,
`detail: string`. Examples of detail content, not a new parsing format:

```text
ca-runtime runtime--2 ghcr.io/x/runtime:v1.2.3; ca-management management--3 ghcr.io/x/management:v1.2.3
ca-runtime: expected ghcr.io/x/runtime:v1.2.3, configured ghcr.io/y/runtime:v1.2.3, template_mismatch
ca-runtime: expected ghcr.io/x/runtime:v1.2.3, runtime--1 served ghcr.io/x/runtime:v1.2.2, image_mismatch; runtime--2 ImagePullBackOff
```

- Pass: list both apps and **every** serving revision and actual full
  reference, in stable order, including identical references under different names.
- Fail: identify each failing app, expected reference when available,
  actual configured or served references found and each cause. Include
  inactive/unhealthy serving names and reported reasons, plus the newest
  reason if unhealthy even when it has zero weight. A failed diagnostic
  lookup must not erase a known mismatch. Use fixed reasons such as
  `app_unreadable`, `revisions_unreadable` or `no_serving_revision` for gaps.
- Emit only validated names, public references, fixed reasons and safe
  platform status codes. Prefer recognized reason codes to unrestricted
  `runningStateDetails`; otherwise use known states or `unknown`. Never
  include settings, secret references, raw payloads, URLs or exception text.
