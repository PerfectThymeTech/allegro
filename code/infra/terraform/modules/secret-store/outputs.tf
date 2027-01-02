output "id" {
  description = "Resource ID of the Key Vault."
  value       = azurerm_key_vault.this.id
}

output "name" {
  description = "Name of the Key Vault."
  value       = azurerm_key_vault.this.name
}

output "vault_uri" {
  description = "URI of the Key Vault, used to build versionless secret references."
  value       = azurerm_key_vault.this.vault_uri
}

output "access" {
  description = "Network exception and the names of the readers."
  value       = { bypass = azurerm_key_vault.this.network_acls[0].bypass, readers = keys(azurerm_role_assignment.reader) }
}
