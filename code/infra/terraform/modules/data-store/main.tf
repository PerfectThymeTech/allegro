locals {
  containers = {
    "configuration"       = { partition_key = "/organizationId", ttl = -1 }
    "configuration-audit" = { partition_key = "/dayBucket", ttl = var.configuration_audit_ttl }
    "call-sessions"       = { partition_key = "/id", ttl = var.call_session_ttl }
    "call-audit"          = { partition_key = "/dayBucket", ttl = var.call_audit_ttl }
    # -1 turns item-level time to live on without a default expiry.
    "text-conversations"   = { partition_key = "/ownerKey", ttl = -1 }
    "conversation-records" = { partition_key = "/id", ttl = -1 }
  }

  # In use, runs, results and audit entries stay for 30 days. The counter of the runs exempts itself.
  evaluation_ttl = var.evaluation_enabled ? 2592000 : null
  evaluation_containers = {
    "evaluation-control" = { partition_key = "/organizationId", ttl = null }
    "evaluation-records" = { partition_key = "/bucket", ttl = local.evaluation_ttl }
    "evaluation-audit"   = { partition_key = "/dayBucket", ttl = local.evaluation_ttl }
  }

  # Names of colleagues stay for 30 days, then the store deletes the item.
  notification_containers = {
    "notifications" = { partition_key = "/owner", ttl = 2592000 }
  }

  role_assignments = merge([
    for role_name, role in var.data_roles : {
      for container in role.containers : "${role_name}/${container}" => {
        principal_id = role.principal_id
        container    = container
      }
    }
  ]...)
}

resource "azurerm_cosmosdb_account" "this" {
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location
  offer_type          = "Standard"
  kind                = "GlobalDocumentDB"
  tags                = var.tags

  # Identity-only, private, serverless: no key and no public path.
  local_authentication_enabled  = false
  public_network_access_enabled = false

  capabilities {
    name = "EnableServerless"
  }

  # The applications request Strong reads, and a request can only relax the account's level.
  consistency_policy {
    consistency_level = "Strong"
  }

  geo_location {
    location          = var.location
    failover_priority = 0
  }

  backup {
    type = "Continuous"
    tier = var.backup_tier
  }
}

resource "azurerm_cosmosdb_sql_database" "this" {
  name                = var.database_name
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
}

resource "azurerm_cosmosdb_sql_container" "this" {
  for_each = {
    for name, settings in merge(
      local.containers,
      var.evaluation_storage ? local.evaluation_containers : {},
      var.notifications_enabled ? local.notification_containers : {},
    ) : name => settings if name != "conversation-records"
  }

  name                  = each.key
  resource_group_name   = var.resource_group_name
  account_name          = azurerm_cosmosdb_account.this.name
  database_name         = azurerm_cosmosdb_sql_database.this.name
  partition_key_paths   = [each.value.partition_key]
  partition_key_version = 2
  default_ttl           = each.value.ttl
}

# Keep destruction guards specific to metadata. Recording stops with the runtime's
# setting; a plan that would remove retained records or their bindings must fail.
moved {
  from = azurerm_cosmosdb_sql_container.this["conversation-records"]
  to   = azurerm_cosmosdb_sql_container.records[0]
}

resource "azurerm_cosmosdb_sql_container" "records" {
  count = var.records_enabled ? 1 : 0

  name                  = "conversation-records"
  resource_group_name   = var.resource_group_name
  account_name          = azurerm_cosmosdb_account.this.name
  database_name         = azurerm_cosmosdb_sql_database.this.name
  partition_key_paths   = [local.containers["conversation-records"].partition_key]
  partition_key_version = 2
  default_ttl           = local.containers["conversation-records"].ttl

  lifecycle {
    prevent_destroy = true
  }

  indexing_policy {
    indexing_mode = "consistent"
    included_path {
      path = "/*"
    }
    composite_index {
      index {
        path  = "/startedAt"
        order = "Descending"
      }
      index {
        path  = "/id"
        order = "Descending"
      }
    }
  }
}

moved {
  from = azurerm_cosmosdb_sql_stored_procedure.text_order
  to   = azurerm_cosmosdb_sql_stored_procedure.text_order[0]
}

resource "azurerm_cosmosdb_sql_stored_procedure" "text_order" {
  count = var.records_enabled ? 1 : 0

  lifecycle {
    prevent_destroy = true
  }

  name                = "textOrder"
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  database_name       = azurerm_cosmosdb_sql_database.this.name
  container_name      = azurerm_cosmosdb_sql_container.this["text-conversations"].name

  # Stored procedures read on the primary, whatever level ordinary reads use.
  body = <<-JS
    function textOrder(id, etag) {
      var collection = getContext().getCollection();
      var link = collection.getAltLink() + "/docs/" + encodeURIComponent(id);
      if (!collection.readDocument(link, {}, function (err, doc) {
        if (err || !doc || doc.id !== id || doc.historyVersion !== 2) {
          throw new Error("history_order_unavailable");
        }
        getContext().getResponse().setBody({
          current: doc._etag === etag,
          saved: doc.savedOrder === undefined ? null : doc.savedOrder,
          goodbye: doc.goodbyeOrder === undefined ? null : doc.goodbyeOrder
        });
      })) {
        throw new Error("history_order_unavailable");
      }
    }
  JS
}

moved {
  from = azurerm_cosmosdb_sql_role_definition.records
  to   = azurerm_cosmosdb_sql_role_definition.records[0]
}

resource "azurerm_cosmosdb_sql_role_definition" "records" {
  count = var.records_enabled ? 1 : 0

  lifecycle {
    prevent_destroy = true
  }

  name                = "Conversation Records Runtime"
  role_definition_id  = uuidv5("dns", "${azurerm_cosmosdb_account.this.name}/records-role")
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  assignable_scopes   = [azurerm_cosmosdb_account.this.id]

  permissions {
    data_actions = [
      "Microsoft.DocumentDB/databaseAccounts/readMetadata",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/executeQuery",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/readChangeFeed",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/read",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/create",
      "Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers/items/replace",
    ]
  }
}

moved {
  from = azurerm_cosmosdb_sql_role_assignment.records
  to   = azurerm_cosmosdb_sql_role_assignment.records[0]
}

resource "azurerm_cosmosdb_sql_role_assignment" "records" {
  count = var.records_enabled ? 1 : 0

  lifecycle {
    prevent_destroy = true
  }

  name                = uuidv5("dns", "${azurerm_cosmosdb_account.this.name}/runtime/conversation-records")
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  role_definition_id  = azurerm_cosmosdb_sql_role_definition.records[0].id
  principal_id        = var.records_principal_id
  scope               = "${azurerm_cosmosdb_account.this.id}/dbs/${azurerm_cosmosdb_sql_database.this.name}/colls/${azurerm_cosmosdb_sql_container.records[0].name}"
}

resource "azurerm_cosmosdb_sql_role_assignment" "this" {
  for_each = local.role_assignments

  name                = uuidv5("dns", "${azurerm_cosmosdb_account.this.name}/${each.key}")
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  # Built-in Cosmos DB Built-in Data Contributor, scoped to one container.
  role_definition_id = "${azurerm_cosmosdb_account.this.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002"
  principal_id       = each.value.principal_id
  scope              = "${azurerm_cosmosdb_account.this.id}/dbs/${azurerm_cosmosdb_sql_database.this.name}/colls/${each.value.container}"
}
