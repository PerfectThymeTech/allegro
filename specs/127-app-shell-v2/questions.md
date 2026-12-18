---
feature: 127-app-shell-v2
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

Reply on [PR #282](https://github.com/PerfectThymeTech/allegro/pull/282)
in one comment, for example `@copilot Q1: A, Q2: A`. You can also use
`yes` or `recommended` for either recommended option, or answer in chat
in a live session.

## Q1: What stays visible as the shell narrows

**Question:** Should the header show the environment and current page at every width, hiding the tenant first when space runs out? (FR-006–FR-009)

Why it matters: Users need to recognize where they are even when the sidebar collapses.

**Recommended:** Option A - Keep the issue's layout: a sticky environment pill, tenant › page and theme control above the content, with navigation and account on the left. This keeps the current page visible at 360 px.

| Option | Description |
| --- | --- |
| A | Full sidebar above 1180 px, icon rail with avatar at 768–1180 px, full sidebar via Menu below 768 px. Hide the tenant before the page name. |
| B | Use the same navigation transitions but move the tenant to a second header row when space runs out. This keeps both names visible at the cost of content height. |

## Q2: Integration tenant display name

**Question:** When should the environment owner supply the approved organization name for the signed-in integration breadcrumb? (FR-005)

Why it matters: Integration has a tenant ID but no display name, and a sample name could misidentify the organization.

**Recommended:** Option A - Require an explicit, reviewed name in the environment settings before enabling v2. Test the full flow with synthetic labels now without guessing a real identity.

| Option | Description |
| --- | --- |
| A | Leave the integration label unset and v2 inactive in this change. The environment owner supplies the name in the separately reviewed activation change, before visual checks in integration. |
| B | Include the approved nonsecret label in this change, still inactive until authorized. Reply `Q2: B` followed by the exact label (up to five words) suitable for source control. |

Neither option uses a tenant ID, account domain or example name as a fallback.
