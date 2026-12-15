# Research: verifying the deployed images (#104)

## Which reference is authoritative?

**Decision.** Join each `runtime` and `management` entry in the reviewed
`app_environment.container_apps` to the manifest by key. Build the reference
from the file's `image` just as the [Terraform module](../../code/infra/terraform/modules/container-app/main.tf)
does. Compare the host before the first slash without regard to case, and
the entire remainder literally. Keep the original spelling for diagnostics.

**Why.** [The manifest](../../code/infra/terraform/app_environment/outputs.tf)
exports a version but not a repository. The [checker](../../code/tools/scripts/check_environment.py)
already loads the reviewed file. The module deploys one application container.
Neither a second Terraform output nor a registry lookup is necessary.
Hard-coding the organization would break other environments and rollback.

## Which revisions receive traffic?

**Decision.** Read the app and the unfiltered [List Revisions collection
(2024-03-01)](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps-revisions/list-revisions?view=rest-resource-manager-containerapps-2024-03-01)
through the existing ARM client. Read all pages. A positive
`properties.trafficWeight` identifies a revision assigned app ingress traffic;
test activity and health **after** selection. Use its immutable template, not
the app template. Use the named revision GET already used by `revision_state`
when a serving row lacks details, or for the newest reason on failure.

**Why.** The module asks for `Single` and routes to latest. [Azure's rollout
description](https://learn.microsoft.com/en-us/azure/container-apps/revisions#revision-modes)
explicitly leaves traffic on the old revision after a failed update. Desired
ingress, `latestRevisionName`, replica count and activity alone cannot prove
which revision has traffic. Filtering on activity would hide an inconsistent
inactive recipient. The module defines no separate label routes.

**Evidence limit.** [Container Apps Get](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/container-apps/get?view=rest-resource-manager-containerapps-2024-03-01)
rules out configuring revision weights in `Single` mode. The list schema
describes reported weight but its example is not a guarantee for `Single`.
Do not assume a missing weight means zero or that the newest revision serves.
After separate approval, implement T010 against the documented shape.
The [one-time maintainer check](quickstart.md#t015-one-time-compatibility-check-before-merge)
is mandatory at T015 before merge, not before T010. No live Azure result
is claimed here.

## What bounds the rollout and diagnostics?

**Decision.** Keep the existing monotonic clock, sleep injection, ten-second
cadence and latest-health predicate. Store one deadline on the per-run
context. Cap sleeps at the remaining time and poll both apps in rounds.
An app with a terminal failure leaves the retry set immediately.

**Why.** A second timer could double the wait; serial waits could starve the
second app. The check order in `CHECKS` already places the two steps together.
Avoid copying raw responses into the report: the [deployment job](../../.github/workflows/terraform-deploy.yml)
publishes it in the job summary and templates include settings. Preserve
safe platform reason codes such as `ImagePullBackOff` and the existing
state fallback rather than relaying arbitrary error text.
