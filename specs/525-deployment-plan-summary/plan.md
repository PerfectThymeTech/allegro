# Implementation Plan: The approver sees what a deployment changes

**Branch**: `copilot/bug-fix-deployment-approver-view` | **Date**: 2026-12-29 | **Spec**: [#525](spec.md)

## Summary

The plan step already reads the plan as JSON to count and check its changes. A new
function turns the same JSON into a short text, and the script appends it to the job
summary. It takes only addresses, kinds of change and names of settings from the plan.
The checks, the total and the workflow stay as they are.

Rationale: The script is the only place that sees the plan, and it already decides what may become public. Building the text there from a few permitted facts keeps every value out by design, and no shared workflow file has to change.

Checks: The new tests in `code/tools/tests/test_terraform_delivery.py` fail before the change and pass after it, the existing tests of the delivery pass unchanged, and `ci.py check`, `ci.py test`, Project checks and CodeQL pass.

Evidence: {"track":"high-risk","reason":"intentChanged, security","required":["spec","ledger","scope","expected outcome","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Python 3.14 with its standard library in `code/tools`, pytest, Ruff and the other checks
of `ci.py`; Terraform 1.17.2 and its documented JSON format; GitHub's job summary. No
new dependency, setting, stored data or workflow input. Language, framework, hosting
and storage stay as they are.

## Design

**The text (FR-001 to FR-004, FR-009).** `plan_summary(document, stopped="")` returns
Markdown. For a plan with 9 new objects, one replacement and one update, it starts so:

````text
10 to add, 1 to change, 1 to destroy

1 object is replaced. It counts as one to add and one to destroy.

Outputs that change: 1

**Replaced (1)**

```text
module.model_access.azurerm_cognitive_deployment.text
```

**Added (9)**
````

A changed object also names its settings, for example
`module.data_store.azurerm_cosmosdb_account.this: backup, tags`.

- The order is destroyed, replaced, added, changed, as in FR-002. Kinds without an
  object are left out. A plan without any change says "No changes." below the first line.
- Reads and unchanged objects aren't listed.
- The names are the keys of the first level whose value differs between `before` and
  `after`, or that hold `true` at any depth in `after_unknown`. An empty nested block
  there means nothing. The function compares values and never writes one. It shows only
  plain names (`[a-z][a-z0-9_]*`). If no setting differs, the address stands alone.
- Each address stands on its own line in a code block, where Markdown and HTML have no
  meaning. Characters that can't be printed, such as line breaks, become `?`, so an
  address can't end the block. An object without an address is listed as `(no address)`.
- The text stays below 900,000 bytes, because GitHub allows 1 MiB for a step. The counts
  are always complete, and a last line says how many addresses are left out.

**When it is written (FR-005, FR-006).** `deliver()` changes only in its plan branch:

- **Stored plan**: the text is written after the plan is stored. So numbers without a
  mark always belong to a plan that can be approved.
- **Stopped plan**: `plan_changes()` or `expect_no_changes` raises its reason code as
  today. The text is written first, with a second line such as
  "Stopped: `terraform_unexpected_changes`. This plan was not stored and can't be
  applied." Then the same error goes on. Only these fixed codes are written, never the
  text of another error.
- **Plan that can't be interpreted**: only the stopped line, without numbers.
- Without `GITHUB_STEP_SUMMARY`, or if the file can't be written, nothing else changes.
  Apply and the local creation of the state storage write no text.

`plan_changes()` isn't touched, so the existing `changes` value still counts a
replacement once and includes outputs. The JSON result, the hashes and the reason codes
don't change either.

**Documentation (FR-008).** The runbook of the delivery describes the text, what it
leaves out, the difference to `changes`, stopped plans, and what to do if a value ever
appears. The description at the top of the script says in one sentence what is public.

Diagram: In the flow "What a run does", the plan step also leads to a new box "Job summary: numbers, addresses and names of changed settings". The reviewer reads this box and the private plan before the approval.

Diagram index: The diagram keeps its place in `docs/runbooks/terraform-delivery.md`, so no index changes.

The threat table in `docs/security.md` gains one row for the public summary.

The [research](research.md) has the sources and rejected alternatives, and the
[data model](data-model.md) lists what may become public.

## Risk and delivery

Impact: Everyone can read the addresses and names of settings of each new plan of `state`, `bootstrap` and `app_environment`. The addresses are in the public code and variable file already. New is which objects change, and when. Who may plan and approve, the encrypted plan and the blocking rules don't change.

Rollout: The merge deploys nothing. The first run of a Terraform workflow from `main` afterwards uses the new text. Start with a plan of `app_environment` in `int` without apply.

Success and failure checks: Before the merge, the tests use a plan with marked values and marked names inside settings, and find none of them in the summary or the log. In the first run, the numbers match the private plan and the list has only addresses and names of settings. A failure is a value in the summary, a missing list or different numbers.

Recovery: Revert the commit; no data or infrastructure needs to be restored. If a value ever appears, delete the workflow run, which removes its summary, replace the value if it is a secret, and revert. Until then the reviewer reads the private plan as today.

## Threats and cost

| Threat | Answer | What remains |
| --- | --- | --- |
| A value from the plan becomes public | The function writes only the facts in the [data model](data-model.md); tests mark values and look for them | A provider that used a value as a first-level name. No provider here does |
| An address or name changes the layout or adds a link | Code blocks, `?` for characters that can't be printed, plain names only | None known |
| The approver trusts wrong or cut numbers | Complete counts, a note about left-out addresses, no numbers for a plan that can't be interpreted | The private plan stays the authority |
| An attacker learns when something changes | The addresses are public already, and the runs with their times too | Which objects change is new. The maintainer decided this in #525 |

Cost: none. No resource, model call or longer run.

## Constitution Check

Checked before and after the design; no violations.

- **II**: only permitted facts leave the script. Sensitive and ordinary values are
  treated alike, so a missing mark on a value can't expose it.
- **III**: the runbook with its diagram and the threat table change in the same commit as
  the code.
- **VIII**: the plan is still never committed or logged. The list helps the reviewer, who
  still reviews the exact private plan. No infrastructure changes.
- **IX**: the tests are committed and seen to fail before the change.
- **X**: Standard is proposed, and the approver decides. No right or trust changes, the
  script reads the plan already, no value leaves it, and a revert undoes the change. The
  harness asks for high-risk evidence because the output is public, so threats, failures,
  cost and recovery are above. If the approver counts it as changed handling of sensitive
  data, it is Enhanced and needs an independent review of the design first.
- **XI, XIII, XIV**: a person approves before any test or code. No shared asset changes.
  Separate agents review it, and a person merges it.
- **XVI**: two small functions in the existing script, no new module or dependency.
- Not affected: I, IV to VII, XV, XVII, XVIII. XII is retired.

## Project Structure

```text
code/tools/scripts/terraform_delivery.py      # the text and its writing
code/tools/tests/test_terraform_delivery.py   # new tests
docs/runbooks/terraform-delivery.md           # description and diagram
docs/security.md                              # one row in the threat table
```
