# Implementation Plan: Move a published version from stage to stage with GitHub Actions

**Branch**: `copilot/move-version-between-stages` | **Date**: 2027-01-02 | [Spec #721](spec.md)

## Summary

A workflow that only a person starts exports a version from one console, lets another
console check it, waits for the approval in GitHub and lets that console publish it. The
console gets three routes for this, which run its existing export, import check and publish
with the sign-in of the workflow in place of a session. Two managed identities without any
Azure role are set up as the only way in. About 499 new lines of product code, see
[New lines](#new-lines). See [decisions and review](research.md), [data](data-model.md) and
the [contract](contracts/move-version.md). [#765](https://github.com/PerfectThymeTech/allegro/pull/765)
brings `docs/stages.md`, which says what moves and what stays.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy, breaking", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Technical Context

Existing Python management console with its Cosmos DB store, drafts and audit; Terraform;
the PowerShell identity script; GitHub Actions. The client uses the Python standard library
only. No new dependency, service or store. The conversation service isn't touched.

Rationale: The console already checks a file, compares it with live and publishes under one condition on the live version. The workflow reuses exactly these steps, so no rule exists twice. Rejected: a service or store for moves (nothing needs to be kept), the file as an artifact of the run (everybody could read it), the identity that deploys Azure resources (it can do far more), and a stored key.

## Design

Flow: **Run workflow** → choose source, version, target and **check only** → job *check* exports from the source and has the target check the file → the summary shows changes, notes and what is missing → a problem ends the run as failed, **check only** ends it here → GitHub asks for the approval of the target, if one is set up → job *publish* exports the same version again → the target checks it again, compares it with the result that was approved, and publishes → the run checks that it is live → **Releases** shows source and run.

Layout: The input form and the approval are GitHub's own. The summary has up to four short parts, each with a heading and a list: source, version and target with the changes; notes; what is missing for a publish; and **Published** or **Stopped**. In **Releases**, the link **Workflow run** follows the origin in the details of a version.

Reading order: Versions and stages that are compared, changes, notes with a change of platform rules first, what is missing, then the result or the reason for the stop.

Accessible use: The summary is headings, lists and words, without colour or symbols as the only sign. Names are shown as text. The link in **Releases** has a name that says where it leads, works with the keyboard and keeps its visible focus in both themes.

Diagram: One Mermaid flowchart with the three places source, GitHub and target: export, check, summary, the ends of the run, approval, second check, publish, live check, and which of the two accesses each step uses.

Diagram index: `docs/runbooks/move-version.md`, in the section *How it works*. `docs/runbooks/README.md`, `docs/version-file.md` and `docs/security.md` link to it.

1. **The two accesses** (Terraform, identity script). Each stage where `version_move` is set
   gets two managed identities without an Azure role. Entra accepts GitHub's sign-in for them
   only from `move-version.yml` on `main` of this repository (by its ID), and for the publish
   access only from the GitHub environment of the stage. The identity script adds the two Entra roles and gives one
   to each identity. See [D1](research.md#d1--two-identities-of-their-own) and [D2](research.md#d2--entra-decides-which-workflow-may-sign-in).
2. **The server** (`api/version_move.py`, `security.py`, `reflex_security.py`). Three routes
   exist only if the setting is there, also in the list of paths that the console lets in.
   `verify_move` uses the existing token check and adds: an application only, exactly this role,
   at most 30 minutes old. `MoveAccess` takes the place of a session for one request.
   A wrong value stops the start of the console, as with its other switches. Terraform refuses
   it before that, and a revision that doesn't start gets no calls, so the running one stays.
   The same holds if the setting is there without Console v2 or its stored drafts, because the
   publish needs them (Q17). The setting is part of the reviewed fingerprint.
3. **The service** (`services/version_move.py`). It calls `DraftService` with this access and
   the address of the run. `check` stores only its audit record. `publish` checks again, refuses
   another result or live version, imports into the draft of the publish access and publishes
   it in the same request with the existing publish. Drafts of people aren't read.
4. **Quality and second person.** A stage that requires one of them stops the workflow
   before the approval, and the sentence says that an editor publishes in the console.
5. **The workflow and its client** (`move-version.yml`, `move_version.py`). The job *check* has
   no environment, so that the summary can be read before the approval. Only version, result
   digest and live version go to the job *publish*. Only the publishes for one target wait for
   each other, in the order in which they begin to wait. The job *publish* has a concurrency
   group for its target with `queue: max`, as in `azure.yml`, so GitHub keeps up to 100 of them
   and drops none of these (Q16). The job *check* has no group. The addresses of
   the stages stand in the workflow file, so that a change needs a review. The client follows
   no redirect and prints only names, as text.
6. **The origin** (`models/configuration.py`, `pages/releases.py`). The origin of #720 gets the
   optional field `run`, and **Releases** shows it as a link.

### Option B for the quality check

The maintainer chose option A for Q2 (a passed check of the same content counts) as long as
the feature stays within 500 lines. A working sketch with A had 526 lines; the same sketch
without it, after more savings, has 499. About 15 lines for A don't fit. So **option B** applies,
as the answer says, and it stays with the later limit of 580: if a stage requires a quality check, the workflow never publishes
there, and an editor does it in the console.

Consequence: the issue's criterion "An editor starts the check on the page, and then the
workflow again" isn't met for such a stage. The run still stops before the publish with a
plain sentence. No stage requires a quality check today. Adding A later needs no change of
the routes or of the access.

## New lines

Product code without tests and documents, counted as in #720: changed lines count as new.
The numbers come from a complete sketch outside the repository. Its Python passes the type
check and lint, and one test moved a version, went back and was refused without the right role.
Its Terraform, PowerShell and workflow file haven't run anywhere yet.

| File | New lines |
| --- | --- |
| `.github/workflows/move-version.yml` (new) | 62 |
| `code/infra/scripts/identity/Initialize-Identity.ps1` | 17 |
| `code/infra/terraform/app_environment/container_apps.tf` | 2 |
| `code/infra/terraform/app_environment/variables.tf` | 6 |
| `code/infra/terraform/app_environment/version_move.tf` (new) | 38 |
| `code/management/management_app/api/version_move.py` (new) | 76 |
| `code/management/management_app/composition.py` | 15 |
| `code/management/management_app/live.py` | 1 |
| `code/management/management_app/models/configuration.py` | 2 |
| `code/management/management_app/pages/releases.py` | 4 |
| `code/management/management_app/reflex_security.py` | 3 |
| `code/management/management_app/security.py` | 28 |
| `code/management/management_app/services/audit.py` | 2 |
| `code/management/management_app/services/drafts.py` | 15 |
| `code/management/management_app/services/revision_changes.py` | 1 |
| `code/management/management_app/services/version_file.py` | 2 |
| `code/management/management_app/services/version_move.py` (new) | 100 |
| `code/management/management_app/settings.py` | 4 |
| `code/tools/scripts/move_version.py` (new) | 121 |
| **Total** | **499** |

The generated `code/contracts/configuration.schema.json` gets about 14 lines and isn't
counted, because nobody writes them.

#720 grew from 611 planned to 954 real lines. So each task
counts again. The maintainer raised the limit to 580, as room for the findings of the reviews. The corrections of Q17
add about 15, so about 515 are expected. If the code would pass 580, work stops and the maintainer decides. What could
be left out then, each with a change of the spec:

1. The link to the run on **Releases** (about 7 lines; the audit still has it).
2. The own sentence for each refusal (about 8 lines; one general sentence stays).

## Impact, rollout and recovery

Impact: For the first time a sign-in from outside can change what callers hear. It can publish only content that passes the checks of an editor's publish, and every publish is a new version that can be undone with the same workflow. Names of agents, tools and voices, and the kind of each change, become public with each run (answer Q1). Conversations, recordings, rights, drafts of people, Azure resources and the conversation service are out of reach. What each access can do, and what the review found, is in [research](research.md#independent-review-of-the-two-accesses).

Rollout: The merge switches nothing on, in `int` or elsewhere. `int.tfvars.json` stays as it is, so there are no identities, roles or routes, and the workflow answers that the stage isn't set up. Later an administrator follows the runbook once for each stage: set `version_move` and the new reviewed fingerprint in one pull request and apply it, run the identity script, protect the GitHub environment, add the addresses of the stage to the workflow in a reviewed pull request, then run **check only**. CI moves a version between two local consoles before the merge.

Success and failure checks: The quickstart lists them by user story. Above all: without the publish access nothing is published; a changed live version, file or result publishes nothing; each access is refused on all other routes; no output has a text of the version; without the setting the console, the Terraform plan and the reviewed fingerprint are the same as before.

Recovery: To undo a move, start the workflow with the same stage as source and target and the earlier version. To stop new runs, disable the workflow in GitHub. To close the routes, remove `version_move`, restore the earlier reviewed fingerprint in the same pull request and apply, which starts a new revision of the console; this also refuses tokens that are already out. Removing only the role assignments leaves such a token valid for up to 30 minutes. An older console can't read a version with the field `run`. Going back to the older console also needs `version_move` removed. Before going back to older images, an editor publishes live once more in the console without an import (tested in T003), as for [release notes](../../docs/runbooks/configuration-updates.md). If a run ends without an answer, its last check says whether the version is live, and starting it again publishes nothing twice.

Checks: pytest unit, contract and integration tests for access, routes, service, client and origin; one integration test that runs the client between two local consoles; a test of the workflow file; `terraform test` and Pester for the setup; Ruff, mypy and the other checks of `ci.py check`; `verify_docs.py`; CI. See [quickstart](quickstart.md).

## Constitution Check

Before and after design, no exception is needed:

- **Security (II, VII)**: no stored key, two accesses with one role each, checked by the
  server at each call; off by default; logs, summaries and audit hold no content.
- **Test first (IX)** and **documents with the code (III)**: each task starts with its tests
  and brings its guides. The runbook with the diagram is the last task, because it describes
  the workflow and the setup together; until then no stage can be switched on.
- **Enhanced track (X)**: changed trust and rights. Before the approval, an independent agent
  reviewed the two accesses, as the maintainer wants ([findings](research.md#independent-review-of-the-two-accesses)).
  The security and privacy review by the owner uses the exception for a disabled increment: it is
  deferred to #297, with @marvinbuss as owner of both areas (answer Q12). Due then: an
  independent agent's review of the built code before a stage is switched on in `int`, and the
  owner's own review before other people, real callers or another stage. Before the merge, tests
  show that nothing is on without the setting (T001, T005, T006), also after going back.
- **Humans decide (XI)**: no product code before the approval, and nothing starts by itself.
- **Scope (XIII, XVI)**: XIII wants changes of `.github/` in their own pull request.
  [The process](../../docs/process.md) lets a feature that is about such a file bring it, and
  this issue asks for the workflow. No other shared asset and no other feature is changed.
- **Accessible (XVII)**: WCAG 2.2 AA for the link in **Releases**, tested in both themes.
