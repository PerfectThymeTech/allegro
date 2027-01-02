---
feature: 739-mcp-server-keys
gate: analyze
round: 5
status: answered
presentation_id: P739-2
---

# Questions: analyze round 5, answered

Two decisions need a person. Answer them in one comment on the pull request that starts with
`@copilot` and names the list **P739-2**, for example:

`@copilot P739-2 Q9: A, Q10: A`

`yes` accepts the recommendation. An answer in your own words may have up to ten words. A question
that you leave out stays open. These answers don't approve the design: that is a separate question
afterwards, and nothing is built before it.

```json
{"presentation": {"gate": "analyze", "revision": "commit:42ec860a2d1e70cb9b02166fe54a02f48705c1ae", "presentation_id": "P739-2", "ready_ids": ["Q9", "Q10"], "prior_ids": ["P739-1"]}}
```

### Analysis scan

```json
{"revision": "commit:42ec860a2d1e70cb9b02166fe54a02f48705c1ae", "pass": 5, "finding_ids": ["A1", "A2"]}
```

## Ready

## Q9: Size of this feature

**Question:** The plan needs 663 new lines of product code, 13 more than your limit of 650. What should happen? (A1, HIGH)

Why it matters: The plan has no reserve, and estimates were too low before: #723 was planned with 930 lines and ended with 1,850.

**Recommended:** Option A: It saves about 125 lines, which leaves a reserve of about 110. Nothing else in the plan depends on client credentials, and servers with a key work without them.

| Option | Description |
| --- | --- |
| A | Client credentials become an own issue, which I prepare as text. The limit stays 650 |
| B | Everything stays in this pull request, and the limit becomes 900 |
| C | Client credentials are built last, and only if the counted lines still fit into 650 |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [A1, the table in the plan](https://github.com/PerfectThymeTech/allegro/blob/42ec860a2d1e70cb9b02166fe54a02f48705c1ae/specs/739-mcp-server-keys/plan.md#L198).
Scope, premises and consequences: This feature only. The security review added 47 lines. In each case the lines are counted after each task, and the work stops if the limit won't be enough. With A, this pull request doesn't meet the part of the issue about OAuth, so the new issue has to cover it. Decides whether client credentials are part of this pull request and which limit applies.

## Q10: Key Vault doesn't answer

**Question:** With the setting on, should calls to servers without a sign-in also be refused while the Key Vault for tools doesn't answer? (A2, HIGH)

Why it matters: The gateway reads the keys of an address for each call, to find a key that a server repeats in its answer. So a failure of the vault would also stop tools that need no key, and the spec says that these work as before.

**Recommended:** Option A: Without the check, a server whose sign-in was changed to none could repeat its key to an agent. The setting is off everywhere, so nothing changes today.

| Option | Description |
| --- | --- |
| A | Yes, refuse them. FR-018 and FR-021 get this exception |
| B | No, they go on without the check for a repeated key. FR-011 gets this exception |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [A2, FR-018](https://github.com/PerfectThymeTech/allegro/blob/42ec860a2d1e70cb9b02166fe54a02f48705c1ae/specs/739-mcp-server-keys/spec.md#L302), [FR-021](https://github.com/PerfectThymeTech/allegro/blob/42ec860a2d1e70cb9b02166fe54a02f48705c1ae/specs/739-mcp-server-keys/spec.md#L314), [*Impact* in the plan](https://github.com/PerfectThymeTech/allegro/blob/42ec860a2d1e70cb9b02166fe54a02f48705c1ae/specs/739-mcp-server-keys/plan.md#L247).
Scope, premises and consequences: This feature only, and only with the setting on. Decides whether a failure of the vault also stops tools that need no key.

## Blocked

None.

## Settled

Source of all answers: [comment](https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8312393663) by @marvinbuss, 2027-01-02. They answer list P739-1, written for spec revision `8a4d0e79`, and apply
to this feature only.

| Question | Answer | Where |
| --- | --- | --- |
| Q1 | A, name the agents, ask, delete, refuse at once | FR-004 |
| Q2 | A, publish after confirming each missing key | FR-017 |
| Q3 | A, the Authorization header is preset, another name can be entered, controlling ones are refused | FR-001 |
| Q4 | A, belongs to the environment; same address check as #723 when entered and before each use, secret only there, no redirect | FR-008 to FR-010, FR-019 |
| Q5 | A, same address; the own address is #778 | FR-016 |
| Q6 | A, deleted on cancel, others in a small list: server name, who and when, Delete | FR-005 |
| Q7 | A, entering, replacing and deleting only | FR-019 |

Source of the next two answers: [comment](https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8313014262) by
@marvinbuss, 2027-01-02. They answer list P739-2, written for revision `42ec860a`, and apply to this feature only.

| Question | Answer | Where |
| --- | --- | --- |
| Q9 (A1) | A, client credentials become an issue of their own; the limit stays 650 | *Out of Scope*, plan *Size* |
| Q10 (A2) | B and more: a call to a server without a sign-in never reads the Key Vault; **Delete key** also where the sign-in was changed to none | FR-004, FR-011, FR-018, FR-021 |
