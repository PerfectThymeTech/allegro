# Application live mode

How the two applications start in a deployed environment. In local mode (`CALLER_MODE` unset or `local`) both
apps behave as before: health and status only, no other setting, no credential. In live mode the deployment
gives each container a fixed set of settings and the app refuses to start unless all of them are valid.

## Status

| Part | Status |
|------|--------|
| Settings contract | Delivered: [application settings](../../specs/004-int-environment-setup/contracts/application-settings.md) |
| Settings validation with fixed reason codes in both apps | Delivered and tested |
| Terraform gives each app exactly the contract's settings | Delivered; a test compares the names in the contract, the deployment and the applications |
| Live composition of both apps (managed identity and data store clients, reviewed runtime options, workload and sign-in identity, permit keys, management fingerprint authority) | Delivered and tested with fake clients; running on `int` since 2026-11-11, where the environment check's functional journey passed (run 43006092060, see [the acceptance record](../acceptance/int-environment.md)) |
| Frontend address at start (the exported frontend follows `CALLER_PUBLIC_ORIGIN` or `API_URL`) | Delivered; container test in `code/tools/tests/test_management_image.py` |

## The settings

The runtime reads the `CALLER_*` names and `AZURE_CLIENT_ID` listed under *Runtime* in the contract. The
management app reads those under *Management*. Both freeze their settings at start and never echo a value in
an error. Two management settings are secrets, `CALLER_ENTRA_CLIENT_SECRET` and `CALLER_SIGNING_KEY_PEM`; the <!-- pragma: allowlist secret -->
deployment gives them only as Key Vault references that the platform resolves with the app's identity, never as
plain values.

Most values are derived by the deployment so that nothing is copied by hand: the app origins from the app names
and the environment's default domain, the data store and model endpoints from the module outputs, the public
permit key from the generated key pair, and the roles from `app_environment.identity.roles`.

## Reviewed composition

A live start also needs `CALLER_REVIEW_REFERENCE`, the recorded approval reference of the live composition. An
empty value stops the start with `review_missing`. The management app additionally reads
`CALLER_REVIEWED_FINGERPRINT`, the fingerprint of the nonsecret settings that were reviewed; a different
computed fingerprint stops the start with `fingerprint_mismatch`. Review and record both in
`app_environment.application` before an apply.

### Compute the management fingerprint

The fingerprint covers the selected management composition. Legacy ignores display settings;
v2 includes all four. The selector is not a substitute for the explicit v2 review flag below.
The hash excludes the review reference, the reviewed fingerprint, the two app origins and related settings
(`CALLER_MANAGEMENT_ORIGIN`, `CALLER_PUBLIC_ORIGIN`, `CALLER_RUNTIME_ENDPOINT`, `CALLER_RUNTIME_AUDIENCE`,
`CALLER_PERMIT_ISSUER`, `CALLER_PERMIT_AUDIENCE`) and the management identity's `AZURE_CLIENT_ID`. Those are covered
through the names that fix them. Secrets never enter it. Prepare a private JSON file outside
the checkout mapping the planned nonsecret management environment names to string values.
Include `AZURE_CLIENT_ID` and the origins even though they are validated but not hashed.
Use `workload_identity_client_ids.runtime` for `CALLER_RUNTIME_CLIENT_ID`, not the app
registration used for `CALLER_RUNTIME_AUDIENCE`. From the repository root, with
`$settingsFile` set to the absolute file path, run this for **legacy**:

```powershell
uv run --directory code/management --locked python -m management_app.fingerprint --settings "$settingsFile"
```

On success, record the 64-character value as `app_environment.application.reviewed_fingerprint`.
On failure, the tool prints one reason code and exits 2; stop and correct the input.
Without `--settings` it reads the environment.

Two more checks run at start. `CALLER_PUBLIC_ORIGIN` must equal `CALLER_MANAGEMENT_ORIGIN` (the browser reaches the
management app on its own origin, and the image points the frontend there at start), and the runtime's identity
(`CALLER_RUNTIME_CLIENT_ID`) is the only application the management app accepts on the runtime-configuration
endpoint.

## Console v2 preview in int

**Status.** `int` selects Console v2 and notifications in its configuration since 2026-12-28. The
maintainer decided this for tests with made-up data, although the independent reviews in
[#297](https://github.com/PerfectThymeTech/allegro/issues/297) and
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) are still open. Their findings are
fixed before other people get access. The change takes effect with the next deployment, which also
updates the runtime image and adds the
[notifications container and its role](platform.md#notifications-of-the-console).

**Before merge — PR owner.** Keep [rollout and verification #297](https://github.com/PerfectThymeTech/allegro/issues/297)
linked to [#295](https://github.com/PerfectThymeTech/allegro/issues/295) and
[PR #296](https://github.com/PerfectThymeTech/allegro/pull/296). Record the implementation
revision and named environment and shell owners there. Require Project checks, security
scans and independent code and spec-conformance reviews. A merge to `main` triggers
[image publication](image-publishing.md#the-workflow), not activation. Before merge,
verify trusted source and artifact integrity, pre-push scans, unused immutable tags,
exclusive writers and no incident or operational hold. The tag check and push are
[not atomic](image-publishing.md#tags-and-immutability). Block merge if any control is unverified.

### Before activation — int environment owner

1. Save the working management image reference and digest, serving revision, configuration
   revision, selector (including omission), settings, review reference and fingerprint
   together. Verify the candidate digest against the published source revision. One
   management image must contain all three exports and serve only the selected frontend
   and matching server routes. Leave the runtime image and access grants unchanged.
2. For a separate `int` change, set `app_environment.application.management_shell` to
   `v2` and supply the complete [shell_v2 group](../environments.md#console-v2-display-settings).
   Review `CALLER_ENVIRONMENT_CODE` (`INT` from `environment.name`), `CALLER_ENVIRONMENT_NAME`,
   `CALLER_ENVIRONMENT_DESCRIPTION` and `CALLER_TENANT_DISPLAY_NAME` against the plan.
   Supply the approved nonsecret tenant name; never infer it from an ID, domain or sample.
3. Include all four values in the [management review file](#compute-the-management-fingerprint).
   Run the candidate revision's tool offline. The flag selects the review, not the deployment:

   ```powershell
   uv run --directory code/management --locked python -m management_app.fingerprint --shell-v2 --settings "$settingsFile"
   ```

4. Record `reviewed_fingerprint` and `review_reference` in `app_environment.application`. Validate the
   environment files and review the protected `terraform-app-environment` plan against
   the exact image, configuration revision, management-only selector and display values.
   Never pair a v2 fingerprint with a legacy image or registry. Stop on missing evidence,
   drift or unrelated changes. Obtain explicit authorization for that release and `int`
   audience before approving the rollout through the existing deployment controls.
   Link the reviewed image digest, configuration revision and authorization in #297.

### After authorized rollout — shell owner

1. Require `settings-complete`, `revisions-healthy` and [images-running](image-publishing.md#verify-the-deployment).
   Compare **every traffic-serving management revision** with the intended revision,
   image digest, selector, display settings and review. A healthy latest revision or
   matching image alone is insufficient: the same image can serve either shell.
2. Sign in with existing authorized roles. Check the [six destinations and bookmarks](../management-frontend.md#console-v2-candidate)
   against permitted navigation. Verify `/settings` redirects once to `/channels` and
   a tester without editor access sees **Role required** without settings data. Open
   read-only **Profile**. Check sign-out and session expiry separately: both clear the
   display context and require sign-in again. Check that labels stay out of public
   HTML, login, URLs and telemetry.
3. Repeat in light and dark themes on the desktop sidebar (1440 px), icon rail (1024 px)
   and mobile **Menu** (360 px). Check keyboard access, visible focus, focus on content
   after navigation and focus return on Escape. Keep `INT` and the current page visible;
   the tenant hides first.
4. Record the serving revision, pass/fail per check and redacted visuals in
   [#297](https://github.com/PerfectThymeTech/allegro/issues/297). Omit identities, raw
   settings and session data. Keep the issue open until verified; synthetic evidence
   is not live proof. Track minor polish separately.

**On failure**, stop promotion and keep the working release serving. If traffic moved,
use the [protected rollback](image-publishing.md#roll-back) to restore the saved
frontend/server image, selector, settings, review reference and fingerprint together.
Recheck serving revisions and settings, sign-in, permitted and denied routes and bookmarks
(`/settings` stays `/settings` on legacy). Record the rollback result before retrying.

## Reason codes

A refused start reports exactly one code and no value.

| Code | Meaning | What to check |
|------|---------|---------------|
| `settings_missing` | A required setting is absent or empty | The container's settings against the contract; the Terraform plan for the app |
| `settings_invalid` | A setting has the wrong format or range | The named category: origins are HTTPS origins, GUIDs are GUIDs, the live region is one of `canadacentral`, `centralus`, `eastus2`, `swedencentral`, live sessions are 5 to 10000, clock skew is 0 or 1 |
| `review_missing` | `CALLER_REVIEW_REFERENCE` is empty | Record the approval reference in `app_environment.application.review_reference` |
| `fingerprint_mismatch` | The management fingerprint differs from the reviewed one | Review the changed nonsecret settings and record the new fingerprint |
| `identity_unavailable` | The managed identity cannot produce a credential | The identity is attached to the app and `AZURE_CLIENT_ID` is its client ID |
| `store_unavailable` | The data store cannot be reached or refuses the identity | The private endpoint is approved and the identity holds its container roles |
| `key_invalid` | The permit signing key or a verification key is unusable | The private key secret in the vault and the public key setting match one generated pair |

The environment check reports the start reason code of a failed revision next to the failing app.

## Change a setting

Settings change only through the environment files: edit `<env>.tfvars.json`, validate, run the
`terraform-app-environment` plan, review it and approve the apply. A changed setting starts a new revision. Do
not edit a container's settings in the portal; the next apply would revert it.
