output "id" {
  description = "Resource ID of the Cosmos DB account."
  value       = azurerm_cosmosdb_account.this.id
}

output "name" {
  description = "Name of the Cosmos DB account."
  value       = azurerm_cosmosdb_account.this.name
}

output "endpoint" {
  description = "Document endpoint of the account."
  value       = azurerm_cosmosdb_account.this.endpoint
}

output "database_name" {
  description = "Name of the SQL database."
  value       = azurerm_cosmosdb_sql_database.this.name
}

output "records_bound" {
  description = "Whether the records store, history projection and scoped grant are included in this configuration."
  value = (
    length(azurerm_cosmosdb_sql_container.records) == 1 &&
    length(azurerm_cosmosdb_sql_stored_procedure.text_order) == 1 &&
    length(azurerm_cosmosdb_sql_role_definition.records) == 1 &&
    length(azurerm_cosmosdb_sql_role_assignment.records) == 1
  )
}
