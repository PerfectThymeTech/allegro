# Research: The approver sees what a deployment changes

Read on 2026-12-29 in the code of `main` at `ca54125` and in public documentation. No
private plan was opened.

## Facts

- **Terraform's format.** [The JSON of a plan](https://developer.hashicorp.com/terraform/internals/json-format)
  has one entry per object with `address` and `change`. A replacement is
  `["delete", "create"]` or `["create", "delete"]`. `before` and `after` hold values.
  `after_unknown` marks what is known only after the deployment with `true` and omits
  known values, but an empty nested block can stay.
- **Names of the first level.** The first level of `before` and `after` follows the
  provider's schema, so its names are in the provider's public documentation. Deeper
  levels can hold names that we choose, such as the name of a tag.
- **GitHub's summary.** [A step may write 1 MiB](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands).
  Above that the upload fails, but the job doesn't. Deleting the run deletes its summary.
- **Addresses.** The keys in the addresses are fixed names in `code/infra/terraform` or
  come from the public variable file. The only identity among them is in
  `code/infra/environments/int/int.tfvars.json` already.
- **The existing total.** `plan_changes()` counts a replacement once and adds the
  outputs. That is why 41 can't be compared with "9 to add, 5 to change, 0 to destroy".

## Decision: build the text in the script from permitted facts

The function takes only the address, the actions and the names of the first level.

Alternatives considered:

- **Show Terraform's own text without the sensitive values.** It would still contain
  every value that nobody marked as sensitive.
- **Use Terraform's line "Plan: 9 to add…".** It has no addresses, and the script hides
  the tool's output on purpose.
- **Build the text in the workflow.** The plan would have to leave the script, and the
  workflow is a shared asset that needs its own pull request.
- **Let `plan_changes()` return the lists.** Three callers and many tests depend on its
  total, and it stops at the first blocked object. The list must be complete then too.

## Decision: write the text after the plan is stored

Otherwise the summary could show numbers for a plan that nobody can approve, because
storing it failed. A stopped plan is never stored, so its text is written at once and
marked.

## Decision: a code block with one address per line

Alternatives considered:

- **A table or list.** Addresses contain `_`, `[` and `"`, which would need escaping for
  Markdown and HTML. In a code block only characters that can't be printed matter.
- **Collapsed sections.** They hide the surprise that the approver should notice.

## Decision: also name settings whose new value is known only later

Without them, an update that is caused only by such a value would show no reason. This
is agent decision Q4 in the [spec](spec.md#clarifications).

## For the follow-up issue

A repeat planned 0 changes on 11 November and 28 on 24 November 2026. The new list shows
the objects and the names of their settings after the next plan from `main`.
