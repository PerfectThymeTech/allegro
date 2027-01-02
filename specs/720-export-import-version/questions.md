---
feature: 720-export-import-version
gate: clarify
round: 1
status: answered
answered_by: https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8302775848
presentation_id: P720-C1
---

# Questions: clarify round 1

Presentation ID: **P720-C1**, about this [spec](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md).

**Answered** by [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8302775848)
on 2027-01-02: Q1 to Q5 all A. The comment also corrects Q5: #298 is closed, and the list of #297
counts instead. The text below is as it was asked. Answers were possible in one comment:

- `@copilot P720-C1 Q1: A, Q2: A, Q3: A, Q4: A, Q5: A`
- `yes` or `recommended` instead of a letter takes the recommendation. Short answers of up to
  five words also work.

You can answer all or some of them. The others stay open.

## Ready

## Q1: Missing here

**Question:** What happens to a voice, language, tool, tool action or MCP server of the file that isn't offered or allowed here? (FR-009)

Why it matters: It decides whether an import works before this environment has everything, and whether the published version can differ from the original.

**Recommended:** Option A, leave it out and name it: you can test and publish the rest, and nothing is left out silently. B is stricter: every imported version then has all parts of the original, but one missing voice stops everything. C would need drafts that may hold invalid content, which the console refuses today.

| Option | Description |
| --- | --- |
| A | The draft is made without it, and the page names each one before you confirm. A voice or language keeps the value of this environment. A tool, action or server is left out, also for the agents that use it. |
| B | The file can't be used until everything is available here. The page names what is missing. |
| C | The draft keeps it, and only Publish is blocked until it is available or removed. |

Depends on: none. Covers: [FR-009](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md#functional-requirements).

Scope, premises and consequences: A draft with invalid content can't be saved today. A lets an imported version lack parts of the original; B delays imports.

## Q2: Origin after a change

**Question:** What does Releases say when the published content is no longer exactly the content of the file? (FR-011)

Why it matters: Operators rely on this line to tell whether two environments have the same version.

**Recommended:** Option A, add "changed": the origin stays visible, and nobody takes a changed version for the original.

| Option | Description |
| --- | --- |
| A | It adds that: "From INT, R28, changed". This covers edits of the draft, parts left out on import and a file that was changed by hand. Values of this environment, such as addresses, don't count as a change. |
| B | It always says "From INT, R28", without a hint. |
| C | The origin disappears as soon as anything differs. |

Depends on: none. Covers: [FR-011](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md#functional-requirements).

Scope, premises and consequences: The address and sign-in of tools always come from this environment. Without a hint, a changed version looks the same as the original.

## Q3: What the checksum proves

**Question:** Is it enough that the checksum finds damage and ordinary changes by hand, but doesn't prove who made the file? (FR-012)

Why it matters: An editor who also recalculates the checksum could import changed content without a warning, and it would say "From INT, R28".

**Recommended:** Option A, yes: an editor may change the content here anyway, so a signature wouldn't prevent anything they can't already do. #721 can add more if files come without a person.

| Option | Description |
| --- | --- |
| A | Yes. The origin is information, not proof. Only editors can import, the content gets all checks, and the audit log shows who imported it. |
| B | No. Each environment signs its files and the others check the signature. This needs keys that are shared between environments and managed. |

Depends on: none. Covers: [FR-012](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md#functional-requirements).

Scope, premises and consequences: An editor can already change and publish any content in their environment. The issue lets an editor go on with a file that was changed by hand. A accepts that the origin can be forged by an editor; B adds keys and infrastructure.

## Q4: Release note

**Question:** Does the note of the file fill in the release note when the imported draft is published? (FR-014)

Why it matters: The note explains the version to others. It was written for another environment.

**Recommended:** Option A, as a suggestion: the reason for the version stays with it, and nobody types it again.

| Option | Description |
| --- | --- |
| A | Yes, as a suggestion that the editor can change or clear before publishing. |
| B | No. The result of the check shows it, but the field for publishing starts empty. |

Depends on: none. Covers: [FR-014](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md#functional-requirements).

Scope, premises and consequences: Publishing already offers an optional release note. A keeps the note with the draft; B loses it after the import.

## Q5: Reviews and switching on

**Question:** Who does the independent security and privacy reviews of the design, and where does the feature work after the merge? (FR-001)

Why it matters: The constitution requires these reviews before you approve the design, because content leaves an environment and a file from outside enters one. Drafts, which the import needs, are switched on only in `int` today.

**Recommended:** Option A, a review agent first, then active where drafts are on: the acceptance test in `int` is possible right after the merge, and no extra switch is needed.

| Option | Description |
| --- | --- |
| A | An independent review agent reviews the design before I ask you for approval, and you accept its result as the owner. After the merge, the feature works wherever drafts are on, so only in `int` for now. Other environments still wait for the reviews of #298. |
| B | Another person does both reviews before your approval. Otherwise the same as A. |
| C | The reviews are deferred. The feature gets its own switch, is off everywhere after the merge, and is switched on only after the reviews. |

Depends on: none. Covers: [FR-001](https://github.com/PerfectThymeTech/allegro/blob/f0212b472ea1dcce8fc6e70f02a940dffdc3fd78/specs/720-export-import-version/spec.md#functional-requirements).

Scope, premises and consequences: Drafts are on only in int. The reviews of #298 must be recorded before another environment switches drafts on. A activates the feature in int with the next release; C delays the test in int.

## Blocked

None.

## Settled

None by a person yet. The spec follows the issue for everything else.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:f0212b472ea1dcce8fc6e70f02a940dffdc3fd78", "presentation_id": "P720-C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5"], "prior_ids": []}
```
