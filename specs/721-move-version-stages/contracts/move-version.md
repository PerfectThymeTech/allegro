# Contract: the three routes and the workflow — #721

Compatibility: additive. The routes are new and exist only in a stage where `version_move` is set. That needs Console v2 and its stored drafts: without them Terraform refuses the setting, and the console doesn't start with it. The file of #720 keeps its format. The published version has one new optional field, `origin.run`, which is left out when nobody moved it with the workflow. A console from before this feature can't read a version that has this field (see *Recovery* in the [plan](../plan.md#impact-rollout-and-recovery)).

## Access

| | Check access | Publish access |
| --- | --- | --- |
| Managed identity | `id-<management app>-move-check` | `id-<management app>-move-publish` |
| Entra app role, for applications only | `Caller.Version.Check` | `Caller.Version.Publish` |
| Routes | `export`, `check` | `publish` |
| Accepted from GitHub | this repository, `move-version.yml` on `main` | the same, and only in the GitHub environment of the stage |
| Azure role | none | none |

The server accepts only an access token for its own API in the `Authorization` header. An
application must have got it, it must hold exactly this one role, and it may be at most 30
minutes old. The server refuses a token of a person, a second role, and any request with a
cookie. It doesn't compare the client ID: the role assignment in Entra decides.

Rule in Entra for the publish access; the one for the check access has
`claims['sub'] matches '<subject>:*'` instead:

```text
claims['sub'] eq '<subject>:environment:<stage>' and claims['repository_id'] eq '<id>'
and claims['job_workflow_ref'] eq '<repository>/.github/workflows/move-version.yml@refs/heads/main'
```

## Routes

`POST /v1/move/export`, `/v1/move/check` and `/v1/move/publish`, each with a JSON body and the
size limit of an import. The three share one body: an unknown field is refused, and a known
field that a route doesn't use is ignored. A check or publish without `file` gets 422, and a publish
without `result` or `liveEtag` gets 409. Answers are never cached.

| Route | Request | Answer |
| --- | --- | --- |
| `export` | `run`; `number`, left out for the live version | `number`, `file` (the bytes of #720 as text) |
| `check` | `run`, `file` | The result below. Stores nothing but the audit record |
| `publish` | `run`, `file`, and `result` and `liveEtag` of the check | The result below, from the check directly before the publish |

`run` is the number of the GitHub run, digits only. The server builds the address of the
run from it and the repository in its own settings.

| Result | Meaning |
| --- | --- |
| `number`, `live` | Version in the source, and live version in this stage before a publish |
| `result` | Digest of the content as it would be here and of everything that the check found |
| `liveEtag` | Version of the live entry. A publish with another one is refused |
| `changes` | One line for each change: kind, name and "Added", "Changed" or "Removed". Never a text |
| `platformRules` | True if a platform rule changes, which the approval then confirms |
| `environmentValues` | Tools and servers that use another address or sign-in here. Only a note |
| `stops` | What is missing here or refused. Nothing can be published |
| `needs` | What only a person can do in the console: a required quality check, or a second person |

| Status | When |
| --- | --- |
| 401, 403 | No accepted sign-in, or not this role. Recorded as a refusal without content |
| 403 | The stage isn't switched on: the console doesn't let the path in, as today |
| 409 | Live, the version or the result of the check changed |
| 413 | The body is larger than an import may be |
| 422 | Unknown version, or a damaged, newer or refused file. A refused file comes with plain sentences; for the others the client says what to do, for a newer file to move the images first |
| 503 | Something the stage needs can't be reached, also the audit log |

## Workflow

| Input | Rule |
| --- | --- |
| `source`, `target` | List of stages. Today only `int`; a new stage is one more entry |
| `version` | Empty for the live one, or a number |
| `check_only` | On by default |

`MOVE_STAGES` is in the workflow file, JSON without a secret. This feature leaves it empty
(`{}`). With a stage, for example:

```json
{
  "int": {
    "origin": "https://management.example.com",
    "audience": "api://00000000-0000-0000-0000-000000000000",
    "tenant": "00000000-0000-0000-0000-000000000000",
    "check": "00000000-0000-0000-0000-000000000000",
    "publish": "00000000-0000-0000-0000-000000000000"
  }
}
```

`check` and `publish` are the client IDs of the two managed identities. From the check to
the publish goes only `number`, `result` and `liveEtag`. The file is exported again and is
never an output, an artifact or a line of the log.

Only the job *publish* has a concurrency group, one for each target, with `queue: max`. GitHub
then runs one publish at a time in the order in which they begin to wait, and keeps up to 100.

| End of the run | Result |
| --- | --- |
| `stops`, always | Failure, before anybody is asked for an approval |
| No `stops`, and nothing would change, also with `needs` | Success without a publish |
| No `stops`, with **check only**, also with `needs` | Success |
| `needs`, and a publish of a change is wanted | Failure, before anybody is asked for an approval |
| After the publish, the next check finds no change and no `stops` | Success. It compares the content, so it also holds if the answer of the publish got lost |
| Anything else | Failure with one sentence that also says whether the version is live |
