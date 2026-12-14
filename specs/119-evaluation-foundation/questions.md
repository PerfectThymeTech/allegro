---
feature: 119-evaluation-foundation
gate: analyze
round: 1
status: open
---

# Open questions: analysis pass 1

Both clarification rounds are recorded in [the spec](spec.md#clarifications).
Answer in one comment on [PR #183](https://github.com/PerfectThymeTech/allegro/pull/183),
for example `@copilot Q1: A, Q2: B, Q3: A, Q4: A, Q5: A, Q6: A`,
or give your own resolution. Include a non-sensitive evidence reference for
Q1 when available. An option alone is not proof of capacity or approval.

These findings require fixes, not risk acceptance. After the decisions are
applied, analysis runs again before a separate implementation approval.

## Q1: Regional processing evidence

**Question:** Which verified regional deployment should the design use for de-identification and independent privacy checks? (C1, CRITICAL)

Why it matters: FR-023 and Principle I require evidence before approval.
[Research](research.md#one-regional-transformation-no-conversation) found a
published candidate but no subscription quota or confirmation of provider
handling. The runtime's data-zone deployment is not regional evidence.

**Recommended:** Option A: verify Sweden Central capacity and provider terms before committing to the candidate.

| Option | Description |
| --- | --- |
| A | Have the platform owner supply a dated reference for regional Standard `gpt-5.1` (2025-11-13), available TPM/RPM, English Language PII capacity, private identity access and provider residency/retention. Record in research and plan; keep approval blocked until verified. |
| B | Supply the same evidence for another regional deployment. Revise research, plan and T028/T031/T033/T046 for that choice. |
| Short | Your own resolution (10 words or fewer). |

## Q2: Deletion safety window

**Question:** How early may identifiable inputs expire to allow verified removal by day 90? (A1, HIGH)

Why it matters: [retention](data-model.md#retention) proposes day 89.
Blob lifecycle can take days, and a copied recording may already be old.
Earlier expiry also shortens the time a version can be pinned (FR-017, SC-012).

**Recommended:** Option A: disclose the earlier expiry and reserve a day for retries without extending the hard deadline.

| Option | Description |
| --- | --- |
| A | Specify day 89 from first storage as visible expiry and start verified deletion then; add an independent scheduled purge if the service stalls, immediate escalation and outage drills to T027/T030/T046. |
| B | Use day 87 instead and align the reported expiry, purge, lifecycle backstop and tests with this larger margin. |
| Short | Your own resolution (10 words or fewer). |

Neither option makes lifecycle a deadline guarantee. Keep real ingestion off
until the owner demonstrates the removal and recovery controls; never delay
expiry for the model or a run.

## Q3: Source classification and clock

**Question:** How should the API distinguish original uploads from existing Allegro content and enforce the source's classification and first-storage time? (A2, HIGH)

Why it matters: FR-016/017/032 forbid re-dating copies or weakening protection.
The [model](data-model.md#retention) expects a trusted source time, but the
[contract](contracts/evaluation.md#resources) has no source proof. An unchecked
`recorded_calls` plus `none` combination could bypass the real-data setting.

**Recommended:** Option A: require real classification for recorded calls and verify internal copies without adding imports or reading another service's store.

| Option | Description |
| --- | --- |
| A | Add explicit fresh-upload, pinned-case-copy and trusted source-reference variants to FR-017, contract and T019/T029. Resolve internally or require a source-owner attestation bound to content, time and classification. Refuse unverifiable internal sources. |
| B | Support fresh uploads and verified evaluation copies only in v1; explicitly defer external Allegro source ingestion to #145 and refuse it meanwhile. Enforce recorded calls as real in both options. |
| Short | Your own resolution (10 words or fewer). |

## Q4: Preserved metadata

**Question:** How should the service ensure scenario tags and expected targets cannot retain caller details after expiry? (A3, HIGH)

Why it matters: FR-017 preserves these fields without FR-031 checks. The
[case shape](data-model.md#shapes) does not establish a controlled source
for tags. A free label could preserve a name or phone number indefinitely.

**Recommended:** Option A: keep stable, validated references rather than editor-entered labels.

| Option | Description |
| --- | --- |
| A | Define approved scenario codes and validated agent/community IDs in FR-003, the contract and T017/T019. Reject unknown values at save, including drafts promoted to real. |
| B | Use opaque service-issued scenario IDs with separately erasable labels and validated target IDs. Update the model, API, T019/T030 and #144 handoff. |
| Short | Your own resolution (10 words or fewer). |

## Q5: Protected evaluation in CI

**Question:** Which trusted CI path should run the required live synthetic evaluation before release? (U1, HIGH)

Why it matters: T033 requires private model access, but the current hosted CI
jobs have no such path. T046 provisions the service only later. FR-033 and
Principles IX/XVIII require actual results, not a mock or a skipped test.
Principle XIII requires shared workflow changes in a separate PR.

**Recommended:** Option A: separate trusted evaluation infrastructure from the application deployment being tested.

| Option | Description |
| --- | --- |
| A | Require a dedicated prerequisite PR for a protected, isolated VNet runner and synthetic model environment. Link it in the plan and tasks before T033; run only reviewed revisions, not arbitrary PR code. |
| B | Use a separate PR for a protected Azure job triggered by CI against a reviewed image digest. Make T033 define the suite and add a required verification task after T046. |
| Short | Your own resolution (10 words or fewer). |

## Q6: Creating draft cases

**Question:** How should an editor obtain the service-issued case ID before staging the first audio upload? (I1, HIGH)

Why it matters: the [model](data-model.md) requires service-issued keys, but
both [draft case routes](contracts/evaluation.md#resources) require an existing
case ID. The client cannot complete the US2 upload sequence as written.

**Recommended:** Option A: allocate the ID within the owner's draft before accepting bytes.

| Option | Description |
| --- | --- |
| A | Add `POST /drafts/{draftId}/cases` with draft ETag and idempotency key to the contract and T002/T017/T021/T039. Return case ID and new ETag; validate completeness at publication. |
| B | Have draft creation or replacement allocate and return IDs for new entries in its change list, with tests for retries and concurrent replacements in the same tasks. |
| Short | Your own resolution (10 words or fewer). |
