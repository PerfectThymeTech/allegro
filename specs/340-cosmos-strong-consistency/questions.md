---
feature: 340-cosmos-strong-consistency
gate: clarify
round: 1
status: open
presentation_id: P340C1
---

# Open questions: clarify round 1

The agent paused because this decision needs a person. Presentation ID: **P340C1**.
Answer in one pull request comment, for example `@copilot P340C1 Q1: A`.
`Q1: recommended` accepts the recommendation. Answering doesn't approve implementation.

The question is about the [specification](spec.md) at
[e0b7477](https://github.com/PerfectThymeTech/allegro/commit/e0b7477c09dc613c707e5fd664073c4910078d32).

```json
{"presentation": {"gate": "clarify", "revision": "e0b7477c09dc613c707e5fd664073c4910078d32", "presentation_id": "P340C1", "ready_ids": ["Q1"], "prior_ids": []}}
```

## Ready

## Q1: Recording-audit reads

**Question:** On a Strong account, should the recording-audit reader request Strong too, or keep requesting Session and lose its read-your-own-writes guarantee? (FR-004)

Why it matters: Without the guarantee, an owner who repeats a run deletion may briefly get an error or "not found".

**Recommended:** Option A: It keeps the guarantee the reader has today, for one small change and a small cost on rare reads.

| Option | Description |
| --- | --- |
| A | Request Strong in the recording-audit reader. One adapter header, its test and the recordings runbook change. These rare reads cost about twice as much. |
| B | Keep requesting Session, as the issue decision says. No application change; document the lost guarantee. |
| Short | Provide a different short answer (5 words) |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).

Scope, premises and consequences:

- The [issue decision](https://github.com/PerfectThymeTech/allegro/issues/340#issuecomment-8081960359)
  keeps every adapter as it is, because a request may relax the account's level.
  That is true: the read is still accepted. Option A departs from that decision.
- The decision doesn't mention session tokens. The locked Cosmos client
  (`azure-cosmos` 4.17.1) keeps them only when its default level is Session. On a
  Strong account,
  [this read](https://github.com/PerfectThymeTech/allegro/blob/e0b7477c09dc613c707e5fd664073c4910078d32/code/management/management_app/adapters/recording_audit.py#L104-L121)
  sends no token, so it
  [behaves like an eventual read](https://learn.microsoft.com/en-us/azure/cosmos-db/consistency-levels#session-consistency)
  and can miss the application's own last write.
- Neither option risks a wrong deletion. Every checkpoint write is conditional on
  the ETag, and a stale read ends in a refusal that can be retried.
- This comes from reading the client's code and the documentation. It hasn't been
  observed on Azure.
- `evaluation_store.py` in PR #335 also requests Session. This pull request can't
  change it, so that pull request needs the same decision.
