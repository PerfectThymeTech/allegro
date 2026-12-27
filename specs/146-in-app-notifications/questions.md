---
feature: 146-in-app-notifications
gate: clarify
round: 1
status: answered
presentation_id: P146-C1
---

# Open questions: clarify round 1

Presentation ID: **P146-C1**. Answer in one pull request comment, for example:
`@copilot P146-C1 Q1: A, Q2: A, Q3: A`. `Q1: yes` accepts the recommendation.
Questions you leave out stay open. The questions are about the
[specification at 631c382](https://github.com/PerfectThymeTech/allegro/blob/631c382f14ef39f744af6147ac358d3e7f7f78c6/specs/146-in-app-notifications/spec.md).

## Answers

[Q1: A, Q2: A, Q3: A](https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109597664), posted from @marvinbuss's account and decided by
Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).

## Ready

## Q1: Where testers land

**Question:** What should happen when a tester opens "R13 published"? (FR-005, FR-006)

Why it matters: the issue sends it to editors and testers and opens Releases, but only editors may open Releases. A tester would land on "Role required".

**Recommended:** Option A: testers already see the live revision on the Overview, so nobody gets access to another page.

| Option | Description |
| --- | --- |
| A | Testers go to the Overview; editors go to Releases with the revision selected |
| B | Testers may read Releases too, including past prompts and all publishers' names (new access) |
| C | Only editors get this notification |
| Short | Another page (up to 5 words) |

Depends on: none. Covers: [FR-005, FR-006](https://github.com/PerfectThymeTech/allegro/blob/631c382f14ef39f744af6147ac358d3e7f7f78c6/specs/146-in-app-notifications/spec.md#functional-requirements).
Scope, premises and consequences: applies only to this event. B widens access to the Releases page and its requests, and needs its own review.

## Q2: Which publishes count

**Question:** Which publishes should send the notification? (FR-005)

Why it matters: a revision can go live in three ways: the publish that the console uses today, publishing a personal draft (only in the test host until #298), and an administrator's script that applies the default prompts without a person's name.

**Recommended:** Option A: colleagues hear about every change a person makes, also once drafts are switched on.

| Option | Description |
| --- | --- |
| A | Every publish by a signed-in person, drafts included; not the script |
| B | As A, and the script too, shown as "System" |
| C | Only the publish used today; #298 adds drafts later |
| Short | Another rule (up to 5 words) |

Depends on: none. Covers: [FR-005, FR-007](https://github.com/PerfectThymeTech/allegro/blob/631c382f14ef39f744af6147ac358d3e7f7f78c6/specs/146-in-app-notifications/spec.md#functional-requirements).
Scope, premises and consequences: revisions published from a draft record no author name today. With A or B, the notification takes the name from the sign-in and keeps it for 30 days. The revision itself stays without a name.

## Q3: Reviews before switching on

**Question:** May this merge switched off in every environment, with the independent security and privacy reviews deferred to #297? (FR-008, FR-012, FR-014)

Why it matters: the feature stores colleagues' names and what each person has read, and shows testers who published. The constitution asks for these reviews before the design is approved, unless a person defers them.

**Recommended:** Option A: until someone sets it up, there is no container, no access, no bell and no stored data, and reverting the pull request undoes it.

| Option | Description |
| --- | --- |
| A | Merge switched off; both reviews must be finished in #297 before any environment turns it on |
| B | Both reviews first; the work waits for independent reviewers |

Depends on: none. Covers: [FR-008, FR-012, FR-014](https://github.com/PerfectThymeTech/allegro/blob/631c382f14ef39f744af6147ac358d3e7f7f78c6/specs/146-in-app-notifications/spec.md#functional-requirements).
Scope, premises and consequences: with A, the infrastructure code for the container and its access is included but creates nothing by default. Please name the owner of the reviews if it isn't @marvinbuss. The approval before implementation asks you to confirm the deferral.

## Blocked

None.

## Settled

None. You can correct the [assumptions](https://github.com/PerfectThymeTech/allegro/blob/631c382f14ef39f744af6147ac358d3e7f7f78c6/specs/146-in-app-notifications/spec.md#assumptions)
in the same comment, for example that the person who published gets the
notification too.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:631c382f14ef39f744af6147ac358d3e7f7f78c6", "presentation_id": "P146-C1", "ready_ids": ["Q1", "Q2", "Q3"], "prior_ids": []}
```
