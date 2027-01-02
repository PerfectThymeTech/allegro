---
feature: 747-prepare-more-stages
gate: clarify
round: 1
status: answered
presentation_id: M747A
---

# Open questions: clarify round 1

Two decisions are yours. Answer both in one comment on the pull request, for example:
`@copilot M747A Q1: A, Q2: yes`. With `yes` you accept the recommendation.

The check of your proposal showed that sharing saves very little money:

| What | Costs each stage that has its own |
| --- | --- |
| Name zones (private DNS), 10 zones at 0.50 USD | 5 USD a month |
| Storage for the Terraform state | 0.04 USD a month for each GB, plus the requests. The state is far smaller than 1 GB |

These are list prices from 2027-01-02, for the storage in Sweden Central. So the decision is mainly about
security and about what fails together. I agree with the other rows of your table: images are shared, and
everything else is separate.

## Ready

## Q1: Shared state account

**Question:** Which stages may keep their Terraform state in a shared account, and in whose?

**Recommended:** Option A, because production then doesn't depend on a test stage, and nothing has to be moved.

Why it matters: the only account today belongs to `int` and is in its subscription. The state can contain
secrets, such as the key for the sign-in. Each stage would get its own containers and rights, but whoever
manages the account of `int` could give themselves access to all of them. If the account fails, no stage in it
can be deployed. Running stages go on.

| Option | Description |
| --- | --- |
| A | Test stages such as `tst` share the account of `int`. Production gets its own |
| B | All stages share the account of `int`, also production, as in your table |
| C | `int` keeps its account. All new stages, also production, share a new one in a subscription that belongs to no stage. Somebody has to own this extra subscription |

Covers: [FR-002, FR-006 and FR-007](spec.md#functional-requirements)

## Q2: Shared name zones

**Question:** Which stages may share the private DNS zones of `int`?

**Recommended:** Option A, because 5 USD a month is a small price for keeping test and production apart.

Why it matters: each deployment writes the addresses of its database, Key Vault and models into the zones. For
that, Azure normally gives it the right to change the whole zone. With shared zones, a mistake in a test stage
could delete or redirect the names of production, and production would lose its data, secrets and models. Separate
networks don't prevent this.

| Option | Description |
| --- | --- |
| A | Test stages such as `tst` share the zones of `int`. Production gets its own |
| B | All stages share the zones of `int`, also production, as in your table. It saves 5 USD a month more than A |
| C | Every stage gets its own zones. The Terraform code can still use shared ones through values, as the issue asks, but the document advises against it |

Covers: [FR-003, FR-006 and FR-008](spec.md#functional-requirements)

## Answers

@marvinbuss answered in [this comment](https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8307830708):

- Q1: A. Test stages share the account of `int`. Production gets its own.
- Q2: A. Test stages share the zones of `int`. Production gets its own.
- The three assumptions below are right.
- The two prices go into the document. At most 200 new lines of Terraform without its tests, and one document
  with one checklist. If more is needed, the values for the shared state account are left out first.

## What I assume without asking

Say so in the same comment if one of these is wrong:

- The example for `tst` is stored where no deployment can select it, and the checks run on it in every pull request.
- Costs are list prices, not the measured costs of `int`. Durations that nobody has measured are marked as estimates.
- Console v2, the quality checks and recordings stay allowed only in `int`, because reviews for them are still
  open, for example [#297](https://github.com/PerfectThymeTech/allegro/issues/297). The page **Releases** needs
  Console v2. So a version can't be moved to `tst` with it until that is allowed there. The document and the
  checklist say this.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:73b6694d520b6bcbf3ae7aebdb8887ee2a9971ab", "presentation_id": "M747A", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
