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

  consistency_policy {
    consistency_level = "Session"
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
  for_each = local.containers

  name                  = each.key
  resource_group_name   = var.resource_group_name
  account_name          = azurerm_cosmosdb_account.this.name
  database_name         = azurerm_cosmosdb_sql_database.this.name
  partition_key_paths   = [each.value.partition_key]
  partition_key_version = 2
  default_ttl           = each.value.ttl

  dynamic "indexing_policy" {
    for_each = each.key == "conversation-records" ? [1] : []
    content {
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
}

resource "azurerm_cosmosdb_sql_stored_procedure" "text_order" {
  name                = "textOrder"
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  database_name       = azurerm_cosmosdb_sql_database.this.name
  container_name      = azurerm_cosmosdb_sql_container.this["text-conversations"].name

  # Stored procedures read on the primary even when ordinary reads use Session consistency.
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

resource "azurerm_cosmosdb_sql_role_definition" "records" {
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

resource "azurerm_cosmosdb_sql_role_assignment" "records" {
  name                = uuidv5("dns", "${azurerm_cosmosdb_account.this.name}/runtime/conversation-records")
  resource_group_name = var.resource_group_name
  account_name        = azurerm_cosmosdb_account.this.name
  role_definition_id  = azurerm_cosmosdb_sql_role_definition.records.id
  principal_id        = var.records_principal_id
  scope               = "${azurerm_cosmosdb_account.this.id}/dbs/${azurerm_cosmosdb_sql_database.this.name}/colls/${azurerm_cosmosdb_sql_container.this["conversation-records"].name}"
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
