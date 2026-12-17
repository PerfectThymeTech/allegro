output "id" {
  description = "Account resource ID for the private endpoint."
  value       = azapi_resource.account.id
}

output "container_id" {
  description = "Scope for application and maintenance roles."
  value       = azapi_resource.container.id
}
