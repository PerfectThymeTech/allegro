# Design decisions for #127

## R1 — Select one shell per build, not per request (FR-001, FR-013)

**Evidence.** `code/management/Dockerfile` exports one frontend before deployment.
`management_app/start.py` rewrites the origin, not the route table.
`management_app/management_app.py` registers pages and their load handlers in
`create_app` and uses `export_editor` for the build. `tests/editor_app.py`
compiles and serves its own app using the same fixture inputs.

**Decision.** Use one immutable release selection, legacy in this revision,
shared by export and server construction. Exercise the v2 selection explicitly
in isolated app factories, including the owned browser host. Require reviewed
settings in addition to a matching v2 release for live use. Leave selection,
image promotion, label binding and rollout to the separate activation change.

**Alternatives.** A runtime-only switch would leave static aliases and titles
out of sync with the server. Shipping two frontends or exposing a preview URL
adds a second delivery path and could expose v2 while inactive.

## R2 — Keep authorization and event names aligned (FR-001–004)

**Evidence.** `security.py` owns exact return paths, roles, the tester exception
and session outcomes. `observability.py` independently restricts `ui.page_view`
values. `components/frame.py` builds sign-in targets; `pages/dashboard.py`
also uses page IDs for descriptions and links. Registration imports state
before forking the Reflex context.

**Decision.** Make a dependency-light registry the source for projections of
both versions. Keep rendering bindings lazy so security and logging never
import page state. Use the selected projection at every boundary; preserve
the existing guarded data operations even for direct calls.

**Alternatives.** A union return allowlist would accept retired routes.
Navigation filtering alone would not protect the underlying operations.

## R3 — Bind labels as a unit (FR-005, FR-013)

**Evidence.** `app_environment/container_apps.tf` already conditionally merges
recording settings. `management_app/live.py` omits absent values from
`reviewed_fingerprint`; `fingerprint.py` and startup use the same computation.
`tests/contract/test_entrypoint.py` pins the unbound hash. The integration
file has an ID, not a display name. [Q2](spec.md#clarifications) leaves it unset.

**Decision.** Use an optional management-only group of reviewed nonsecrets.
Omit the group entirely when inactive. Validate a proposed binding before
activation and test every label independently against the fingerprint.

**Alternatives.** Empty defaults would change the reviewed manifest.
Inferring the organization from an ID, user or sample could misidentify it.

## R4 — Keep context in the session (FR-006–012)

**Evidence.** The existing `CallerSessionProbe` and `CallerSessionGate` handle
loading, expiry and role outcomes. `components/icons.py`, `controls.py` and
`theme_toggle.py` already provide the issue's icons, badge, button and toggle.

**Decision.** Reuse the same session lifecycle and one navigation tree, with
responsive styles and focus management. Keep labels out of exported titles.
Use a local, bounded badge fixture on the server, not a live data source.

**Alternatives.** Separate copies of the menu risk duplicate focus stops.
Native title attributes alone do not provide reliable keyboard tooltips.
