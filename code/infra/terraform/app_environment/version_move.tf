# Two identities without an Azure role. Only GitHub's move-version.yml on main gets a token for them.
locals {
  version_move = var.app_environment.version_move
  version_move_subjects = local.version_move == null ? {} : {
    check   = "matches '${local.version_move.subject}:*'"
    publish = "eq '${local.version_move.subject}:environment:${var.environment.name}'"
  }
}

resource "azurerm_user_assigned_identity" "version_move" {
  for_each = local.version_move_subjects

  name                = "id-${local.apps.management.app_name}-move-${each.key}"
  resource_group_name = azurerm_resource_group.apps.name
  location            = var.environment.location
  tags                = local.tags
}

# azurerm can't write a rule about more than the subject.
resource "azapi_resource" "version_move_trust" {
  for_each = local.version_move_subjects

  type      = "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2025-01-31-preview"
  name      = "move-version"
  parent_id = azurerm_user_assigned_identity.version_move[each.key].id
  body = {
    properties = {
      issuer    = "https://token.actions.githubusercontent.com"
      audiences = ["api://AzureADTokenExchange"]
      claimsMatchingExpression = {
        languageVersion = 1
        value = join(" and ", [
          "claims['sub'] ${each.value}",
          "claims['repository_id'] eq '${regex("[0-9]+$", local.version_move.subject)}'",
          "claims['job_workflow_ref'] eq '${local.version_move.repository}/.github/workflows/move-version.yml@refs/heads/main'",
        ])
      }
    }
  }
}
