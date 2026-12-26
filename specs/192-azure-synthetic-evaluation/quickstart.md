# Validate the evaluation services (increment 1)

Every command here runs offline. None needs credentials. The deferred
execution checks are preserved at
[`97b17a90`](https://github.com/PerfectThymeTech/allegro/blob/97b17a90/specs/192-azure-synthetic-evaluation/quickstart.md).

## Offline checks

Run from the repository root:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

To run only the focused Terraform tests, from
`code/infra/terraform/app_environment` after `terraform init -backend=false`:

```bash
terraform validate
terraform test -filter=tests/synthetic_evaluation.tftest.hcl
```

Expected: every run passes. The focused file covers:

- absent configuration;
- provisioning on existing state, then teardown by removal;
- the account and deployment settings;
- the 63- and 64-character labels;
- the closed schema: missing, unknown and wrongly typed attributes;
- each other validation and evidence rule.

The delivery tests cover the deletion exception:

```bash
uv run --project code/tools --locked pytest code/tools/tests/test_terraform_delivery.py -k removable
```

## Inactive comparison

Compare the increment with `main`:

1. No checked-in environment file sets `synthetic_evaluation`:
   `git grep -n synthetic_evaluation -- code/infra/environments` prints
   nothing.
2. Every resource in `synthetic_evaluation.tf` uses `count` or `for_each`
   on the object, and `evaluation_services` is null without it
   (`off_when_omitted`).
3. `existing_omitted_state` and `teardown_by_removal` leave the existing
   resources unchanged.

## Enable (separately authorized)

Before the first apply:

- The three deferred domain reviews cover the revision, and their findings
  are resolved.
- #250, #251 and #300 still apply.
- An authorized person approves the apply.

To enable:

1. Collect the five evidence items from their owners (data model). Every
   item must be observed within 30 days. Set `sizing.observed` last.
2. Add the object to the `int` app environment file in a reviewed pull
   request.
3. Run the existing delivery plan. In the private plan, check that only the
   evaluation resources are added.
4. Apply the saved plan through the protected environment. The environment
   check verifies the new private endpoints.

## Teardown

1. Remove the object in a reviewed pull request.
2. Plan. Confirm that the plan deletes only the six evaluation addresses
   and changes nothing else.
3. Apply the saved plan.

To change an account name, tear down first, then enable with the new name.

## Handoff to #252

#252 reads `evaluation_services`. It adds its own identity and role
assignments in its own reviewed change. The protected execution path and
the live T033 qualification remain open under #192 and #252.
