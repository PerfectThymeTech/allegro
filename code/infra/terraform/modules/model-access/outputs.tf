output "account_id" {
  description = "Resource ID of the Foundry account."
  value       = azurerm_cognitive_account.this.id
}

output "name" {
  description = "Name and custom subdomain of the Foundry account."
  value       = azurerm_cognitive_account.this.name
}

output "endpoint" {
  description = "Endpoint of the Foundry account."
  value       = azurerm_cognitive_account.this.endpoint
}

output "text_deployment" {
  description = "Name of the text deployment."
  value       = azurerm_cognitive_deployment.text.name
}

output "text_fast_deployment" {
  description = "Name of the fast text deployment, or null without one."
  value       = one(azurerm_cognitive_deployment.text_fast[*].name)
}

output "live_deployment" {
  description = "Name of the realtime deployment in use."
  value       = try(local.voice.deployment, null)
}

output "live_model" {
  description = "Model of the realtime deployment in use. It decides the words of the runtime's instructions."
  value       = try(local.voice.model, null)
}

output "live_other_deployment" {
  description = "Name of the realtime deployment that isn't in use, or null without one."
  value       = try(local.other_voice.deployment, null)
}

output "live_other_model" {
  description = "Model of the realtime deployment that isn't in use, or null without one."
  value       = try(local.other_voice.model, null)
}

output "audio_deployment" {
  description = "Name of the speech model's deployment, or null without one."
  value       = one(azurerm_cognitive_deployment.audio[*].name)
}

output "role_assignment_id" {
  description = "Resource ID of the runtime's role assignment on the account."
  value       = azurerm_role_assignment.runtime.id
}
