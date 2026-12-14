---
feature: 124-ui-display-components
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: How the issue's three images are read

**Question:** Should the three images in *Expected visuals or UX* be read as the look of the components only (with sample data), so that the gallery rebuilds each of them (the dataset table with "GPT-Live samples" selected, the "Service health" card with three divided rows, and the conversation card with key-value tiles and a timeline) next to a catalogue of every component and state, while their real content stays with #130, #135 and #143?

Why it matters: it decides what the gallery shows and what the browser tests compare against, and it keeps page content out of this feature.

**Recommended:** Option A: it matches the issue's scope (components and gallery in, page content out) and gives reviewers the three compositions to compare with the images.

| Option | Description |
| --- | --- |
| A | Components only: the gallery shows a catalogue of every component, variant and state, plus the three compositions rebuilt with the sample data from the images |
| B | Catalogue only: the gallery shows each component and state on its own, without rebuilding the three compositions |
| C | Pages: rebuild the three compositions as real product pages in this feature |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7709379394): A. Catalogue every component, variant and state, plus the dataset table, Service health card and conversation card/timeline compositions using sample data. No real page content.

## Q2: Keyboard and screen-reader pattern for selectable rows

**Question:** How should selectable table rows and selectable list rows be reached and announced: as one-Tab-stop widgets moved with the arrow keys, or with every row as its own Tab stop as in the prototype? (FR-010, FR-018)

Why it matters: it fixes the keyboard behaviour and what a screen reader announces, which the browser tests assert, and later list pages (#130, #131, #133) inherit it.

**Recommended:** Option A: a selectable table becomes a single-select grid (one Tab stop; Up, Down, Home and End move; Enter or Space selects; the selected row is announced as selected), so a 50-row table doesn't add 50 Tab stops, while selectable list rows stay buttons that report a pressed state, as the issue's acceptance criteria describe.

| Option | Description |
| --- | --- |
| A | Tables: single-select grid with arrow keys and one Tab stop. List rows: buttons with a pressed state, each a Tab stop |
| B | Tables: single-select grid. List rows: a single-select listbox with arrow keys and one Tab stop (rows can't contain buttons) |
| C | Prototype: every table row and list row is its own Tab stop; Enter or Space selects; no arrow keys |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7709379394): A. Selectable tables use a single-select grid with one Tab stop, Up/Down/Home/End to move and Enter/Space to select; announce selection. Selectable list rows are individually tabbable buttons reporting their pressed state.

## Q3: Which icons existing pages use

**Question:** Should the design's icons replace the current general-purpose icon library on today's pages and shell (sidebar, theme button, existing pages) in this feature, or only be used by the new components, with today's pages switching when #127 and their page issues rebuild them? (FR-016)

Why it matters: replacing icons everywhere changes every existing page and its tests now; keeping the library means two icon sets live side by side for a while.

**Recommended:** Option B: the shell belongs to #127 and page content to the page issues, so this feature stays within its scope and doesn't restyle pages that are about to be rebuilt.

| Option | Description |
| --- | --- |
| A | Replace everywhere now: every icon in the console becomes a design icon; the library is used only where the design has no matching icon |
| B | New components only: today's shell and pages keep the library until #127 and the page issues rebuild them; the library stays available for icons the design lacks |
| C | New components only, and the library is removed for good once the last page has moved (tracked as a follow-up) |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7709379394): B. Use design icons in new components; migrate the shell and existing pages when rebuilt. Keep Lucide as a fallback where the design lacks an icon.

## Q4: Shared time formatter and the Status page

**Question:** Is the shared time formatter (24-hour times, short dates, the browser's time zone and its name, chosen in one place for #168) in scope of this feature, and should today's Status page switch from its server-formatted UTC times to it? (FR-028)

Why it matters: it decides whether every time in the console reads the same once this merges, and whether the Status page and its tests change here.

**Recommended:** Option A: the acceptance criteria say "any absolute time or date" uses one formatter, and the issue names the Status page's UTC strings as part of today's problem; switching them is small and makes the formatter's behaviour visible in the product.

| Option | Description |
| --- | --- |
| A | In scope, and the Status page switches to it now |
| B | In scope for the new components and the gallery only; the Status page switches with #135 (Overview page and Service health) |
| C | Out of scope: #168 builds the formatter together with the time-zone preference |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7709379394): A. Build the shared formatter (24-hour time, short dates, browser time zone and zone name) and switch Status to it now.

## Q5: Existing pages and the new components

**Question:** Apart from the shared data-area wrapper (loading after one second, error with **Retry**), should today's pages (the Dashboard link cards and the Status and Test definition lists) be rebuilt on the new card and facts-list components in this feature? (FR-027)

Why it matters: rebuilding them now proves the components on real pages but changes their look and tests twice, because the page issues rebuild those pages again.

**Recommended:** Option A: the issue puts page content out of scope, so only the shared wrapper takes the new loading and error states, with its behaviour unchanged.

| Option | Description |
| --- | --- |
| A | No: only the shared wrapper changes; pages keep their content until their page issues |
| B | Yes: the Dashboard cards and the Status and Test definition lists move to the new card and facts list now |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7709379394): A. Apart from the Status timestamp change, update only the shared data-area wrapper for loading after one second and errors with Retry. Leave existing page cards and facts lists for their own redesigns.
