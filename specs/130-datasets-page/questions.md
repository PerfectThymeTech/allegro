---
feature: 130-datasets-page
gate: clarify
round: 1
status: answered
presentation_id: P130-C1
---

# Open questions: clarify round 1

Answered in full by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018). These are questions about the
[specification](spec.md) at `7e9c0a8`. Answering doesn't approve the implementation.

## Q1: Page layout

**Question:** How should the Datasets page be laid out and read? (FR-006, FR-011, FR-014)

Why it matters: the images leave open where an older version appears and what a narrow screen shows first.

**Recommended:** Option A: It follows the images, and an older version reads exactly like the latest one.

| Option | Description |
| --- | --- |
| A | As in the images: table on the left, details on the right, below the table on a narrow screen. Versions opens a dialog, and an older version replaces the details with a read-only notice. |
| B | Same, but an older version opens in its own dialog, so the latest one stays visible behind it. |
| C | Table only; a dataset opens on a full-width view with a way back. |

Depends on: nothing. Covers: FR-006, FR-011, FR-014.

Scope, premises and consequences: Page structure and reading order. The issue's images show the table beside the details. The images don't show where versions open. Sets the page structure, the narrow-screen order and the accessibility checks.

**Answer:** Option A, by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018)).

## Q2: Diagram

**Question:** Does this page need a new diagram in the documentation?

Why it matters: the process requires a diagram unless you decide otherwise.

**Recommended:** Option A: The existing diagram already has a box for these pages; the page adds no new parts.

| Option | Description |
| --- | --- |
| A | No new diagram: update the existing Evaluation Module diagram, so that it names the Datasets page. |
| B | Add a new diagram that shows how an editor's change becomes a new version, including a conflict. |

Depends on: nothing. Covers: documentation.

Scope, premises and consequences: Documentation diagram. The Evaluation Module diagram in docs/architecture.md already shows later evaluation pages. Decides whether a diagram and its index entry are required.

**Answer:** Option A, by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018)).

## Q3: Navigation count

**Question:** How current must the number next to Datasets in the navigation be? (FR-003)

Why it matters: the images show a number, but the navigation can't read stored data today.

**Recommended:** Option A: It stays within the issue's limit on shared edits and slows no other page.

| Option | Description |
| --- | --- |
| A | The last number the app read: it updates when someone opens or changes Datasets, and is absent until then. |
| B | Read from storage on every page load: always current, but it changes shared shell code and adds a storage read to every page. |
| C | No number in the navigation; the page shows the total. |

Depends on: nothing. Covers: FR-003.

Scope, premises and consequences: Navigation count. The shell reads its counts without network calls. The issue limits shared edits to page_registry.py and the docs. Decides whether shared shell code changes.

**Answer:** Option A, by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018)).

## Q4: Links and sign-in

**Question:** When someone opens a dataset link while signed out, must that dataset open after they sign in? (FR-006)

Why it matters: without this, a shared link loses its dataset whenever the session has ended.

**Recommended:** Option A: People share links, and sessions end often. Only the ID is kept, no name or text.

| Option | Description |
| --- | --- |
| A | Yes: the browser tab remembers the dataset ID during sign-in, and the page opens it afterwards. The shared sign-in stays as it is. |
| B | No: the page opens with the first dataset, and the link must be opened again. |

Depends on: nothing. Covers: FR-006.

Scope, premises and consequences: Dataset link while signed out. Sign-in returns only to exact page addresses, without a dataset. Decides whether the page must remember the dataset during sign-in.

**Answer:** Option A, by @marvinbuss ([comment](https://github.com/PerfectThymeTech/allegro/pull/358#issuecomment-8085819018)).

## Presentation record

```json
{"gate": "clarify", "revision": "7e9c0a8", "presentation_id": "P130-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```
