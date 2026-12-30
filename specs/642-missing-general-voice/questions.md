---
feature: 642-missing-general-voice
gate: clarify
round: 1
status: answered
presentation_id: P642C1
---

# Open questions: clarify round 1

Answer both in one pull request comment, for example: `@copilot P642C1 Q1: A, Q2: A`. `yes` accepts a
recommendation. An omitted question stays open.

## Ready

## Q1: Calls with a missing voice

**Question:** Should this bug fix also change the runtime, so that calls use the default voice when the published voice is no longer offered? (FR-007)

Why it matters: The issue says that the runtime already does this. It doesn't: a temporary test showed that it refuses the whole published version. After such an update, neither calls nor text conversations would start.

**Recommended:** Option A: The issue expects calls to go on. It is a small change, and the console and the runtime are updated together.

| Option | Description |
| --- | --- |
| A | Yes, in this pull request. The runtime accepts the version, and calls use the default voice. |
| B | No, change only the console here. A separate issue covers the runtime, and until then no conversation starts with a missing voice. |

Depends on: none. Covers: [FR-007 to FR-009](spec.md#functional-requirements).
Scope, premises and consequences: today the runtime only falls back for the voice of a single language (#634). With A, a missing voice is never sent to the voice model.

## Q2: Saved draft with a missing voice

**Question:** What should happen when a saved draft has a new voice that was never published, and that voice isn't in the list or the list can't be read? (FR-010)

Why it matters: Today such a draft can't be opened. Channels shows "Settings unavailable", so the editor can't choose another voice there. It is the same dead end as in the issue, but the issue doesn't mention it.

**Recommended:** Option A: The editor loses nothing and can repair the draft, and a voice that isn't offered still can't be published.

| Option | Description |
| --- | --- |
| A | Open the draft and refuse only publishing. If the list has lost the voice, Channels names it. If the list can't be read, the draft is shown read-only. |
| B | Open the draft with the published voice instead of the missing one, and say so. |
| C | Keep refusing the draft. Only the case after a restart is fixed, by reading the list first. |

Depends on: none. Covers: [FR-010 and the second edge case](spec.md#edge-cases).
Scope, premises and consequences: it applies to the general voice and to voices for single languages. The issue's own case, an offered voice after a restart, is fixed with every option.

## Answers

By @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/657#issuecomment-8238477970) on 2026-12-30, for `P642C1`:

- Q1: A. The runtime is the more important half, and its case is tested first.
- Q2: A.

## Presentation

```json
{"gate": "clarify", "revision": "commit:eb5e5bc0f375f125ec00f270da66e74bdc160071", "presentation_id": "P642C1", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
