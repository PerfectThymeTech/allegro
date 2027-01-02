---
feature: 739-mcp-server-keys
gate: clarify
round: 1
status: answered
presentation_id: P739-1
---

# Open questions: clarify round 1

Seven decisions need a person. Answer them in one comment on the pull request that starts with
`@copilot` and names the list **P739-1**, for example:

`@copilot P739-1 Q1: A, Q2: yes, Q3: only Bearer`

`yes` accepts the recommendation. An answer in your own words may have up to five words. A question
that you leave out stays open. Nothing is planned or built before these answers.

```json
{"presentation": {"gate": "clarify", "revision": "commit:8a4d0e792f8ab4b7aed64fef0b1dbfe7950b7500", "presentation_id": "P739-1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7"], "prior_ids": []}}
```

## Ready

### Using and deleting keys, and signing in (1 of 2)

## Q1: Delete a key that is in use

**Question:** What should happen when an editor deletes a key that the live version uses? (FR-004)

Why it matters: A leaked key has to stop quickly, but without it agents can no longer look anything up in that system.

**Recommended:** Option A: The issue says that an editor can delete a key. A warning prevents a mistake, and nobody has to publish first when a key has leaked.

| Option | Description |
| --- | --- |
| A | The page names the agents that use it and asks. Then the key is deleted, and the calls are refused at once |
| B | It is refused until a version without this server is live. Replacing still works at once |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-004](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. Deleting and replacing work without a new version, as decided in #719. Decides how fast a leaked key can be stopped, and whether one editor can interrupt live tools.

## Q2: Publish without a key

**Question:** May a version be published while the key of one of its servers is missing in this environment? (FR-017)

Why it matters: With a missing key every call of these tools fails. But a strict rule would also stop an urgent change that has nothing to do with the server.

**Recommended:** Option A: The issue asks to name the missing key before publishing. This way a deleted key never blocks another urgent change.

| Option | Description |
| --- | --- |
| A | Yes, after the page has named each server without a key and the editor has confirmed it |
| B | No, publishing is refused until each key is there or the server is removed |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-017](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. The page names the missing key in both cases. Decides whether a version can go live with tools that don't work yet.

## Q3: Header of a key

**Question:** Which headers may an editor choose for a key? (FR-001)

Why it matters: Servers expect keys in different headers. Most use `Authorization: Bearer`, others for example `X-API-Key`.

**Recommended:** Option A: It covers the systems that don't use Bearer, and the refused headers can't change how the connection works.

| Option | Description |
| --- | --- |
| A | `Authorization: Bearer` is preset, and another header name can be entered. Names that control the connection, such as Host or Cookie, are refused |
| B | Only `Authorization: Bearer`. Servers that want another header can't be used yet |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-001](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. One server has one key in one header. Decides which customer systems can be connected.

## Q4: Details of client credentials

**Question:** Should the client ID, the address of the sign-in service and the scope belong to the environment, like the secret, or to the version? (FR-010, FR-016)

Why it matters: Test and production usually have their own client ID and often their own sign-in service.

**Recommended:** Option A: Otherwise the same version couldn't sign in with another client in another environment. It also keeps the secret together with the only address it may be sent to.

| Option | Description |
| --- | --- |
| A | To the environment. They are entered with the secret and can change without a new version. The audit names each change, but the list of changes of a version doesn't |
| B | To the version. They are in the list of changes and in the exported file, and every environment uses the same ones |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements), [FR-016](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. The secret itself always belongs to the environment. Decides whether one version works in environments with different sign-ins.

## Q5: Another address in another environment

**Question:** Should a server also be able to have another address in each environment, as the plan in #719 says? (FR-016)

Why it matters: A CRM for tests often has another address than the one for production. Today and with #771, the address is a fixed part of the version, and each allowed tool is tied to it.

**Recommended:** Option A: The issue only asks for another key. Another address also changes how tools are allowed and blocked, which is a feature of its own and doesn't fit into about 600 lines.

| Option | Description |
| --- | --- |
| A | Not in this feature: same address, own key. I name the gap in the spec, and another address becomes an issue of its own |
| B | Yes, in this feature: each environment can set its own address for a server. The feature gets clearly larger |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-016](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. #771 brings the address into the exported file. A tool is allowed for the address it comes from (#723). Decides whether a version with a test system can go to production unchanged.

### Unused keys and the audit (2 of 2)

## Q6: Keys that no server uses

**Question:** What should happen to a key when its server was never saved, or is in no draft and not in the live version any more? (FR-005)

Why it matters: The key is stored as soon as it is entered. Without a rule, forgotten keys of customer systems stay in the Key Vault.

**Recommended:** Option A: An older version can be published again and then still needs its key, so deleting it automatically could break that.

| Option | Description |
| --- | --- |
| A | If the editor cancels while adding, the key is deleted. All others stay in a list "Keys without a server", where an editor can delete them |
| B | The console deletes such a key by itself. If an older version is published again, the key has to be entered again |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. An older version can be published again and uses the key that the environment has now. Decides how long keys that aren't needed are kept.

## Q7: What the audit says

**Question:** Is it enough that the audit records each time a key is entered, replaced or deleted, or should it also record each call that uses a key? (FR-019)

Why it matters: The issue says: given a key is used, the audit says who entered or replaced it, and when. That can be read in both ways.

**Recommended:** Option A: Each call is already recorded with its tool and time. Together with the changes of the key this shows whose key a call used.

| Option | Description |
| --- | --- |
| A | Each time it is entered, replaced or deleted, with person, time and server. The page shows the last change next to the server |
| B | Also each call: its record names who entered the key and when. The name of this editor is then stored with every call |
| Short | Provide a different short answer (5 words or fewer) |

Depends on: none. Covers: [FR-019](spec.md#functional-requirements).
Scope, premises and consequences: This feature only. No record has the key itself. Decides how directly a call leads to a person, and how often names of editors are stored.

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
