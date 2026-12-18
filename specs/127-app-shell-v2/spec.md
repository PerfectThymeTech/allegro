# Feature Specification: Allegro Console v2 app shell

**Feature Branch**: `copilot/feature-console-v2-app-shell-v2`

**Issue**: #127 · [Console v2](https://github.com/PerfectThymeTech/allegro/issues/176), wave 3 (2026-12-15)

**Created**: 2026-12-18

**Status**: Draft

**Input**: Help users identify their environment and tenant, reach the five
existing pages and manage their account without waiting for the page redesigns.

**Track**: Standard. Navigation, session information and deployment settings
change together. The labels are nonsecret; the shell changes no permissions,
identity source, infrastructure privileges, call handling or stored data.

## Clarifications

### Session 2026-12-18

- Q: What stays visible as the shell narrows? → A: Keep the environment and current page visible at all widths. Hide the tenant first; retain the sidebar, rail and Menu transitions.
- Q: When is the integration tenant name supplied? → A: Leave it unset and v2 inactive. The environment owner supplies the reviewed name in a separate activation change before visual checks in `int`.

## User Scenarios & Testing *(mandatory)*

Exercise the v2 journeys with synthetic labels in isolated tests only.
Existing deployments continue to use the current shell (FR-013).

### User Story 1 - Know where I am before editing (Priority: P1)

**Why this priority**: An editor must not confuse two deployments or tenants.

**Independent Test**: Visit the same bookmark signed out and then signed in
with two different sets of configured labels.

**Acceptance Scenarios**:

1. **Given** no verified session, **when** a page loads, **then** sign-in
   reveals no management content or deployment labels, even in the title.
2. **Given** an authorized session, **when** the page opens, **then** the card,
   pill, breadcrumb and title agree with the deployment and destination.
   Hover and focus explain the environment without relying on color.

---

### User Story 2 - Find my work and keep bookmarks (Priority: P1)

**Why this priority**: Renaming pages must neither break journeys nor grant access.

**Independent Test**: Compare links, Overview cards and direct visits for each
role combination against the table below. Follow every old bookmark.

**Acceptance Scenarios**:

1. **Given** a permitted destination, **when** I follow its bookmark through
   sign-in, **then** I reach the existing content at its canonical address.
2. **Given** a tester without editor access, **when** I open `/settings`,
   **then** `/channels` shows **Role required** in the shell, not settings
   data. Neither a navigation link nor an Overview card offers Channels.
3. **Given** a new delivered page, **when** its owner registers it once,
   **then** all shell destinations and access lists reflect that entry.

---

### User Story 3 - Navigate and use my account at any width (Priority: P1)

**Why this priority**: Small screens and keyboard or screen-reader use must
not prevent access to pages, profile information or session controls.

**Independent Test**: Use only the keyboard to skip navigation, select a page,
switch theme, inspect Profile, dismiss it and sign out.

**Acceptance Scenarios**:

1. **Given** a laptop at 1100 px, **when** I focus or hover a rail link,
   **then** I can read its name and any badge meaning. The avatar opens
   the account menu and Escape restores focus.
2. **Given** a phone at 360 px, **when** I open **Menu**, **then** the full
   navigation and account controls are reachable without sideways scrolling.
3. **Given** either theme, **when** a session warning or test-leaving notice
   appears, **then** it remains readable and its current actions still work.

### Edge Cases

- No recognized role: retain **No access** and **Sign out**, with no page links.
- Long names must not hide account controls. On narrow screens hide the
  tenant before the page name; short viewports allow the sidebar to scroll.
- An empty or failed badge must not hide or disable its link. Do not request
  badges for inaccessible pages.
- Expiry and sign-out clear the previous user's identity and deployment cues;
  reauthentication preserves existing same-user draft protections.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: One registry MUST determine navigation order, Overview destination
  cards, page titles, breadcrumbs, allowed pages, return paths and redirects.
  Show only delivered, permitted destinations and omit empty group headings.
  Keep each page's current content and controls.

| Group | Page (ID) | Route | Existing content | Required roles | Old bookmarks |
| --- | --- | --- | --- | --- | --- |
| Ungrouped | Overview (`overview`) | `/` | Dashboard | Editor or tester | None |
| BUILD | Agent Studio (`studio`) | `/studio` | Community and Agent | Editor | `/communities`, `/configuration`, `/configuration/communities/[community_id]` |
| BUILD | Channels (`channels`) | `/channels` | Settings | Editor | `/settings` |
| TEST | Test Lab (`test`) | `/test` | Test | Both unless reviewed tester-only access is enabled | `/configuration/test` |
| OPERATE | Status (`status`) | `/status` | Status | Editor or tester | None |

- **FR-002**: The server MUST compute access from those rules and enforce
  authorization on every data call. Preserve the reviewed Test Lab restriction
  (tester always required). Deny forbidden direct visits as in Story 2.
- **FR-003**: Old bookmarks MUST redirect to the corresponding canonical route
  without carrying a community identifier forward. Only the five exact canonical
  routes qualify as sign-in return destinations. Reject aliases, external or
  malformed paths, queries and fragments as return values; fall back to `/`.
- **FR-004**: Keep the `ui.page_view` schema and outcomes for sign-in, shown,
  no access and role required. Use the new page IDs for session requests and
  page views; do not log arbitrary input, identity details or badge text.
- **FR-005**: Add environment code, name, description and tenant display name
  to authenticated session information alongside existing profile, access
  and expiry information. Use reviewed per-environment settings. Changing any
  label MUST invalidate the prior configuration fingerprint. Never derive a
  tenant label from a user's account or tenant ID, or substitute sample identities.
- **FR-006**: Show the environment code in the sticky header and sidebar, plus
  name and description on the full card. Use text and theme colors, accessible
  names and setting-derived explanations on hover and focus. Show a **Breadcrumb**
  landmark with plain tenant text, chevron and current page. When space runs
  out, hide the tenant and chevron, never the environment code or current page.
  Set the title to
  `<page> · <environment code> · Allegro Console` only after sign-in.
- **FR-007**: Above 1180 px show a sticky full-height sidebar (236 px design
  width) beside the content, with the existing mark, Allegro and “Voice and
  text agents” linking to Overview, environment card, grouped links and bottom
  user card. Include the decorative 2 px gradient line, sticky 56 px header
  and standard padded or flush content area. Preserve header order: search,
  draft, Review and publish, separator, theme, help, notifications. Only the
  existing theme control is populated; no empty controls or orphan separator.
- **FR-008**: From 768 through 1180 px use a 64 px rail with mark, centered
  tag, grouped icons with gaps and avatar. Hide group labels, user details,
  ellipsis and visible badges. Below 768 px replace it with **Menu** opening
  the full sidebar. Closed navigation must not take focus.
- **FR-009**: Meet WCAG 2.2 AA in both themes. Tab order starts with **Skip
  to content** (visible on focus, moves to main), **Main** navigation or its
  opener, header controls, then content. Links support Tab and Enter, hover
  feedback and visible focus. Mark the current link with background, heavier
  text, a gradient bar and `aria-current="page"`; mark the breadcrumb page
  likewise. Name icon controls and show rail link names on hover and focus.
- **FR-010**: A provided badge MUST appear at the end of the full link with
  its variant. Include its meaning in the accessible link name and rail
  tooltip. Missing values and errors omit the badge without stale text.
- **FR-011**: Show initials from the display name, an ellipsized name as
  needed, and held roles in order as “editor · tester”. **Account menu**
  opens from the ellipsis or rail avatar. Support Enter/Space, arrow keys,
  Escape and focus return. Provide only **Profile** (read-only Name, Account,
  Roles dialog) and **Sign out** (end session and return to sign-in).
- **FR-012**: Preserve theme switching, session warning and extension,
  re-sign-in, notices including “test left”, and focus return when closing
  the profile or mobile navigation.
- **FR-013**: Keep v2 off by default and in every environment. Leave the
  `int` tenant display name unset. Activation requires a separate authorized
  change with the environment owner's reviewed name. Missing or invalid new
  settings must never enable v2 or disrupt the current shell.

### Key Entities

- **Page**: ID, canonical and old routes, navigation and breadcrumb labels,
  group, icon, role requirements, title and optional badge source.
- **Badge**: display text, variant and accessible text for one permitted link.
- **Signed-in context**: current user's profile and access, with deployment
  labels that identify the console but never grant permissions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For all four role combinations, users see exactly the allowed
  destinations in order and can reach each with one link selection. All
  five bookmark patterns land on their mapped pages with the same access limits.
- **SC-002**: All five destinations identify the correct environment and
  current page after sign-in. No signed-out visit reveals management content
  or deployment labels; no denied visit returns protected data.
- **SC-003**: Users can complete Story 3 without a pointer or lost focus in
  both themes. Cover 360, 768, 1100 and 1440 px across the journeys and both
  sides of the 768 and 1180 px transitions. At 360 px the environment and
  current page remain visible without horizontal scrolling, even with a long tenant name.
- **SC-004**: With a valid, empty or failing fixture badge, the same
  destination remains reachable in all three cases. Only the valid case
  adds visible and announced information.
- **SC-005**: All checked-in environments remain inactive. On upgrade with
  absent or invalid new settings and on rollback, the existing routes, access,
  session response, titles, events and reviewed configuration remain unchanged.

## Assumptions

- Reuse #117 themes, #123 controls and #124 icons. Live badges, search and
  help, draft and publishing controls, notifications, preferences, page
  redesigns and moving Status (#153) belong to later issues.
- Ship the console and server together. Roll back to the prior reviewed
  configuration and matching release without a data migration.
- The shell owner checks visual fit in `int` after merge and before release.
  Only spacing, icon and copy polish can wait; functional, accessibility,
  security, required CI and independent review checks remain merge requirements.
