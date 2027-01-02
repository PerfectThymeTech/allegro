---
feature: 747-prepare-more-stages
gate: analyze
round: 3
status: open
presentation_id: M747B
---

# Open questions: analyze round 3

The design is ready except for two decisions. Answer both in one comment on the pull request, for example:
`@copilot M747B Q6: yes, Q7: A, the issue is #800`. With `yes` you accept the recommendation.

Your limits hold: the trial needs **85 new lines** of Terraform without tests, of the 200 allowed, and the plan
of `int` is the same before and after. The [plan](plan.md#lines-for-each-file) has the lines for each file.
Nothing is built in the repository yet. After your answers I finish the design and then ask only for your
approval.

## Ready

## Q7: Issue for the later reviews

**Question:** Which issue records the security, access and cost reviews that are due before the first stage shares? (F7, CRITICAL)

**Recommended:** Option A, because nobody then has to review a stage that may come much later.

Why it matters: sharing changes which stage can reach what. For that, the constitution (Principle X) asks for a
review by the owner before the approval. You may put it off, because no stage uses the new values yet. But
then an issue has to record it, and I found none about creating a stage.

| Option | Description |
| --- | --- |
| A | You open an issue and name its number. I can't open issues. Title: *Create the stage tst*. Text: *Before tst shares the state account or the name zones of int, the owner reviews security, access and cost of the design in #747.* |
| B | You review the design now, and no issue is needed. What to read: [What sharing opens up](plan.md#what-sharing-opens-up), five rows. Write your result in the answer |

Covers: [Constitution Check](plan.md#constitution-check)

## Q6: Check of the shared account

**Question:** Who checks the settings of the shared state account before a test stage is deployed? (F5, HIGH)

**Recommended:** Option A, because the settings belong to `int`, and the test stage gets no right on the account.

Why it matters: before every plan, the delivery script reads the settings of the state account, for example that
access with keys and public access to files are off. A test stage has rights only on its two containers, so this step
would be refused, and the stage couldn't be deployed.

| Option | Description |
| --- | --- |
| A | Only `int` checks the account, before each of its own plans. The test stage checks just its two containers. If somebody changes a setting by hand, the next plan of `int` finds it, not that of the test stage. 2 more lines of Python, tried in the trial |
| B | The test stage also gets the right *Reader* on the account. It can then see the settings, but no data and no keys, and checks them itself. That is one more right for each stage, about 8 more lines of Terraform, and an exception in FR-002 |

Covers: [FR-002](spec.md#functional-requirements)

## What I decided myself

Say so in the same comment if one of these is wrong:

- **Q8**: `tst` gets a small role of its own for the name zones, not the built-in one. It can't change or delete names
  of `int`. It could still remove the link between the zones and the network of `int`. Only creating `tst` can
  prove that the role is enough.
- One identity can't be named for two stages, because it would reach the state of both.

## Presentation record

```json
{"gate": "analyze", "revision": "commit:4825ca2afdec2640a1592baa61059ef1476395b8", "presentation_id": "M747B", "ready_ids": ["Q6", "Q7"], "prior_ids": ["M747A"], "scan": {"pass": 3, "finding_ids": ["F5", "F7"]}}
```

# Earlier round: clarify 1, answered

The [full list](https://github.com/PerfectThymeTech/allegro/blob/36e35be6755413dc8f31d94ffac04b399d8197ca/specs/747-prepare-more-stages/questions.md) had these answers of @marvinbuss in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8307830708):

- Q1: A. Test stages share the account of `int`. Production gets its own.
- Q2: A. Test stages share the zones of `int`. Production gets its own.
- The three assumptions are right: the example for `tst` can't be deployed and is checked in every pull request,
  costs are list prices and unmeasured durations are estimates, and Console v2, quality checks and recordings
  stay allowed only in `int`.
- The two prices go into the document. At most 200 new lines of Terraform without its tests, and one document
  with one checklist. If more is needed, the values for the shared state account are left out first.

```json
{"gate": "clarify", "revision": "commit:73b6694d520b6bcbf3ae7aebdb8887ee2a9971ab", "presentation_id": "M747A", "ready_ids": ["Q1", "Q2"], "prior_ids": []}
```
