# Feature Specification: Preview Console v2 in int

**Feature Branch**: `copilot/activate-app-shell-int-validation`

**Issue**: #295 · Parent #176 · Reuses [the approved shell](../127-app-shell-v2/contracts/shell.md)

**Created**: 2026-12-20

**Status**: Draft

**Input**: Let authorized editors and testers validate navigation around the five
existing pages without waiting for page redesigns. Merge is not activation.

## Clarifications

### Session 2026-12-21

[PR #296 answers](https://github.com/PerfectThymeTech/allegro/pull/296#issuecomment-7897122381)
clarify intent only; they do not approve implementation, deployment, activation or merge.

- Q: Which responsive layout should testers see? → A: Keep the approved sidebar, icon rail and mobile Menu, with `INT` and the current page visible after sign-in.
- Q: May the standard image include the inactive frontend? → A: Yes. Use one label-free management image, serve only the matched selection and prove the inactive frontend is unreachable.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Navigate the preview (Priority: P1)

Editors and testers need to recognize the organization and environment without
gaining any access. Test with synthetic labels and existing signed-in fixtures.

1. Given a matched preview, when a user with both roles signs in, they can open
   all five pages, see the current page and `INT`, and open read-only Profile.
2. Given a tester without editor access, when they follow `/settings`, they
   reach `/channels` once and see **Role required**, not settings data.
3. Given an expired or signed-out session, when the user returns, they must
   sign in again and cannot see the display details.

### User Story 2 - Protect the working release (Priority: P1)

The owner needs to reject or undo a rollout without breaking sign-in. Compare
a legacy release, a synthetic `int` candidate and a restored release offline.

1. Given no explicit selection, when upgrading with or without display settings,
   `/settings` stays `/settings` and the legacy review remains valid.
2. Given an incomplete or mismatched preview, when checked for promotion, it
   fails before replacing the working release.
3. Given a failed rollout, when the previous release is restored as a unit,
   sign-in and the previous routes work again.
4. Given either selection, when someone requests a page or asset unique to
   the other frontend, the app never serves that frontend, even after sign-in.
   A supported bookmark may still redirect to the active page.

### Edge Cases

- A wrong target, unknown selection, missing export, mixed versions or stale
  fingerprint must not silently select a different shell.
- Users with neither role get **No access** and sign-out. Bookmark identifiers,
  queries and fragments must not survive redirection.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Only an explicit, reversible management release choice for `int`
  may select v2. Use one management image containing both frontend exports and
  no deployment labels. Serve only the selected export and matching server
  route registry. The inactive export must be unreachable through the app.
  Default to legacy everywhere, including `int`. Neither display settings,
  browser state, URLs, roles nor test overrides may switch the release.
- **FR-002**: Require the complete reviewed display group for v2: code `INT`
  derived from the target environment name, environment name and description,
  and an owner-supplied nonsecret tenant display name. Reject missing, empty,
  untrimmed or nonprintable values. Never infer tenant identity from an ID,
  domain or example. Verify all four against the reviewed v2 fingerprint.
  Legacy ignores even malformed display inputs and retains its fingerprint.
- **FR-003**: Preserve existing content, authentication and server-side access
  checks. Overview `/` and Status `/status` accept either role. Agent Studio
  `/studio` and Channels `/channels` require editor. Test Lab `/test` requires
  tester plus editor unless the existing tester-only policy permits it.
- **FR-004**: In v2 replace `/communities`, `/configuration` and
  `/configuration/communities/[community_id]` with `/studio`, `/settings` with
  `/channels` and `/configuration/test` with `/test` once. Sign-in returns only
  to exact canonical page paths, otherwise `/`; check roles on arrival.
- **FR-005**: Expose display details only through authenticated sessions, never
  in public exports, unauthenticated responses, login, URLs or telemetry.
  Preserve keyboard focus and both themes. Keep the sidebar above 1180 px,
  icon rail at 768–1180 px and mobile Menu below 768 px. After sign-in always
  show `INT` and the current page, including at 360 px; hide the tenant and
  chevron first.
- **FR-006**: Before merge, prove correct selection, rejection and rollback
  with synthetic fixtures, compare unchanged environment defaults, and update
  configuration guidance and the runbook. Keep required CI and independent
  code and spec reviews. If merging before verification, link an open activation
  handoff with owners and remaining checks before #295 closes.
- **FR-007**: Before activation the environment owner must review the exact
  image, configuration, four settings and matching fingerprint, record the
  working combination and explicitly authorize the `int` audience and rollout.
  After rollout the shell owner must verify the serving revision and record
  results and redacted visual evidence. On failure restore the previous matched
  frontend/server image, settings and reviewed fingerprint together, then
  recheck sign-in and routing. Keep the handoff open until verified.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All five pages and all five bookmark forms follow the existing
  access rules. No denied case reveals protected data; no display value appears
  on any excluded surface in FR-005.
- **SC-002**: Every invalid candidate is blocked, every unselected environment
  retains legacy behavior, and rollback restores working sign-in and routes.
  In both modes, zero requests for inactive pages or assets return inactive content.
- **SC-003**: For the authorized revision, the shell owner records pass/fail for
  sign-in, allowed pages, denial, redirect, Profile, sign-out, expiry and
  keyboard navigation in both themes across all three layouts including 360 px.
  Synthetic checks do not count as live verification.

## Assumptions

- Compact track: reversible pre-production selection, existing permissions and
  nonsecret display contract. No live change, tenant value or sample identity
  belongs in this PR. No production, runtime, recording, evaluation, new roles,
  page redesign or shared workflow changes. Track minor polish separately.
