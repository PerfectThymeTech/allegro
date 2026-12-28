---
feature: 385-unsaved-change-question
gate: clarify
round: 1
status: answered
presentation_id: C385-1
---

# Open questions: clarify round 1

All three questions of the list **C385-1** were answered in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/477#issuecomment-8143265202).
Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
posted from the account of marvinbuss, and not personal decisions of his. The
observations behind the questions are in the [spec](spec.md#what-was-observed).

```json
{"presentation": {"gate": "clarify", "revision": "commit:9dc7e40f1b1edadf72588b7ccd5b46a809dfd812", "presentation_id": "C385-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}}
```

## Ready

## Q1: Fields to cover

**Question:** Should the repair cover every typed field that these pages already protect, and not only the shared text control named in the issue?

Why it matters: The issue names Agent Studio and today's configuration page, but their text fields don't use the shared control.

**Recommended:** Option A: With the shared control alone, the loss reported for Agent Studio and today's page would stay, and the requested test on a page of today's console couldn't pass.

| Option | Description |
| --- | --- |
| A | All typed fields that count as unsaved changes today on Judges, Simulated callers, Agent Studio and today's configuration page. They share one mark in the browser. |
| B | Only the shared control: Judges and most of Simulated callers. Agent Studio, today's page and the callers' traits and criteria keep losing fresh text, and the test uses pages of Console v2 only. |

Depends on: none. Covers: [requirements](spec.md#functional-requirements).

Scope: Fields for text and numbers on the four editor pages.

Premises:

- Text fields in Agent Studio and on today's page send a change after a pause of 0.5 or 0.2 seconds, or when the field is left.
- Traits and success criteria of a simulated caller are plain inputs.
- The loss on reload was reproduced on all four pages.

Consequences: A touches the field components of all four pages, still without a server change.

**Answer:** A, all typed fields that count as unsaved changes today on the four pages, with one shared mark.

## Q2: Links in Agent Studio and today's page

**Question:** Should Agent Studio and today's configuration page keep opening other console pages without a question, because the text is still there on return?

Why it matters: The notes on the issue say that following a link counts, but on these two pages an ordinary link loses nothing.

**Recommended:** Option A: Nothing is discarded there, and the notes ask for no new question. Links that load the console anew, such as Test agent in Agent Studio, do lose the text and will ask.

| Option | Description |
| --- | --- |
| A | Yes. Only links that load the console anew ask, with the browser's own question. For today's page, the test checks that the text is still there after following a link and going back. |
| B | No. Both pages also ask on every link to another console page. That is a new question for editors, also for changes the server already knows. |

Depends on: none. Covers: [requirements](spec.md#functional-requirements).

Scope: Links to other console pages from Agent Studio and today's configuration page.

Premises:

- With the server's answers held back, the typed text was still there after an ordinary link and Back on both pages.
- The Test agent link in Agent Studio dropped the text without a question.
- Judges and Simulated callers already ask on every link and keep doing so.

Consequences: Decides what the link step of the browser test expects for today's page. It matters only with option A of Q1.

**Answer:** A, only links that load the console anew ask, with the browser's own question.

## Q3: Datasets page

**Question:** Should the Datasets page stay as it is, although the notes on the issue list it among the pages with their own question?

Why it matters: The page has no question about unsaved changes today, so there is nothing that could look at the mark.

**Recommended:** Option A: A question there would be a new feature, and the notes limit this issue to a repair.

| Option | Description |
| --- | --- |
| A | Yes, leave Datasets unchanged. |
| B | No, add a question about unsaved changes to Datasets in this pull request. |

Depends on: none. Covers: [assumptions](spec.md#assumptions).

Scope: The Datasets page of Console v2.

Premises:

- The page and its state have no mark or question for unsaved changes.

Consequences: B adds new behavior, so the scope record and the size of this repair change.

**Answer:** A, Datasets stays as it is.

## Blocked

None.

## Settled

None.
