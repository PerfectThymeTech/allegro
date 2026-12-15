---
feature: 192-azure-synthetic-evaluation
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: 30 minutes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: Ownership of the evaluation model and Language resources

**Question:** Which feature owns the dedicated evaluation model allocation and
Language checks, so that no resource is declared by both this feature and
#119's T046? (FR-002, SC-007)

Why it matters: T046 plans its own "dedicated `GlobalStandard` model pin" and
Language checks; two owners for one resource cause plan conflicts or silent
deletion.

**Recommended:** Option A: one dedicated evaluation allocation, owned here in
its own Terraform file, keeps one owner and one evidence record; T046 then
references it instead of declaring its own.

| Option | Description |
| --- | --- |
| A | This feature owns the evaluation model account, deployment and Language resource; #119's T046 reuses them (by output reference) and declares only its application resources. |
| B | This feature owns resources for synthetic CI only; T046 declares separate model and Language resources for the evaluation application, with separate evidence and quota. |
| Short | Provide a different short answer (<=5 words) |

## Q2: Form of the provisioning evidence

**Question:** Where and in what form is the FR-004 platform-owner evidence
recorded so that the delivery path can verify it before any provisioning?
(FR-004, FR-018, SC-002)

Why it matters: "missing evidence blocks deployment" is only enforceable if
the evidence exists in a form the plan and apply can check.

**Recommended:** Option C: a committed, reviewed, non-sensitive evidence
record lets the plan fail on a missing or stale item automatically, and the
existing protected environment approval keeps a person on every apply.

| Option | Description |
| --- | --- |
| A | A reviewed, non-sensitive evidence record in the repository (item, value or reference, owner, date) that the plan validates; missing or stale items fail the plan. |
| B | Only the existing protected environment approval: the platform owner attests to the evidence when approving the apply. |
| C | Both A and B. |
| Short | Provide a different short answer (<=5 words) |

## Q3: Who can start an evaluation, and with which Azure identity

**Question:** Which GitHub deployment environment and Azure identity start and
observe evaluation runs? (FR-012, FR-014, FR-017)

Why it matters: the identity that starts runs from a workflow should not be
able to change infrastructure, and the environment's reviewers decide who can
approve a run.

**Recommended:** Option A: a separate environment and an identity limited to
starting and reading the one job give least privilege and a distinct approval
for runs, while still using the existing OIDC conventions.

| Option | Description |
| --- | --- |
| A | A new protected GitHub environment (for example `int-evaluation`) with required reviewers, federated to a new identity that may only start, stop and read the evaluation job. |
| B | Reuse the existing `int` environment and its deployment identity. |
| Short | Provide a different short answer (<=5 words) |

## Q4: Image for a reviewed but unmerged revision

**Question:** How is the image produced for a reviewed revision that isn't on
the default branch yet, such as #183's head commit for T033? (FR-015, FR-016)

Why it matters: T033 records its results on the pull request before merge, so
the path must run reviewed but unmerged code without giving that code Azure
privileges while it is built.

**Recommended:** Option A: building in a credential-free job after the
approval check, and pushing and recording the digest in a separate job, binds
the digest to the reviewed SHA without exposing Azure access to the build.

| Option | Description |
| --- | --- |
| A | The protected workflow, after verifying the approval at that SHA, builds the image from that SHA in a job without Azure credentials, then pushes it and records its digest in a separate job. |
| B | Only commits already on the default branch can be evaluated (T033 results would then come after #183 merges). |
| Short | Provide a different short answer (<=5 words) |

## Q5: Execution bounds

**Question:** What are the bounds per run: maximum execution time, automatic
retries, and request budget? (FR-019, SC-004)

Why it matters: the bounds set the worst-case cost of a run and how fast a
stuck run fails.

**Recommended:** Option A: the smoke fixture needs seconds, and the T033 suite
is small; one attempt with no automatic retry means a failure is always
visible and never retried into a pass.

| Option | Description |
| --- | --- |
| A | 30 minutes per run, 0 automatic retries, 1 concurrent run, and at most 500 model requests per run; exceeding any bound fails the run. |
| B | 60 minutes per run, 1 automatic retry on infrastructure failure only, 1 concurrent run, at most 2,000 model requests per run. |
| Short | Provide a different short answer (<=5 words) |
