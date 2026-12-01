# Contract: Delivery (model, workflows, identity, rename)

**Owner**: `code/infra/environments/int/int.tfvars.json`, `code/infra/terraform/modules/model-access`, `.github/workflows/images.yml`, `.github/workflows/terraform-deploy.yml`, `code/tools/scripts/terraform_delivery.py`, `code/infra/scripts/identity/Set-DeploymentFederation.ps1`. Documented in `docs/runbooks/platform.md`, `docs/runbooks/terraform-delivery.md`, `docs/runbooks/environment-bring-up.md`, `docs/runbooks/image-publishing.md`.

## Text model (int environment file)

```json
"text": { "deployment": "gpt-6.2-sol", "model": "gpt-6.2-sol", "version": "2026-11-17", "sku": "DataZoneStandard", "capacity": 50 }
```

- Terraform replaces `azurerm_cognitive_deployment.text` (a new name forces a replacement) and sets `CALLER_TEXT_DEPLOYMENT=gpt-6.2-sol` on the runtime in the same apply.
- **Rollback**: `{ "deployment": "gpt-6.1-sol", "model": "gpt-6.1-sol", "version": "2026-09-29", "sku": "GlobalStandard", "capacity": 50 }` and rerun the deployment (`docs/runbooks/platform.md`, "Switching the text model back").
- The `model_access.tftest.hcl` and `composition.tftest.hcl` fixtures use the new values; a second test case keeps the rollback values valid.

## Workflow guards

| File | Before | After |
|------|--------|-------|
| `images.yml` (publish job) | `github.repository == 'marvinbuss/caller-ai'` | `github.repository_id == '1430241032'` |
| `terraform-deploy.yml` | `github.repository == 'marvinbuss/caller-ai' && …` | `github.repository_id == '1430241032' && …` |
| `terraform_delivery.py` | `GITHUB_REPOSITORY == "marvinbuss/caller-ai"`; API URLs with `marvinbuss/caller-ai` | `GITHUB_REPOSITORY_ID == "1430241032"`; API URLs built from `GITHUB_REPOSITORY` (validated against `^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$`) |

`IMAGE: ghcr.io/marvinbuss/caller-ai/${{ matrix.image }}` and `verify_published_images.py` stay unchanged.

## `Set-DeploymentFederation.ps1` (administrative script, Constitution VIII)

| Item | Value |
|------|-------|
| Purpose | Add or remove the GitHub OIDC federated credential of the deployment identity for one repository and environment |
| Parameters | `-IdentityName <name>` and `-ResourceGroup <name>` (the deployment identity, a user-assigned managed identity), `-Subscription <guid>` (optional), `-Repository <owner/name>`, `-OwnerId <number>` and `-RepositoryId <number>` (the GitHub IDs), `-Environment <name>`, `-Remove` (switch), `-Apply` (switch; without it the script only previews and changes nothing) |
| Credential | name `<owner>-<name>-environment-<environment>`, issuer `https://token.actions.githubusercontent.com`, subject `repo:<owner>@<owner id>/<name>@<repository id>:environment:<environment>` (GitHub's subject carries the IDs; corrected on 2026-12-01 after the int deployment showed it), audience `api://AzureADTokenExchange` |
| Idempotence | Adding an existing identical credential and removing a missing one are no-ops; a credential with the same name but another subject stops the script with an error |
| Rights | Managed Identity Contributor on the identity, or Owner or Contributor of its resource group |
| Output | The credential name and subject, and whether it was created, removed or unchanged |
| Failure | Exit code 1 with a message; no partial changes (one Azure CLI call per run) |
| Tests | `code/infra/scripts/identity/tests/Set-DeploymentFederation.Tests.ps1` with the existing `FakeAz.ps1` (run by `run_pester.py`) |

## Rename steps (runbook `docs/runbooks/terraform-delivery.md`, "Renaming the repository")

1. Merge this feature (guards by repository ID).
2. Owner: `Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <group> -Repository marvinbuss/allegro -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Apply`.
3. Owner: rename the repository to `allegro` in its settings.
4. Verify:
   - CI runs on `main`;
   - the images workflow publishes to `ghcr.io/marvinbuss/caller-ai/*`;
   - `terraform-deploy` plans and applies on int (state account public access re-enabled right before);
   - the alert `runbook_url` opens.
5. Owner: `Set-DeploymentFederation.ps1 -IdentityName <identity> -ResourceGroup <group> -Repository marvinbuss/caller-ai -OwnerId 34542414 -RepositoryId 1430241032 -Environment int -Remove -Apply`.
6. Everyone: `git remote set-url origin https://github.com/marvinbuss/allegro.git`.
