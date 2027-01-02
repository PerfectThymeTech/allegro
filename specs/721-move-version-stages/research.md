# Decisions and review — #721

Read in the code at `df2ef4ff` and tried in a sketch outside the repository.

## D1 — Two identities of their own

**Decision**: Each stage gets two managed identities, one to export and check, one to
publish. Neither has an Azure role, a password or a key.
**Rationale**: The check has to run before the approval, so its sign-in can't depend on it. If
the same sign-in could publish, a mistake in the workflow would be enough to publish without
approval (answer Q4). Terraform already creates managed identities with the same module.
**Alternatives**: The identity that deploys Azure resources: it can change the whole stage.
One identity with both roles: see above. Two app registrations: they need an owner and
directory rights for the trust, and Terraform doesn't manage the directory here.

## D2 — Entra decides which workflow may sign in

**Decision**: The trust of each identity names repository, workflow file and branch, and for
the publish also the GitHub environment. This needs Entra's *flexible federated identity
credentials*, created with `azapi`.
**Rationale**: An ordinary trust compares only the subject. The subject of a job with an
environment doesn't name branch or workflow, so any workflow with `environment: int` could
use it. [Microsoft](https://learn.microsoft.com/en-us/entra/workload-id/workload-identities-flexible-federated-identity-credentials)
supports the three claims `sub`, `repository_id` and `job_workflow_ref` for GitHub and managed
identities, and requires `repository_id` or the ID of the owner.
**Limits**: The feature is a preview. Azure CLI can't read such a rule, only `az rest` can.
GitHub [documents](https://docs.github.com/en/actions/reference/security/oidc)
`job_workflow_ref` for reusable workflows; that it is also set here isn't confirmed. PyPI compares this claim for [ordinary workflows](https://github.com/pypi/warehouse/blob/36d7542be4634182528540f3a78e77d9c6124b78/warehouse/oidc/models/github.py), which speaks for it. Without it
the sign-in fails and nothing is published. The runbook checks it before a stage is switched on.
**Alternatives**: Change the subject of all tokens of the repository: this would break the
trust of the deployments. Check the claims in our server: it only sees Entra's token.

## D3 — The console's own steps

**Decision**: The routes call `DraftService` with the access of the workflow in place of a
session: export, the check of an import, import into a draft of its own, publish.
**Rationale**: Every rule that holds for an editor also holds here, and a later rule is added
once. Live, draft and result are compared in the same places as for an editor.
**Alternatives**: A publish without a draft: a second way around the same checks.

## D4 — The same version is exported again

**Decision**: Only number, result digest and live version go from check to publish. The
publish job exports again.
**Rationale**: Outputs and artifacts of a public run can be read by everybody (FR-016). The
digest covers the whole content as it would be in the target, so another file is refused.
**Alternatives**: An encrypted artifact needs a stored key.

## D5 — Names in the summary, never texts

**Decision**: One line for each change with kind, name and "Added", "Changed" or "Removed".
**Rationale**: Answer Q1. `compare` already separates title and lines, and the lines never
leave the server here.

## D6 — Quality check: option B

**Decision**: Where a stage requires a quality check, the workflow stops.
**Rationale**: Answer Q2 with its condition. See
[the plan](plan.md#option-b-for-the-quality-check).

## D7 — The addresses are in the workflow file

**Decision**: `MOVE_STAGES` is a text in `move-version.yml`, empty after this feature.
**Rationale**: Finding F2: who can change these addresses can receive tokens and supply
another file. In the file, a change needs a pull request.
**Alternatives**: A repository variable, as first designed. A file below `code/infra/`: the
same protection with more lines.

## Independent review of the two accesses

A separate agent for security reviews, which hadn't written the design, read the sketch, the
spec and the code of both applications on 2027-01-02 without changing anything.

| Question of the maintainer | Answer |
| --- | --- |
| Can a run without an approval publish? | **No**, if the GitHub environment has required reviewers: Entra accepts the publish access only from there, even if the workflow has a mistake. **Yes**, if the environment has none, which FR-006 allows. An administrator can pass the approval where GitHub permits it |
| Can another branch, a fork or another workflow use one of the accesses? | **No** by design, once F1 is corrected and F3 is confirmed. Repository ID, workflow file and branch are all compared. The existing deployment identity (F5) is a way around both accesses |
| Can either reach more than export, check and publish? | **No** such route was found, in the console, the conversation service or Azure. The check access can export every version, not only the live one. The publish access can publish any valid file, not only an exported one |

| ID | Severity | Finding | What was done |
| --- | --- | --- | --- |
| F1 | HIGH | The rule in Entra lacked `repository_id`, which Microsoft requires. The sign-in would probably have failed | Corrected: the rule takes the ID from `subject`. No new line |
| F2 | HIGH | The addresses were in a repository variable. Whoever changes it without a review could receive the tokens or supply another file | Corrected: they are in the workflow file (D7). No new line |
| F3 | MEDIUM | `job_workflow_ref` isn't documented for a workflow that isn't reusable. Without it every sign-in fails | The runbook has a step before switching on: a job on `main` shows only the three claims, never the token. The condition is never dropped |
| F4 | MEDIUM | Nothing checks that the environment of the target has reviewers | The runbook names the settings: required reviewers, no review of one's own run, protected branches only, no bypass by administrators where a second person is wanted. It says what holds with one maintainer |
| F5 | MEDIUM | The existing identity for deployments accepts every job in `environment: int` and can change the console. This is so today, but stronger than both new accesses | Not changed here, because it belongs to the deployments. The runbook and `docs/security.md` say it openly, and the approval question names it |
| F6 | MEDIUM | A line break in a name could put links or a false "Nothing is missing" into the summary | Corrected and tried: line breaks become spaces and markup stays text. No new line |
| F7 | LOW | The server doesn't compare client IDs, so an administrator of Entra could give the role to another application | Accepted as designed, as for the tester application. The runbook says how to list who has the roles |
| F8 | LOW | A failed publish can leave the workflow's own draft behind | Described in the data model and the runbook. It is never published by itself, and the next run replaces it |
| F9 | LOW | The rule uses a preview of Entra | Named in D2 and the runbook, with the command that reads it |

The same agent read the corrections and the written design afterwards. It confirmed F1, F2
and F6, found nothing new that is CRITICAL or HIGH, and named four wrong statements in these
documents. They are corrected: editors can see the workflow's draft; a token that is out
works for up to 30 minutes after its role is removed; a stage that is off answers 403; and
the two accesses are the only ones set up, not the only possible ones (F7). It also asks that the
runbook tells the approver to read the texts in the console of the source, because the summary
shows only names.

**Not verified by the review**: whether Azure accepts the rule of F1, the settings of this
repository on GitHub, also that `main` is protected, the real claims and
lifetime of a token, whether GitHub asks again when only the publish job is repeated, and role
assignments made by hand. The reviewer ran no test, no Terraform and no workflow. So the two
"no" above hold once the runbook's steps for F3 and F4 are done; no code enforces these. A repeated publish job is refused anyway if the live version
changed, and stops if the version is live already. The tests call every route with
both accesses (SC-004).
