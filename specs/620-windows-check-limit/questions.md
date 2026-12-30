---
feature: 620-windows-check-limit
gate: clarify
round: 1
status: answered
presentation_id: C620-1
---

# Clarify round 1

Reply with one pull request comment, for example `@copilot C620-1 Q1: A`.

```json
{"gate": "clarify", "revision": "commit:f576a2ec75dc6b379467f56e38a78eedace966e8", "presentation_id": "C620-1", "ready_ids": ["Q1"], "prior_ids": []}
```

## Ready

## Q1: CI when a pull request is marked ready

**Question:** May marking a pull request ready stop starting CI again, although the approved spec 226 requires that fresh run? (FR-006)

Why it matters: two of your decisions disagree. In December you answered for
#226 that marking a pull request ready must
[always start a fresh complete run](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7778232173),
also for an unchanged commit, and
[confirmed it](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7780326441)
in the analysis. That is FR-010 there. Issue #620 asks to remove exactly this run.

**Recommended:** A, remove it. Drafts already get the complete CI for every commit, and the merge queue tests each change again with the latest main.

| Option | Description |
| --- | --- |
| A | Remove it. This spec then replaces FR-010 and the ready part of FR-009 of spec 226, whose files stay as they are. |
| B | Keep it. `ci.yml` keeps its triggers, and only the Windows check and the guides change. |
| Short | Provide a different short answer (5 words) |

The check that you asked for: no job in `ci.yml` depends on whether the pull
request is a draft, and a test forbids such a condition. `SDD gates` and the spec
review start on *ready* by themselves and keep doing so. With A you lose one thing:
today the run on *ready* also tests against a newer main. After A, that happens
with the next commit or in the merge queue.

Depends on: none. Covers: [FR-006](spec.md#functional-requirements),
[FR-009 and FR-010 of spec 226](../226-ci-delivery-latency/spec.md).
Scope, premises and consequences: only the `ready_for_review` type of `ci.yml`;
opening, reopening and pushing start CI as before.

**Answer:** A, remove it, by @marvinbuss on 2026-12-30
([comment](https://github.com/PerfectThymeTech/allegro/pull/629#issuecomment-8219162453)).
