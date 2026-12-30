---
feature: 623-wrong-guides
gate: clarify
round: 1
status: answered
presentation_id: P623-1
---

# Open questions: clarify round 1

Answer all three in one comment on the pull request, for example:
`@copilot P623-1 Q1: yes, Q2: yes, Q3: yes`. `yes` accepts the recommendation; a letter picks
another option. What you leave out stays open.

The other corrections need no decision. The [spec](spec.md#what-was-checked) lists what was
checked for each place.

## Ready

## Q1: Three places that #594 leaves wrong

**Question:** Should this pull request also correct the three places that you left to #594? (FR-009)

**Recommended:** Option A: they are three lines, and #594 can merge without waiting for this.

Why it matters: the issue expects #594 to correct them, but at `fad4d5cd` it changes other
lines of these guides. Without a decision they stay wrong:

- `docs/conversation-endpoints.md`: the check of a request counts as a step.
- `docs/development-setup.md`: live mode isn't available.
- `docs/configuration-guide.md`: the console isn't built.

| Option | Description |
| --- | --- |
| A | Correct them here. |
| B | Leave them to #594. Someone must add them there before it merges. |

Depends on: none. Covers: [FR-009](spec.md#requirements).

## Q2: Who approves a deployment

**Question:** What should the two guides say about who approves a deployment to `int`? (FR-003)

**Recommended:** Option A: whoever does the open reviews then sees both the rule and the gap.

Why it matters: the text isn't simply wrong. GitHub does require another person for `int`, and the
delivery script refuses to apply without that rule. But the only reviewer is you, and in the last four
runs of the app environment you started the run and skipped both reviews as administrator
([latest run](https://github.com/PerfectThymeTech/allegro/actions/runs/52639878297)).

| Option | Description |
| --- | --- |
| A | Say both: the rule exists, but in `int` one maintainer starts the run and skips the review as administrator, so nobody else checks the plan. |
| B | Delete the statement that another person approves, without saying what happens instead. |
| C | Keep the text and change the practice: name a second reviewer and stop skipping. You'd do that on GitHub. |

Depends on: none. Covers: [FR-003](spec.md#requirements).

## Q3: Access to conversation records

**Question:** Should `docs/runbooks/platform-security.md` also list the runtime's access to conversation records? (FR-004)

**Recommended:** Option A: it's the same table and the same mistake, and it adds one sentence.

Why it matters: the issue names only the recordings. The runtime in `int` can also read, create
and replace conversation records, but not delete them. The page leaves that out too.

| Option | Description |
| --- | --- |
| A | Yes, list both. |
| B | No, only the recordings. |

Depends on: none. Covers: [FR-004](spec.md#requirements).

## Blocked

None.

## Settled

Q1 A, Q2 A, Q3 A, in
[@marvinbuss's comment](https://github.com/PerfectThymeTech/allegro/pull/630#issuecomment-8219140463).
The answers are in the [spec](spec.md#clarifications).

## Presentation

```json
{"gate": "clarify", "revision": "commit:a893cf146e77619153099ba274b8e71c4c833c62", "presentation_id": "P623-1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
