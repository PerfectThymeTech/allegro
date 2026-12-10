# Implementation Plan: Publish images under the PerfectThymeTech organization

**Branch**: `copilot/fix-publish-images-permission-issue` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/098-fix-image-publish-path/spec.md`

## Summary

**Publish Images** fails because it pushes to `ghcr.io/marvinbuss/caller-ai/<image>`, which belongs to the former
owner account. The fix changes the image path to `ghcr.io/perfectthymetech/allegro/<image>` (clarified Q1) in every
place that names it: the workflow's `IMAGE` variable, the allow-list of `verify_published_images.py` and its tests,
the int environment file (keeping its pinned tag, clarified Q2), the Terraform tests and module example, and the
docs. A tested administrator script copies the int-pinned tags from the old path to the new one with unchanged
digests (FR-010); the runbook describes its use. No new dependencies or stored credentials are added.

## Technical Context

**Language/Version**: Python 3 (tooling in `code/tools`, uv-managed), GitHub Actions YAML, Terraform 1.17 (HCL, JSON tfvars), Markdown

**Primary Dependencies**: existing only: `httpx` (registry checks), `pytest`, `PyYAML` (workflow contract tests), Terraform test framework

**Storage**: GitHub Container Registry (GHCR) packages; no application data

**Testing**: `pytest` in `code/tools/tests` (published-image contracts, workflow contract), `terraform test` for `app_environment` and `modules/container-app`, environment-file validation; all run by `code/tools/scripts/ci.py check|test`

**Target Platform**: GitHub Actions `ubuntu-24.04` runners, Azure Container Apps (int) pulling public GHCR images

**Project Type**: CI/CD and infrastructure configuration fix in an existing web-service repository

**Performance Goals**: N/A (publication time unchanged)

**Constraints**: GHCR paths are lowercase; the workflow keeps `permissions: contents: read, packages: write` and only `GITHUB_TOKEN`; tag immutability requires no overlapping publishers for the same tag (FR-002); nothing is deleted under either path (FR-008)

**Scale/Scope**: 2 images; 1 one-time scripted registry copy

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Result |
| --- | --- | --- |
| II Security-First | Publishing still uses only the short-lived workflow token with `packages: write`; no personal token in CI. The one-time copy uses a maintainer's own short-lived sign-in, never stored in the repository. The verifier allow-list narrows to the new path only (FR-004). | Pass |
| III Documentation | `docs/containers.md`, `docs/runbooks/image-publishing.md`, `docs/runbooks/terraform-delivery.md` updated in the same change; the one-time copy is listed in the administrative steps table with its owner and the flow is shown below. | Pass |
| VIII Terraform IaC | The registry copy is a version-controlled, tested administrator script, with preview, idempotency, rights, inputs, verification, recovery and owner documented. | Pass |
| IX / XII Tests | Regression tests are written first and fail without the fix: the verifier accepts the new path and rejects the old path; the workflow contract asserts the new `IMAGE`. Terraform tests and environment validation run with the new path. | Pass |
| X Spec before code | Bug spec `specs/098-fix-image-publish-path`, restores FR-009 of 008 and FR-036 of 004; supersedes the image-path part of FR-011 of 008 without editing that directory. | Pass |
| XIII One feature | Only this feature directory is edited under `specs/`; `.github/workflows/images.yml` is changed because the bug is in it (behavior of what the repository publishes), not as a harness change. | Pass |
| XV Supply chain | No new actions or dependencies; existing SHA pins untouched. | Pass |
| XVI Simplicity | String-level path change plus a focused administrator script; alternatives rejected in [research.md](research.md). | Pass |

Post-design re-check: unchanged, all pass.

## Project Structure

### Documentation (this feature)

```text
specs/098-fix-image-publish-path/
├── spec.md
├── plan.md              # This file
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── published-image-reference.md
├── gates.md
├── questions.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
.github/workflows/images.yml                                   # IMAGE env -> new path
code/tools/scripts/verify_published_images.py                  # IMAGE allow-list -> new path only
code/tools/tests/test_verify_published_images.py               # regression tests (new accepted, old rejected, workflow IMAGE)
code/tools/scripts/copy_int_images.py                           # previewable, idempotent administrator copy
code/tools/tests/test_copy_int_images.py                        # copy preflight and recovery tests
code/infra/environments/int/int.tfvars.json                    # runtime/management repository -> new path, same tag
code/infra/terraform/app_environment/tests/composition.tftest.hcl
code/infra/terraform/modules/container-app/tests/container_app.tftest.hcl
code/infra/terraform/modules/container-app/variables.tf        # description example only
docs/containers.md
docs/runbooks/image-publishing.md                              # new path, why it moved, one-time copy (FR-010)
docs/runbooks/terraform-delivery.md                            # rename section + administrative steps table
```

**Structure Decision**: The copy script and tests live alongside the existing image verification tooling.

## Design notes

- **Workflow**: only `env.IMAGE` changes to `ghcr.io/perfectthymetech/allegro/${{ matrix.image }}`. The repository-ID
  guard, permissions, tag-free check, scan, anonymous pull and digest steps stay as they are. The first run creates the
  packages under the organization, linked to this repository, so the workflow token can write to them afterwards.
- **Verifier**: `IMAGE = re.compile(r"ghcr\.io/perfectthymetech/allegro/(runtime|management)")`. `fullmatch` already
  rejects every other path, including the old one, with `published_image_reference_invalid`.
- **int**: `repository` values change; `tag` stays `sha-3d585e3ad303d7553d425da22de721312fb3670e`.
- **Bootstrap**: the first run creates private packages, pushes its SHA tags and fails anonymous checks. Make both
  public, then publish a new main commit; never rerun or overwrite the bootstrap SHA. Both jobs must pass anonymous
  checks and report digests before the int copy (SC-001).
- **int cutover**: before deployment pull both exact pinned references anonymously and compare their expected digests.
  After deployment an operator inspects and records the full image reference of each serving revision. The automated
  image check does not establish the repository or serving revision; hardening it is tracked in #104.
- **Release limitations**: publishing an already-published commit as a release and overlapping main/release runs
  are out of scope, tracked in #102. Operators must prevent overlapping publishers for the same tag because
  the workflow's tag check and push are not atomic.
- **One-time copy (FR-010)**: after a successful public publication, the maintainer uses a short-lived sign-in and
  ensures exclusive control of both pinned destination tags throughout the copy, stopping other publishers. If
  exclusivity cannot be ensured, stop; GHCR has no atomic create-if-absent operation. The script previews by default,
  preflights both source and destination digests, stops without writes on preflight conflict or inconclusive lookup,
  rechecks each destination immediately before creation, skips matching tags, and copies missing tags by source digest using
  `docker buildx imagetools create --prefer-index=false`. It compares both destination digests and reuses the
  published-image verifier for anonymous pulls. A failure after copying begins stops further writes and is safely
  resumable without overwriting tags.
  Only after both exact references pass anonymous pull and digest comparison may the operator deploy int.
- **Out of scope** (FR-009): `Set-DeploymentFederation.ps1` and its tests, `test_terraform_delivery.py`, the alert
  `runbook_url`, the `owner` tag in `int.tfvars.json`, and `docs/acceptance/*` history links stay unchanged.

```mermaid
flowchart LR
  Maintainer --> Preview["Preview both source and destination digests"]
  Preview -->|conflict or uncertain| Stop["Stop without writes"]
  Preview -->|safe and apply requested| Copy["Copy missing tags by digest; skip matches"]
  Copy --> Verify["Verify both digests and anonymous pulls"]
  Verify -->|both pass| Deploy["Deploy int and record serving references"]
```

## Complexity Tracking

No constitution violations.

## Rejected alternatives

- Keep the retired `caller-ai` name under the organization, or use flat `allegro-<image>` names: the former retains a
  retired name and the latter changes the existing repository/image layout.
- Grant access to the former owner's packages or use a personal access token: these retain dependence on a personal
  account or introduce a long-lived personal credential, rather than using organization-owned packages.
- Keep int on the old path until a follow-up or pin the merge-commit build later: the maintainer chose to migrate all
  references now while preserving the existing build.
- Copy with Docker pull/tag/push, `crane` or `skopeo`, or a temporary workflow job: local reserialization can change
  the digest; the other tools add a dependency, and a workflow job adds temporary behavior for a one-time step.
- Accept both paths in the verifier: the old path is only needed as a copy source and accepting it hides a
  misconfiguration.

See [research.md](research.md) for the decisions and context.
