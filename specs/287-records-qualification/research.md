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

## Use the amended #118 budget

On 2026-12-21 @marvinbuss accepted the #182 recommendation. The amendment
sets **3 ms** per turn, keeps 0.1 ms per frame and
the load, reliability, loss and parity rules, and makes production-representative
qualification mandatory before activation. Whether #182 meets the new
budget stays #182's evidence; it doesn't change these controls.

**Decision:** The verifier uses 3,000,000 ns per turn; for integer
nanosecond deltas `d / 1e6 <= 3` exactly when `d <= 3_000_000`, so it still
decides like #118. The harness qualification runs on GitHub-hosted runners,
not the deployed image, so it can't stand in for production. Activation
additionally needs a production-representative result for the same digest
and configuration from a protected run named in the activation policy.
#118's owner defines that run (plan F4); until then delivery refuses
activation with `measurements`. Rejected: accepting an owner-attested link,
which trusted delivery can't verify.

## Name the provisioning route

F2 separates the records set from the runtime setting, but FR-003 allowed no
provisioning while off, so a commit that provisions `int` would fail CI
forever ([delivery re-review B4](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930722231)).

**Decision:** Treat it like the enabling route. A provisioning candidate
adds only the set the activation policy declares, with the runtime off and
the audience unchanged. Delivery creates no declared member unless
the owner's separate decision covers the attempt, because
the role assignment expands privileges (Constitution VIII). Rejected:
letting the activation decision provision, which recreates the combined
switch B1 refused.

## Stop without repairing the records set

If a declared grant disappears while recording is on, the full derived-off
plan recreates it, which needs a provisioning decision, so a refusal would
trap the stop ([delivery B6](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943605225)).
Turning the provisioning setting off instead plans to destroy the remaining
members and hits `prevent_destroy`.

**Decision:** While enabled, stop with a plan limited to the runtime
(`-target`) and leave the set as found; recovery is a later provisioning
decision. A disposable local rehearsal (Terraform 1.17.1, no cloud, one
`prevent_destroy` member deleted) confirmed it: the full plan listed the
missing member as a create, provisioning off failed, and the runtime-only
plan listed no member, applied one change and left the member absent, and
the next full plan still showed it missing. When the runtime instead had
`depends_on` for the module holding the set, the runtime-only plan listed
every member and planned to recreate the missing one.
[#182's runtime](https://github.com/PerfectThymeTech/allegro/blob/d758e53f30de6b06092bdccb173afb2cfc8a76c3/code/infra/terraform/app_environment/container_apps.tf)
has that dependency on `module.data_store` today, so F2 must remove it and
the return-to-off proof checks it. T008 repeats the cases offline with the
pinned Terraform version. Targeting is only for this stop: Terraform warns
against routine use because the plan is deliberately incomplete, and the run
still ends with `state`. Rejected: recreating the grant during a stop, which
expands privileges without a decision; and one provisioning input per
member, which adds interface and still changes grants in place.

## Bind production-representative results to what ran

An isolated deployment can't share a checked-in environment's backend,
identities or endpoints, so its configuration fingerprint can never equal the
candidate's; equality would mean echoed inputs ([delivery B5](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930722231),
[runtime R2-N1](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930675992),
[security N6](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930743759)).

**Decision:** Compare the observed running digest and a fixed projection of
performance-relevant settings, and check observed isolation evidence. Policy
entries name the target and verifier; normal delivery refuses the target.
Require Linux, the deployed image's platform, in all five modes, keeping the
accepted coverage; this may make F4 harder because failure modes need fault
injection against real services. Activation keeps the full candidate binding.
Timing alone could pass while the enabled side loses records or changes
caller output, and an unread disabled side could run a smaller or different
deployment and inflate or hide the delta ([runtime B1, B2](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943593389)).
So reuse the producer contract's per-pair rules unchanged and observe both
sides of every pair, allowing only the recording setting to differ.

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
controls resources and the runtime: in #182 `records_enabled` sets
`CALLER_RECORDS_ENABLED` and creates the records container, stored
procedure, role definition and assignment with `prevent_destroy`, so turning
it off after activation can't plan. Refuse combined provisioning/activation
and destructive disablement; don't remove protection to make rollback pass.

**Decision:** Make a proven return to off an activation precondition. The
candidate's enabled and off configurations, planned against the same current
state, may differ only by the runtime setting changing in place. That refuses #182's
single switch until provisioning is a separate inactive step (plan F2), and
leaves the inverse of the one setting as an emergency stop that no control
refuses. Live staging remains a prerequisite for any actual activation, not
a new capability in #287.

## Name the enabling route and fail closed

The flag is a checked-in variable and no dispatch input may switch it on,
so a reviewed `main` commit is the only enabling route. An unscoped "off in
every environment" test would make that commit fail CI forever.

**Decision:** CI classifies such a commit as an activation candidate, keeps
every check and proves only that delivery without authorization keeps it
off. Delivery derives the effective setting, so an enabled commit without a
current decision delivers off instead of blocking unrelated fixes. Rejected:
refusing every delivery until the commit reverts, which blocks security fixes.

## Keep the audience fixed while recording is on

Reach to the runtime is set in three places on `main`: the shared
`public_access` setting and `app_environment` (workload audience, role and
principal, permit issuer and keys including `previous_public_keys`), the
`bootstrap` root (network, NSG, route table, DNS), and Entra app-role
assignments made by [`Initialize-Identity.ps1`](../../code/infra/scripts/identity/Initialize-Identity.ps1)
outside Terraform. With `0.0.0.0/0` ingress in `int`, roles and permits are
the access control. Delivery's identity already holds Graph
`Application.Read.All`, and [`check_environment.py`](../../code/tools/scripts/check_environment.py)
already reads `appRoleAssignedTo`, so no new grant is needed. The deploy
concurrency group is per root, so `bootstrap` could run between an
`app_environment` check and apply.

**Decision:** One activation policy file lists the sources and the owner's
numeric ID; its trust anchor is merge control on `main`, since CODEOWNERS
only requests review. Recompute the audience on every plan and apply of any
root while enabled or enabling; share one
concurrency group per environment; make the identity script refuse changes
while the checked-in setting is on. Mismatch returns recording to off or
refuses. Rejected for now: a scheduled reconciliation (plan F3) and reading
group types, which needs a new Graph permission.

**External boundary:** Source inspection cannot establish actual cloud
permissions, state or enforcement outside the repository. Infrastructure
owners must demonstrate exclusive control over every write path or a
matching independent denial. An unknown route blocks cutover. No live
inspection, environment change or grant is proposed here.
