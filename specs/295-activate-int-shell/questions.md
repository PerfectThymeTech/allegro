---
feature: 295-activate-int-shell
gate: clarify
round: 1
status: answered
---

# Clarification round 1 — answered

[Q1: A, Q2: A](https://github.com/PerfectThymeTech/allegro/pull/296#issuecomment-7897122381)
recorded in the [specification](spec.md#clarifications). Clarification only;
implementation, deployment, activation and merge are not authorized.

## Q1: What testers should see

**Question:** Should the preview keep the approved sidebar, icon rail and mobile Menu around the five role-filtered pages, with INT and the current page always visible after sign-in? (FR-003, FR-005)

Why it matters: The [layout contract](../127-app-shell-v2/spec.md#functional-requirements) defines what the shell owner should check in both themes, especially at 360 px.

**Recommended:** Option A — Reuse the approved layout unchanged and track minor polish separately.

| Option | Description |
| --- | --- |
| A | Sidebar above 1180 px, rail at 768–1180 px, Menu below 768 px. Hide the tenant and chevron first when the header narrows. |
| B | Require a different layout before preview. Describe the structural change so it can be scoped separately. |

## Q2: Scope of the int restriction

**Question:** May the standard management image contain an inactive v2 frontend if only an explicitly selected int release can serve it? (FR-001)

Why it matters: The [publisher](../../.github/workflows/images.yml) produces one management image per revision. Excluding v2 files from that image would require a separately published candidate.

**Recommended:** Option A — Keep one image with no deployment labels baked in. Serve only the selected frontend and its matching server routes; leave all environments on legacy by default.

| Option | Description |
| --- | --- |
| A | Restrict serving v2 to int. Prove the inactive frontend cannot be reached through the running app. |
| B | Also exclude the v2 export from standard images. Require a separate int image and track any publisher changes in a separate PR before activation. |
