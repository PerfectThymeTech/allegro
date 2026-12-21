# Implementation Plan: Conversation-records qualification

**Branch**: `copilot/enforce-revision-specific-latency-qualification` | **Date**: 2026-12-20 | **Spec**: [#287](spec.md)

**Input**: [Clarified intent](spec.md#clarifications) at `fe2bb96`, revised for the
`766dcd4` design reviews. Enhanced design for review, not approval.

## Summary

CI proves inactivity. Trusted delivery refuses unqualified activation.
Build and test both controls without changing the runtime or requiring a
passing T065 result to develop them. Keep the existing gate until integrated
proof and owner review (FR-001).

## Technical Context

- Existing Python 3.14 tools, Python 3.15 backend tests, locked uv environments,
  pytest, GitHub Actions and protected Terraform delivery. No new service,
  database, package, permission or environment setting.
- Windows and Linux: five modes × five pairs each, 24 composed turns and
  240 delivered frames per side. Compare median paired p95 increases to
  3 ms/turn (formerly 1 ms; [2026-12-21 decision](spec.md#session-2026-12-21))
  and 0.1 ms/frame independently. No new runtime work per call.
- Cost is limited to existing CI runners and artifact storage. Bound manual
  qualification to one native job per platform with timeouts, no automatic
  retries and limited report retention. Timeout or expiry denies activation.
  Reject new live resource costs while off.
- Store only bounded, content-free qualification reports in Actions. Keep
  plan bytes and manifests in existing private storage. See [decisions](research.md),
  [model](data-model.md), [contract](contracts/qualification.md) and
  [validation](quickstart.md).

## Constitution Check

**Before design:** Constitution v7 II, VIII–XI and XIII require independent
review of the trust decision. This is the dedicated enforcement PR, not
permission to edit #118, change grants or deploy. No review deferral proposed.

**After design:** Use the existing Azure delivery boundary, least privilege,
protected plans and pinned actions (I, VIII, XV). Test refusals first; retain
security scans, publication holds, all required CI and separate code/spec
reviews (IX, XIV–XV). Preserve #118's caller, load and recovery targets (VI);
no changes to call handling, models, UI or audio. Document fixed denial codes
and recovery without sensitive data (II, III, VII). No exception requested.
Runtime, infrastructure/delivery and security/privacy owners must each review
the exact design and resolve blockers **before** human intent approval. Owners
who requested changes on `766dcd4` re-review the revised delta (XIV).

## Project Structure

### Inactive merge (US1, FR-002–004)

Keep `.github/workflows/ci.yml` and `code/tools/scripts/ci.py` running full
checks. Add required tests under `code/tools/tests/` that enumerate all
environments and compare effective inputs, planned effects and retained state.
Treat an environment set on as an activation candidate: require one
environment and a digest pin, and prove its effective delivered setting
without authorization is off with the same zero-effect comparison.
Use #182's actual caller, privacy, loss and Terraform regression suites on
integration. Require revision-linked reconciliation of actual state by the
maintainer; mocks cannot establish it. No exemption if unavailable.

### Qualification and activation (US2, FR-005–009)

**#182 handoff:** T006 can develop the verifier against offline fixtures.
T007 and T009 both require the #118 owner’s reviewed test-only exporter
and passing matching contract tests at the same pinned #182 commit.
Neither PR must merge first. Never parse logs or replace the benchmark,
its correctness checks or either timing assertion with fixture results.

1. `.github/workflows/images.yml` retains the runtime digest receipt after
   existing publish checks. `.github/workflows/records-qualification.yml`
   runs on protected main by explicit request. Isolate native measurement
   jobs from each other, delivery credentials and the trusted verifier:
   `contents: read` only, no `id-token`, environment or shared cache.
   Reuse #182's test via the [paired result contract](contracts/qualification.md);
   `.github/workflows/windows-validation.yml` remains unchanged and is not
   qualification. Require both native jobs and aggregate validation to succeed.
2. `code/tools/scripts/records_qualification.py` validates the candidate,
   trusted run metadata and both results. Use the same decision logic offline
   with doubles, never a fixture option in delivery.
3. `.github/workflows/terraform-app-environment.yml` accepts a separate,
   explicit activation decision from the owner **after** successful verification.
   `.github/workflows/terraform-deploy.yml` passes its binding to
   `code/tools/scripts/terraform_delivery.py`. Check before enabling plans,
   compare the planned effects and recheck the saved plan immediately
   before apply. At both checks independently verify the target runtime's
   full caller reach against the routing scope bound to the qualified
   candidate and owner decision. Unknown reach, narrower approval or
   routing drift blocks delivery. Keep environment reviews and post-apply checks.
   No input switches recording on by itself; the owner's dispatch inputs only
   select a verified result and target.

**Enabling route (FR-003, FR-008).** Activation starts from a reviewed `main`
commit that sets the runtime setting on and pins the image digest for one
environment, an *activation candidate*. Merge CI classifies it, keeps every
required check and proves only that delivery without authorization keeps it
off. Delivery derives the effective runtime setting itself: on only with a
verified result, a current matching owner decision for this delivery attempt
and a matching audience; otherwise off, bound into the saved-plan manifest.
Other deliveries therefore proceed with recording off rather than blocking,
and any delivery to an enabled environment without a new decision returns it
to off. Never turn a refusal into an enabling apply.

The sequence is: (1) the protected qualification run, and a separately
authorized production-representative qualification of the same candidate
against the same limits, from the protected workflow the activation policy
names (follow-up F4; until then activation is refused with `measurements`);
(2) a plan-only
`app_environment` dispatch of the candidate commit (`apply_changes=false`,
which derives off) verifies both qualifications, resolves the audience,
computes the return-to-off proof from a speculative enabled plan it never
applies and publishes the content-free summary; (3) the owner's separate
dispatch selects that summary and rechecks everything at plan and before
apply. Each apply's private manifest records the derived setting and the
audience fingerprint.

*Enabled state and baseline.* An environment is *enabled* while its
runtime's live setting is on, or while the most recent `app_environment`
apply job that reached `terraform apply` recorded on and didn't fully
succeed. The live setting is on when the container app's template or any
revision with traffic weight above 0 has it on, or when the revision list
can't be read or is inconsistent. Delivery reads it with its existing
access in every run. A runtime absent from a readable `app_environment` state and from the
live read is not enabled; a failed read counts as enabled. At plan each run
resolves its *baseline* from earlier runs only and binds it into its saved
plan: the manifest of the most recent earlier `app_environment` apply job
that reached `terraform apply`, found through Actions run metadata, counted
only if it recorded on and the whole job, including the post-apply check,
succeeded. Before apply delivery confirms that no other apply job has
reached `terraform apply` since. A run carrying the current matching
decision (enabling or redelivery) compares the audience at plan and before
apply with its qualification, authorization and, if already enabled, the
baseline, so audience changes go through a stop and a re-activation from
off; after apply it compares with its own manifest. Every other run
(`state`, `bootstrap`, and `app_environment` runs that derive off) compares
with the baseline only. While enabled, no baseline means mismatch, and a
failed enabling apply ends with `drift` and enters the stop path. After
every `app_environment` apply the post-apply check confirms that the active
revision runs the derived setting (and, when on, the authorized digest) with
all traffic; otherwise the run ends with `drift`. While enabled, a plan-only
`expect_no_changes` run passes and reports `records-off-pending` when its
only change is exactly the proven return-to-off difference; any other change
fails as today, so drift checks keep working while recording is on.

**Safe return to off (FR-004, FR-010).** Plan the candidate's enabled and off
configurations against the same current state. Refuse activation with `state`
unless the two plans differ only by the runtime setting changing in place,
and neither deletes, imports, hits `prevent_destroy`, or creates or grants a
records resource. This holds for a first activation with an image change, an
enabled upgrade or rollback and a redelivery with a new decision. The off
change is then the emergency stop: never qualified, and never refused for
audience reasons. When apply was requested and the derived-off plan passes
the existing plan checks, `app_environment` applies it before ending with
any refusal code, even if audience resolution failed; otherwise it ends with
the code and no apply. The stop is a derived-off delivery of `main`; if other changes on
`main` are refused, it is a reviewed commit restoring the candidate's
configuration with the setting off. The runbook's stop step first rejects
pending deployment reviews and cancels queued runs in that environment's
concurrency group, never a running apply, then dispatches the stop. The stop
is complete only when its post-apply check confirms the off revision serves
all traffic; otherwise the runbook re-dispatches it or escalates. #182's single switch, which also
provisions `prevent_destroy` resources and grants, is refused until its owner
separates provisioning from the runtime setting (follow-up F2). #287 doesn't
change #182.

**Fixed audience (FR-008, FR-009).** `.github/records-activation.json`,
owned by @marvinbuss, pins the activation owner's
numeric GitHub ID, the accepted production-representative workflow and
result schema (empty until F4), and every reach source per environment. CODEOWNERS
only requests review of it; its real trust anchor, like
`terraform_delivery.py`'s, is merge control on `main`. T001 records who can
merge to `main` or bypass its rules, and the runbook requires re-review of the
policy before anyone else gains that ability. Enforced code-owner review
would need a separate ruleset PR (owner option). The sources:

- the shared `public_access` setting (ingress and allowed CIDRs);
- `app_environment`: runtime workload audience, role and calling principal,
  permit issuer and current and previous verification key IDs;
- `bootstrap`: virtual network, subnets, NSG, route table and private DNS;
- Entra: app-role assignments to the runtime and to the management editor
  and tester roles, including groups and service principals such as the
  deployment identity, from `code/infra/scripts/identity/Initialize-Identity.ps1`.

Delivery resolves these from the saved plan, Terraform state and the existing
Graph `Application.Read.All` read (as `check_environment.py` does) and hashes
them canonically. Unreadable or unlisted reach denies `authorization`. The
audience is fixed at the granularity of assigned groups and principals: it
covers current and future group members and the federated subjects that
`Set-DeploymentFederation.ps1` adds to a listed identity, which the owner's
decision confirms.
While an environment is enabled or being enabled, every plan and apply of
any root (`state`, `bootstrap`, `app_environment`) recomputes it against the
reference above, and the post-apply check recomputes it once more. Any mismatch, or
unreadable reach, while enabled, at any root or checkpoint, ends with `drift`
or `authorization` and enters the stop path: at
`app_environment` plan the run derives off and applies it; before apply it
refuses the saved enabling plan; `state` and `bootstrap` refuse. In each case the
runbook's next step is an immediate derived-off delivery. A checked-in on
setting that was delivered off doesn't block `state` or `bootstrap`.
Every root (`state`, `bootstrap`, `app_environment`) shares one concurrency
group per environment with `queue: max`, so no other repository writer runs
between the apply-time check and apply and no queued run is cancelled. While the
checked-in setting is on, the identity script refuses role and assignment
changes for that environment. The runbook orders any identity change only
after a reviewed commit turns that checked-in setting off and its delivery
is confirmed live. A change to the policy
file invalidates evidence and decisions.

### Cutover and recovery (FR-001, FR-010)

Run the [pinned rehearsal](quickstart.md) before changing any requirement.
Only after both controls work, independent reviews confirm route coverage
and the #118 owner records any outstanding handoff may that owner move just
the two median assertions to qualification for the inactive increment. The
qualification job still runs both; the verifier's recomputation decides.
The resolution and positive-sample assertions stay in merge CI.
Keep #287 open if enforcement is incomplete. Do not tick T065, weaken SDD
gates or make a handoff here. If either control regresses, block enablement,
restore required timing and reverify before resuming.

Document the two paths in `docs/runbooks/terraform-delivery.md` and link
from `docs/testing.md`. Include the owner, evidence, refusal and recovery
for each. Unknown state or destructive change stops delivery; retain data,
grants and compatible readers. Only a proven non-destructive off plan may
proceed without performance evidence. Never force cleanup. The runbook
states that qualification proves #118's harness criterion for the bound
source, not in-image or live latency. Production-representative qualification
of the same candidate against the same limits is a separately authorized live
operation and a mandatory activation prerequisite (FR-009). The decision confirms the assigned caller groups are
assigned, not dynamic, because delivery can't read group types.

## Review dispositions

Blockers B1–B3 (infrastructure/delivery) and B1 (security/privacy) are
resolved above. Nonblocking notes, by review (R runtime, D delivery, S security):

- **Applied in the contract and tasks:** R-N2 exact median move (T004),
  R-N3 strictly positive durations, R-N4 resolution ≤1,000 ns, R-N5 disabled
  side means recording absent and results are written before the medians
  assert, R-N7 existing caller suites named (T004, T009); D-N1/S-N1 receipt
  digest from the pushed scanned image matching readback, and D-N2/S-N1
  push or dispatch on `main` only (T005, T006); D-N4 post-apply revision
  check (T008); D-N6/S-N6 group granularity and a second required `int`
  reviewer (T001); S-N2 job attribution and measurement job permissions;
  S-N3 numeric owner ID in the policy file; S-N4/S-N5 public records and
  summaries hold only checked-in identifiers, fingerprints, codes and links;
  S-N7 the deployment identity is a listed caller.
- **Plan notes:** R-N6 and S-N6 above. D-N3: the configuration fingerprint
  covers both the variable slice (`configuration_sha256`) and the runtime's
  effective settings. Plan-time unknowns deny, and a permit key is a reach
  source, so rotating one while enabled returns recording to off; resume by
  re-activation from off.
- **Follow-ups (owner @marvinbuss):** F1 (R-N1): the #118 owner adds a #118
  task for the test-only exporter and its contract tests, reviewed by a
  runtime reviewer other than its author, before T007. F2 (D-B1): the #118
  owner separates records provisioning from the runtime setting before any
  activation; #287 refuses the combined switch meanwhile. F3 (D-N5): a
  scheduled read-only audience reconciliation while any environment is
  enabled, before first activation. Until then T001 must show who can change
  directory assignments outside the identity script, and the next delivery
  recheck is the backstop. F4 (2026-12-21 decision): the #118 owner defines
  the production-representative qualification run (environment, workload,
  result schema and its own authorization and reviews) and, in one reviewed
  change, adds its format-specific verifier, tests, protected workflow and
  activation-policy entry before first activation. Per the [Q1 answer](spec.md#session-2026-12-21)
  that workflow may turn recording on only in an isolated test deployment
  (Constitution VIII), never a checked-in environment, binding the
  candidate's digest and configuration fingerprint as inputs. #287 builds
  only the refuse-only gate and its interface.
