# Move a version between stages

The GitHub Actions workflow **Move a version** takes a published version from one stage (an
environment such as `int`) to another, and back. A person starts it. It uses the
[file of the version](../version-file.md) and the same check as an import on **Releases**.

**Status:** no stage is switched on. Until an administrator does the [setup](#switch-a-stage-on),
each run ends with "isn't set up for this workflow". What moves and what stays in each stage is
described in [Stages](../stages.md#moving-a-version-between-stages) ([#765](https://github.com/PerfectThymeTech/allegro/pull/765)).

## How it works

```mermaid
flowchart TD
  Start([A person starts the workflow on GitHub]) --> Export

  subgraph Source[Source]
    Export[Export the version]
    Again[Export the same version again]
  end

  subgraph Target[Target]
    Check[Check the file against the live version]
    Publish[Check again, compare with the first result, publish]
    Live{Live, and nothing missing?}
  end

  subgraph GitHub[GitHub]
    Summary[Summary: changes, notes, what is missing]
    Problem{Problem?}
    Wanted{Check only, or nothing would change?}
    Approval{Approval of the target, if it is set up}
    Failed([Run failed])
    Done([Run ends, nothing published])
    Published([Published])
  end

  Export -->|check access| Check
  Check -->|check access| Summary --> Problem
  Problem -->|Yes| Failed
  Problem -->|No| Wanted
  Wanted -->|Yes| Done
  Wanted -->|No| Approval
  Approval -->|Rejected| Failed
  Approval -->|Approved, or none set up| Again
  Again -->|publish access| Publish
  Publish -->|check access| Live
  Live -->|Yes| Published
  Live -->|No| Failed
```

Each stage has two accesses, and neither has a password or a stored key:

| Access | Role | Can | Used by |
| --- | --- | --- | --- |
| Check | `Caller.Version.Check` | Export any published version of its stage, check a file and read which version is live | Each export and check |
| Publish | `Caller.Version.Publish` | Publish a file that passes the check | Only the publish, after the approval |

Neither can read conversations, change access or reach an Azure resource.
[Platform security](platform-security.md#identities-to-move-a-version) describes the identities behind them.

## Move a version

1. Open **Actions** > **Move a version** > **Run workflow** and keep the branch `main`.
2. Choose source and target. Leave the version empty for the live one, or enter its number, for
   example `28`. Keep **Check only** on and start the run.
3. Read the summary of the run. It has the changes, notes and what is missing in the target.
   It shows only names, never texts, because everybody can read a run of this repository.
   **Read the changed texts in the console of the source, on Releases, before you go on.**
4. Start the workflow again with **Check only** off.
5. If the target has an approval, GitHub asks for it after the check. The summary of this run is
   what is approved. If the live version or the result changes while the run waits, nothing is
   published and the run has to be started again.
6. The run ends with **Published** and the new number of the version in the target. There,
   **Releases** shows the source and the link **Workflow run**.

Only one publish for a target runs at a time, and the others wait in line. If a run doesn't ask
for its approval, look for an earlier run that still waits. Checks never wait.

### Go back to an earlier version

Choose the **same stage as source and target** and enter the number of the earlier version. The
run shows what would change and publishes that content again as a new version.

## If a run stops

The run fails with one sentence, which also says whether something was published. Below, X is
the stage.

| The run says | What to do |
| --- | --- |
| The version must be a number | Enter only the number, without `R` |
| X isn't set up for this workflow | An administrator does the [setup](#switch-a-stage-on) |
| The sign-in for X failed, or X refused the sign-in of the workflow | An administrator checks the client IDs, tenant and audience in the workflow and the [rule in Entra](#look-at-the-access) |
| X doesn't let the workflow in | An administrator checks that `version_move` is applied in X and [who has the roles](#look-at-the-access) |
| X has no version with this number | Look up the number on **Releases** in the source |
| X can't publish this version | Fix each point below *What is missing*, then start again. If X requires a quality check or a second person, an editor [moves the file in the console](../configuration-guide.md#move-a-version-to-another-environment). The workflow can't publish there, also not after a passed check |
| An MCP server doesn't say whether its tools only read | It is named below *What is missing*. An editor checks the tools and [moves the file in the console](../configuration-guide.md#move-a-version-to-another-environment). While that server and its tools stay live in X unchanged, the workflow doesn't stop for them |
| X can't use this version | Fix the points that are named, in the source, and publish a new version there |
| X runs an older release that can't read this version | [Deploy the newer images](image-publishing.md) in X first |
| The version arrived damaged in X | Start the workflow again |
| The version is too large for X | Shorten it in the source |
| In X, the live version or the result of the check changed | Start again and read the new summary |
| X can't be reached, or something that it needs is away | Start again later |
| The publish in X can't be confirmed | Run **Check only** for the same version. "Nothing would change." means that it is live |
| Something that it uses is missing in X | The version is live, but something was removed meanwhile. Restore it in X, or [go back](#go-back-to-an-earlier-version) |

MCP servers from the console [move with the version](../version-file.md). If the workflow brings one to X,
it is recorded there as the one who allowed the tools.

Starting the workflow again never publishes the same content twice in a row. A publish that fails
halfway can leave a draft that belongs to the workflow. It is never published by itself, and the
next publish of the workflow replaces it.

## Switch a stage on

An administrator does each step once for a stage. The example is `int`. The stage needs
Console v2 and its [stored drafts](platform.md#drafts-of-the-console). Terraform refuses the
setting without them.

1. **Review.** An independent review agent reads the built code of both accesses. Fix its findings and record
   the result in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) first.
2. **Check GitHub's sign-in.** The rule in Entra compares three claims of GitHub's token. GitHub documents
   `job_workflow_ref` only for reusable workflows. So add the [job below](#job-that-shows-the-three-claims)
   to `main` with a pull request, run it once and remove it. Go on only if it shows all three:

   | Claim | Expected |
   | --- | --- |
   | `sub` | `repo:PerfectThymeTech@98260977/allegro@1430241032:ref:refs/heads/main` |
   | `repository_id` | `1430241032` |
   | `job_workflow_ref` | `PerfectThymeTech/allegro/.github/workflows/<file of the job>@refs/heads/main` |

   If one is missing or different, stop, because the sign-in would fail. Never remove a claim from the rule.
3. **Protect the GitHub environment** `int` under **Settings** > **Environments**:
   - **Required reviewers** with at least one person. Without them, a run publishes without asking.
   - **Deployment branches and tags**: protected branches only.
   - Where a second person has to approve: **Prevent self-review** on, and **Allow administrators to bypass
     configured protection rules** off. With only one maintainer, nobody could approve then. That person
     approves their own run, so the approval is a second look and not a second person.
4. **Switch the setting on** in one reviewed pull request that changes `int.tfvars.json`:
   - `app_environment.version_move` as in [Platform security](platform-security.md#identities-to-move-a-version);
   - the new `reviewed_fingerprint`, [calculated](application-live-mode.md#compute-the-management-fingerprint)
     with `CALLER_VERSION_MOVE` set to `PerfectThymeTech/allegro`. With the old one, the console doesn't start;
   - image tags that contain this feature.
5. **Create the roles.** After the merge, a directory administrator runs the
   [identity script](environment-bring-up.md#4-bootstrap-then-identity), preview first. Only the two roles may
   be new:

   ```powershell
   pwsh code/infra/scripts/identity/Initialize-Identity.ps1 -Environment int -WhatIf
   pwsh code/infra/scripts/identity/Initialize-Identity.ps1 -Environment int
   ```

6. **Apply** the app environment with the [protected delivery](terraform-delivery.md). Apart from the images,
   the plan may add only two identities with one rule each and change the settings of the console.
7. **Give the roles to the identities.** Only the two assignments may be new:

   ```powershell
   pwsh code/infra/scripts/identity/Initialize-Identity.ps1 -Environment int -Phase redirect -WhatIf
   pwsh code/infra/scripts/identity/Initialize-Identity.ps1 -Environment int -Phase redirect
   ```

8. **Add the addresses** to `MOVE_STAGES` in `.github/workflows/move-version.yml` with a reviewed pull
   request. They aren't secret, but whoever changes them can receive tokens:

   | Field | Value |
   | --- | --- |
   | `origin` | Address of the console: `https://` and the host, without a slash at the end |
   | `audience` | `api://` and the `management_app_client_id` of `int.tfvars.json` |
   | `tenant` | The `tenant_id` of `int.tfvars.json` |
   | `check`, `publish` | Client IDs of the two identities, from the commands below |

   ```powershell
   az identity show --name id-ca-caller-int-management-move-check --resource-group rg-caller-int-apps --query clientId --output tsv
   az identity show --name id-ca-caller-int-management-move-publish --resource-group rg-caller-int-apps --query clientId --output tsv
   ```

   The [contract](../../specs/721-move-version-stages/contracts/move-version.md) has an example. A new stage also
   needs an entry in both lists `options` of the workflow.
9. **Try it with Check only.** With an empty version and `int` as source and target, the summary says "Nothing
   would change." With an older version, it names the same changes as the comparison on **Releases**. Record both
   runs in #297.

### Job that shows the three claims

It prints only these three values, never the token. Don't let it print more, because everybody can read the log.

```yaml
name: Show three claims
on: workflow_dispatch
permissions:
  id-token: write
jobs:
  claims:
    runs-on: ubuntu-24.04
    steps:
      - run: |
          python3 - <<'CODE'
          import base64, json, os, urllib.request
          request = urllib.request.Request(
              os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=claims-only",
              headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
          )
          with urllib.request.urlopen(request) as answer:
              part = json.load(answer)["value"].split(".")[1]
          claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
          for name in ("sub", "repository_id", "job_workflow_ref"):
              print(name, claims.get(name, "is missing"))
          CODE
```

## Look at the access

**Who has the roles.** An administrator of Entra can give a role to any application, and the console can't tell
them apart. So each role must have exactly one holder, its identity:

```powershell
$app = az ad sp show --id <management_app_client_id> --output json | ConvertFrom-Json
$app.appRoles | Where-Object value -like 'Caller.Version.*' | Select-Object value, id
$holders = "https://graph.microsoft.com/v1.0/servicePrincipals/" + $app.id + "/appRoleAssignedTo"
az rest --method get --url $holders --query "value[].{holder:principalDisplayName, role:appRoleId}" --output table
```

**The rule in Entra.** It uses a preview (*flexible federated identity credentials*), which other commands of the
Azure CLI can't read. Look at both identities:

```powershell
$id = az identity show --name id-ca-caller-int-management-move-publish --resource-group rg-caller-int-apps --query id --output tsv
$rule = "https://management.azure.com" + $id + "/federatedIdentityCredentials/move-version?api-version=2025-01-31-preview"
az rest --method get --url $rule
```

**What these accesses don't limit.** The identity for deployments is stronger than both: every job in the GitHub
environment `int` can use it to change the console itself, with or without this workflow. Only the protection of
this environment (step 3) limits that.

## Switch a stage off

- **At once, for new runs:** disable the workflow under **Actions**. Cancel or reject runs that wait.
- **Completely:** in one reviewed pull request, remove `version_move` and the stage in `MOVE_STAGES`, and restore
  the earlier reviewed fingerprint. If other settings changed since then, calculate it again. Then apply. The
  new revision of the console refuses the workflow, also with a token that is already out. Terraform removes both
  identities. The two roles stay in Entra without a holder.
- **Only the role assignments removed:** a token that is already out works for up to 30 minutes.

Published versions stay as they are.

**Before you go back to older images**, an editor publishes once more in the console, without an import. Images
from before this feature can't read a live version that the workflow published. Going back to the older console
also needs `version_move` removed.
