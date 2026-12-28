---
feature: 481-live-console-drafts
gate: clarify
round: 1
status: answered
presentation_id: P481-1
---

# Open questions: clarify round 1

Presentation ID: **P481-1**

**Answered:** Q1: A, Q2: A, Q3: A, Q4: A in [this comment](https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8144975096) from the account of
@marvinbuss, decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

Answer in one pull request comment. To accept all recommendations:
`@copilot P481-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

To choose differently, use the letter, for example `Q1: C`. Questions you
leave out stay open. No question depends on another.

## Ready

## Q1: Colleagues reading drafts

**Question:** May every editor of the real console read colleagues' open drafts, with the author's sign-in name, as in the test host?

Why it matters: [#298](https://github.com/PerfectThymeTech/allegro/issues/298) wants this access approved or removed before drafts are used. It decides who sees unpublished prompts and names. Nobody but the owner can change a draft in any option.

**Recommended:** Option A: Editors can already read and change everything that is live, the finished pages work unchanged, and the name is deleted with the draft.

| Option | Description |
| --- | --- |
| A | Yes, as in the test host: every editor can read them, with the name |
| B | Every editor can read them, but without the author's name |
| C | No: only the owner can read a draft, and the list of colleagues' drafts stays empty |

Depends on: nothing. Covers: FR-004, FR-009 in the [spec](spec.md#functional-requirements).

Scope: Who can read open drafts in the real console. Premises: The test host shows editors colleagues' open drafts read-only, with the author's sign-in name; Testers and callers never get a draft. Consequences: Sets the stored personal data, the read requests and the Releases page.

## Q2: When the independent reviews happen

**Question:** Can this feature be planned, built and merged switched off, with the open security, privacy and platform reviews of #298 done before anyone switches drafts on?

Why it matters: [#298](https://github.com/PerfectThymeTech/allegro/issues/298) says these reviews come before even the planning of a live version. This issue asks for the build now, so the two disagree.

**Recommended:** Option A: Nothing runs until the setting is there, and reviewers can then judge the real code. I'll ask you to confirm this deferral when you approve the plan.

| Option | Description |
| --- | --- |
| A | Yes: plan, build and merge it switched off. The reviews stay open in #298, owned by @marvinbuss, and nobody switches drafts on before they are recorded |
| B | Plan now, but do the reviews on the plan before any code is written |
| C | Do the reviews before planning |

Depends on: nothing. Covers: FR-013, FR-014 in the [spec](spec.md#functional-requirements).

Scope: Security, privacy and platform reviews of live drafts. Premises: Issue 298 requires recorded decisions before affected live planning; Issue 481 switches drafts on nowhere and deploys nothing. Consequences: Sets whether planning can start and what blocks switching drafts on in int.

## Q3: Publishing without a draft

**Question:** While drafts are on, may the existing direct update request and the default prompts command still change the live version without a draft?

Why it matters: The v2 pages then always save to a draft, but these two other ways remain in the real console. The test host doesn't have the direct request.

**Recommended:** Option A: It breaks nothing that exists, loses no draft, and keeps a way to repair the live version.

| Option | Description |
| --- | --- |
| A | Yes, both keep working as today. Editors with an older draft get the existing message that the live version changed |
| B | Only the default prompts command: the direct request is refused while drafts are on |
| C | No, both are refused while drafts are on |

Depends on: nothing. Covers: FR-003, FR-008 in the [spec](spec.md#functional-requirements).

Scope: The direct configuration update request and the default prompts command. Premises: Both change the live version at once today and need an authorized account; An editor whose draft started earlier gets the message for a changed live version. Consequences: Sets which writers must keep drafts and the live version consistent, and whether the interface becomes stricter.

## Q4: Editor role removed during a session

**Question:** When someone loses the editor role, is it enough that they lose their draft at the end of their current sign-in, as on every other page of the real console?

Why it matters: [#298](https://github.com/PerfectThymeTech/allegro/issues/298) asks for an immediate end, also in open sessions. The real console learns roles only at sign-in, and this issue allows no new role.

**Recommended:** Option A: Drafts add no risk here, because until then the same person could publish directly today. A faster end would have to cover the whole console and belongs in its own issue.

| Option | Description |
| --- | --- |
| A | Yes: the role counts until the current sign-in expires, usually after about an hour. Restarting the console ends all sessions at once |
| B | No: check the role in the directory before each draft action. This needs a new directory permission, against this issue's limits, and drafts stop when the directory can't be reached |

Depends on: nothing. Covers: FR-009, FR-013 in the [spec](spec.md#functional-requirements).

Scope: Draft access of a person whose editor role was removed while signed in. Premises: A session can be renewed, but never beyond the expiry of the sign-in token; The same person can publish live changes directly until then today; Issue 481 allows no new role. Consequences: Sets the identity check of the real console and whether it needs a new permission.

## Already decided, for information

The issue settles the storage, reuse, setting, 30-day lifetime and scope. The spec records these choices, which you can correct in your reply:

- Every change to a draft restarts the 30 days, including discarding a part of it. Reading or testing it doesn't.
- Publishing a draft notifies colleagues where notifications are on, as every publish in the real console does today.
- If the setting comes back within the 30 days, the drafts that are left can be used again.
- The existing pages stay as they are (agent decision on visuals).
- Whether to split the work is a question for later, when the plan shows its size.

<!-- Frozen record of this presentation; don't edit. -->

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:e65c431086979c34ad8991bbb150460d38863c9a",
    "presentation_id": "P481-1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3",
      "Q4"
    ],
    "prior_ids": []
  }
}
```
