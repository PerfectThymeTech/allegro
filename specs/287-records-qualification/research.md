# Design decisions for #287

Baseline: [main at 4dea47d](https://github.com/PerfectThymeTech/allegro/tree/4dea47ddc3e42cad5a846dc9fed4a03bad9bfdad)
and [#182 at d758e53](https://github.com/PerfectThymeTech/allegro/tree/d758e53f30de6b06092bdccb173afb2cfc8a76c3).
These are inspected inputs, not an integration result or a qualification.

## Keep the caller workload together

The [paired test](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/code/backend/tests/load/test_record_capacity.py#L1021-L1162)
checks events, submissions, real delivery, queue drain, recovery and loss
before the two median assertions. Its [loss reconciliation](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/code/backend/tests/load/test_record_capacity.py#L221-L271)
counts logical losses, not failed write attempts. [Full CI](../../code/tools/scripts/ci.py)
runs the backend suite without a marker filter. Dropping the test, parsing
its printed summary or using the quick tier would lose evidence.

**Decision:** [Pass 1, Q2](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7897162613)
assigns the test-only exporter and matching contract tests to #118 on #182.
The inspected `d758e53` prints summaries; it is not the required producer
pin. T006 can use fixtures, but T007 and T009 need the reviewed revision
and test evidence in the [rehearsal](quickstart.md). Keep both timing
assertions. Do not copy or patch the workload or infer readiness from
missing files. A synthetic pass demonstrates the decision logic only.

## Bind the deployed image, not just the checkout

[Publishing](../../.github/workflows/images.yml) builds from source, scans,
pushes a commit tag and [reports its digest](../../code/tools/scripts/verify_published_images.py).
The [environment](../../code/infra/environments/int/int.tfvars.json) can pin
an older image. A tag, dispatch input or delivery SHA alone cannot identify
the bytes tested. Preserve the publisher's verified runtime digest as a
machine-readable receipt. Require proof of the publishing run and a digest
pin for enabling. No retroactive receipt for an existing tag.

**Decision:** A protected-main qualification run measures the published
source on both native platforms, not a Linux image pretending to run on
Windows. Bind its results to the publisher receipt and the separately
reviewed deployment revision. Use the existing Actions read access in
delivery; reject unverifiable provenance rather than add a signing service,
new credential or grant. Keep PR rehearsals outside that trust boundary.

## Check actual effects twice

[Delivery](../../code/tools/scripts/terraform_delivery.py) already binds
the private saved plan to inputs, source, run, attempt and a one-day window.
[Environment review](../../docs/runbooks/terraform-delivery.md#protection)
does not name a caller audience or establish the activation owner's intent.
Require an explicit owner decision after successful qualification, in addition
to the existing independent plan and apply reviews. Verify again before apply:
a workflow-only check misses direct script calls and drift.

The [inactive runbook](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/docs/runbooks/conversation-records.md#inactive-increment-hold-before-deployment)
keeps metadata separate from test audio. The same metadata switch currently
controls resources and the runtime. Refuse combined provisioning/activation
and destructive disablement; don't remove protection to make rollback pass.
Live staging and safe independent runtime disablement remain prerequisites
for any actual activation, not new capabilities in #287.

**External boundary:** Source inspection cannot establish actual cloud
permissions, state or enforcement outside the repository. Infrastructure
owners must demonstrate exclusive control over every write path or a
matching independent denial. An unknown route blocks cutover. No live
inspection, environment change or grant is proposed here.
