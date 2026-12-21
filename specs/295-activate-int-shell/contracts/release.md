# Management release contract

## Selection and review (FR-001–002)

- `app_environment.application.management_shell` is optional: omit or use
  `legacy` for no selector binding; only `v2` emits `CALLER_MANAGEMENT_SHELL=v2`
  on management. Validate exact values in the environment checker and Terraform.
  Require `environment.name == "int"` and complete `application.shell_v2` for v2.
  No change to checked-in environment values. No shell settings on the runtime app.
- Preserve the [four display bindings](../../../docs/environments.md#console-v2-display-settings).
  Check `INT` at live selection too. Keep `--shell-v2 --settings FILE` as the
  explicit offline review path. The complete display in the v2 manifest already
  distinguishes it from legacy. Never infer selection from a fingerprint or
  labels. Use the same reviewed fingerprint verification before opening clients.
  Compare the deployed selector and display values in `settings-complete`.

## Export and startup (FR-001, FR-003–005)

Build each registry from a clean workspace. Keep each export's build files,
`routes.json` and `reflex.json` together, with a private manifest identifying
the registry and its file inventory and digests. Never bake in deployment data.
Validate actual generated routes against the intended registry at build time.

At startup resolve the frozen choice using the same policy as the live factory.
Verify the selected manifest, file set and contents before rewriting origins.
Expose a fresh, complete selected tree at `.web`, never overlay exports or
mount their parent. Preserve HTTP/socket rewriting and compressed siblings.
Check the active identity against the factory selection before readiness.
Send that registry through live composition, session, return paths and page
registration. Keep the local default and isolated test host separate.

Reject missing, corrupt or mixed exports, invalid selection, invalid v2 display
or review mismatch with fixed, value-free errors. No fallback or partial service.
Neither signed-in nor anonymous requests may fetch inactive HTML, assets or
metadata. An active alias such as `/settings` → `/channels` is not legacy content.
Keep [the approved shell contract](../../127-app-shell-v2/contracts/shell.md)
for roles, bookmarks, privacy, keyboard behavior and layout.

## Handoff

For FR-006–007, before merging the PR owner links an open activation issue to #295 and the
PR with owners, target, candidate revision and these remaining checks:

1. Environment owner: supply the reviewed nonsecret tenant name and full group,
   review all four derived/bound values and the selector, verify image digest,
   settings and matching v2 review, save the previous combination and explicitly
   authorize the exact `int` audience and rollout through existing controls.
2. Shell owner: verify the intended revision actually serves, check deployed
   settings and run [SC-003](../spec.md#measurable-outcomes). Record the revision,
   results and redacted visuals. Keep open until verified; log polish separately.
3. On failure stop promotion or restore the previous image, selection, settings
   and fingerprint together. Verify serving revision, sign-in and routing again.
