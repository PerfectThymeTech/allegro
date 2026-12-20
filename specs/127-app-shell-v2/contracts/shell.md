# App shell contract

## Selection and configuration (FR-005, FR-013)

The release selection is legacy in this change. No URL, cookie, role, local
storage value, environment label or test setting can switch a deployed app.
Use explicit factory arguments in the isolated test host for both compile
and serve. It is not a production configuration source.

For a future authorized v2 release, define an optional `app_environment.application.shell_v2`
group in the environment variable file. Omission means no binding. Validate
the complete group before applying it; merge only into the management app.

| Source | Management setting | Authenticated response |
| --- | --- | --- |
| Uppercase `environment.name` when bound | `CALLER_ENVIRONMENT_CODE` | `environmentCode` |
| `shell_v2.environment_name` | `CALLER_ENVIRONMENT_NAME` | `environmentName` |
| `shell_v2.environment_description` | `CALLER_ENVIRONMENT_DESCRIPTION` | `environmentDescription` |
| `shell_v2.tenant_display_name` | `CALLER_TENANT_DISPLAY_NAME` | `tenantDisplayName` |

Legacy selection ignores new inputs before parsing and hashing, including
incomplete or malformed values. It must reproduce the unbound fingerprint.
Keep `int` unbound. For the v2 candidate, require the whole validated group
and include each value in the nonsecret manifest used by both review and
startup. Reject invalid proposed settings or a fingerprint mismatch before
promotion; never fall back to an unreviewed v2 identity or bypass existing
startup verification. A failed candidate must leave the prior version serving.

## Session, routing and telemetry (FR-001–005, FR-010)

- `GET /auth/session?page=<id>` remains same-origin, non-cacheable and
  authenticated. Preserve the current unauthenticated failure and all
  existing fields. In v2 add the four strings above on successful reads
  and session extension. Never include them in exported pages, login,
  unauthenticated errors, page events or URLs.
- Derive `pages` and permitted navigation from the [matrix](../spec.md#functional-requirements).
  No implicit role grants. Keep the same HTTP and socket protections on
  direct data calls. Role denial renders **Role required** without data;
  no roles renders **No access** with sign-out.
- Redirect each old bookmark once with history replacement, dropping
  identifiers, query and fragment. The sign-in link uses the canonical
  destination. `/auth/login` accepts `returnTo` only by exact match in the
  selected canonical paths, otherwise `/`. The callback uses the validated
  target, not a new client-supplied value.
- Record `ui.page_view` only for recognized IDs, preserving `login` handling
  and outcomes `login`, `shown`, `no_access`, `role_required`. No new event
  fields, retired IDs in v2, duplicate alias view or arbitrary page strings.
- After filtering pages, call each configured local provider once per profile
  with the signed-in context. Optional `badges` maps permitted IDs to
  `{text, variant, accessibleText}`. Omit absent, invalid or failed results;
  no exception details, stale values, network requests or live providers.
  Add meaning once to the link name and rail tooltip even if visually hidden.

## Interactions (FR-006–012)

Use [the shell requirements](../spec.md#functional-requirements) for layout,
titles and slot order. Render session strings as text only. The title is
neutral while loading and on sign-out. At 360 px retain the environment,
page, Menu and theme control without clipping; hide tenant and chevron first.
Use the shared theme tokens and contrast checks, not color alone.

The account menu button exposes expanded state. Enter/Space opens and
focuses a menu item, arrows navigate, Escape returns to the visible trigger.
Profile is a labelled read-only dialog; dismissal restores focus. Sign out
retains the CSRF-protected logout. Close mobile navigation on selection or
Escape, returning focus to content or the opener respectively. Never leave
focus on a hidden trigger after resizing. Keep skip, notices and expiry
actions reachable with visible focus in light and dark themes.
