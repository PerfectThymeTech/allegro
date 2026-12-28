mock_provider "azurerm" {}

variables {
  name                    = "cosmos-test"
  resource_group_name     = "rg-apps"
  location                = "swedencentral"
  configuration_audit_ttl = 86400
  call_audit_ttl          = 86400
  call_session_ttl        = 86400
  records_principal_id    = "00000000-0000-4000-8000-000000000010"
  data_roles = {
    runtime    = { principal_id = "00000000-0000-4000-8000-000000000010", containers = ["call-sessions", "text-conversations"] }
    management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["configuration", "configuration-audit", "call-audit"] }
  }
}

run "serverless_identity_only_and_private" {
  command = plan

  assert {
    condition     = azurerm_cosmosdb_account.this.local_authentication_enabled == false && azurerm_cosmosdb_account.this.public_network_access_enabled == false
    error_message = "Local authentication must be off and public access must be disabled."
  }

  assert {
    condition     = length([for c in azurerm_cosmosdb_account.this.capabilities : c if c.name == "EnableServerless"]) == 1 && azurerm_cosmosdb_account.this.backup[0].type == "Continuous" && azurerm_cosmosdb_account.this.backup[0].tier == "Continuous7Days"
    error_message = "The account must be serverless with continuous backup."
  }
}

run "account_supports_the_strong_reads_applications_request" {
  command = plan

  assert {
    condition     = azurerm_cosmosdb_account.this.consistency_policy[0].consistency_level == "Strong"
    error_message = "The applications request Strong reads, and a request cannot raise the account's level: the account must be Strong."
  }
}

run "containers_and_partition_keys_match_the_repositories" {
  command = plan

  assert {
    condition = (
      toset(keys(azurerm_cosmosdb_sql_container.this)) == toset(["configuration", "configuration-audit", "call-sessions", "call-audit", "text-conversations"]) &&
      length(azurerm_cosmosdb_sql_container.records) == 0 &&
      length(azurerm_cosmosdb_sql_stored_procedure.text_order) == 0 &&
      length(azurerm_cosmosdb_sql_role_definition.records) == 0 &&
      length(azurerm_cosmosdb_sql_role_assignment.records) == 0
    )
    error_message = "With records off, retain only the existing stores without new permissions or procedures."
  }
}

run "evaluation_adds_only_empty_containers" {
  command = plan
  variables {
    evaluation_storage = true
  }
  assert {
    condition = alltrue([for name, path in {
      evaluation-control = "/organizationId", evaluation-records = "/bucket", evaluation-audit = "/dayBucket"
      } : azurerm_cosmosdb_sql_container.this[name].partition_key_paths == tolist([path]) &&
      azurerm_cosmosdb_sql_container.this[name].default_ttl == null
    ])
    error_message = "The three empty containers must have the expected keys and no TTL."
  }
  assert {
    condition = (
      length(azurerm_cosmosdb_sql_container.this) == 8 &&
      toset(keys(azurerm_cosmosdb_sql_role_assignment.this)) == toset(["runtime/call-sessions", "runtime/text-conversations", "management/configuration", "management/configuration-audit", "management/call-audit"])
    )
    error_message = "Enabling storage must not add a data role assignment."
  }
}

run "evaluation_containers_are_not_grant_targets" {
  command = plan
  variables {
    evaluation_storage = true
    data_roles = {
      runtime = { principal_id = "00000000-0000-4000-8000-000000000010", containers = ["evaluation-records"] }
    }
  }
  expect_failures = [var.data_roles]
}

run "reject_evaluation_control_grant" {
  command = plan
  variables {
    evaluation_storage = true
    data_roles         = { management = { principal_id = var.data_roles.management.principal_id, containers = ["evaluation-control"] } }
  }
  expect_failures = [var.data_roles]
}

run "reject_evaluation_audit_grant" {
  command = plan
  variables {
    evaluation_storage = true
    data_roles         = { management = { principal_id = var.data_roles.management.principal_id, containers = ["evaluation-audit"] } }
  }
  expect_failures = [var.data_roles]
}

run "evaluation_switch_adds_the_consoles_grants_and_the_expiry" {
  command = plan
  variables {
    evaluation_storage = true
    evaluation_enabled = true
    data_roles = merge(var.data_roles, {
      management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["configuration", "configuration-audit", "call-audit", "evaluation-control", "evaluation-records", "evaluation-audit"] }
    })
  }
  assert {
    condition = (
      azurerm_cosmosdb_sql_container.this["evaluation-control"].default_ttl == null &&
      azurerm_cosmosdb_sql_container.this["evaluation-records"].default_ttl == 2592000 &&
      azurerm_cosmosdb_sql_container.this["evaluation-audit"].default_ttl == 2592000
    )
    error_message = "Runs, results and their audit entries expire after 30 days, the datasets and judges never."
  }
  assert {
    condition = (
      length(azurerm_cosmosdb_sql_role_assignment.this) == 8 &&
      alltrue([for name in ["control", "records", "audit"] :
        azurerm_cosmosdb_sql_role_assignment.this["management/evaluation-${name}"].principal_id == "00000000-0000-4000-8000-000000000011"
      ])
    )
    error_message = "The console must get one grant for each evaluation container."
  }
}

run "evaluation_switch_without_storage_adds_nothing" {
  command = plan
  variables {
    evaluation_enabled = true
  }
  assert {
    condition     = length(azurerm_cosmosdb_sql_container.this) == 5 && length(azurerm_cosmosdb_sql_role_assignment.this) == 5
    error_message = "The switch alone must not create a container or a grant."
  }
}

run "reject_an_evaluation_grant_without_storage" {
  command = plan
  variables {
    evaluation_enabled = true
    data_roles         = { management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["evaluation-records"] } }
  }
  expect_failures = [var.data_roles]
}

run "reject_an_evaluation_grant_to_the_runtime" {
  command = plan
  variables {
    evaluation_storage = true
    evaluation_enabled = true
    data_roles         = { runtime = { principal_id = "00000000-0000-4000-8000-000000000010", containers = ["evaluation-records"] } }
  }
  expect_failures = [var.data_roles]
}

run "notifications_off_is_the_same_as_absent" {
  command = plan
  variables {
    notifications_enabled = false
  }
  assert {
    condition = (
      toset(keys(azurerm_cosmosdb_sql_container.this)) == toset(["configuration", "configuration-audit", "call-sessions", "call-audit", "text-conversations"]) &&
      toset(keys(azurerm_cosmosdb_sql_role_assignment.this)) == toset(["runtime/call-sessions", "runtime/text-conversations", "management/configuration", "management/configuration-audit", "management/call-audit"])
    )
    error_message = "Switched off, there must be no container and no access for notifications."
  }
}

run "notifications_add_one_expiring_container_for_the_console" {
  command = plan
  variables {
    notifications_enabled = true
    data_roles = merge(var.data_roles, {
      management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["configuration", "configuration-audit", "call-audit", "notifications"] }
    })
  }
  assert {
    condition = (
      length(azurerm_cosmosdb_sql_container.this) == 6 &&
      azurerm_cosmosdb_sql_container.this["notifications"].partition_key_paths == tolist(["/owner"]) &&
      azurerm_cosmosdb_sql_container.this["notifications"].default_ttl == 2592000
    )
    error_message = "One container must be added, by owner and with an expiry of 30 days."
  }
  assert {
    condition = (
      length(azurerm_cosmosdb_sql_role_assignment.this) == 6 &&
      azurerm_cosmosdb_sql_role_assignment.this["management/notifications"].principal_id == "00000000-0000-4000-8000-000000000011"
    )
    error_message = "Only the console may read and write notifications."
  }
}

run "reject_a_notifications_grant_while_off" {
  command = plan
  variables {
    data_roles = { management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["notifications"] } }
  }
  expect_failures = [var.data_roles]
}

run "reject_a_notifications_grant_to_another_role" {
  command = plan
  variables {
    notifications_enabled = true
    data_roles = merge(var.data_roles, {
      runtime = { principal_id = "00000000-0000-4000-8000-000000000010", containers = ["call-sessions", "text-conversations", "notifications"] }
    })
  }
  expect_failures = [var.data_roles]
}

run "legacy_partitions_and_ttls" {
  command = plan
  assert {
    condition     = azurerm_cosmosdb_sql_container.this["configuration"].partition_key_paths == tolist(["/organizationId"]) && azurerm_cosmosdb_sql_container.this["configuration-audit"].partition_key_paths == tolist(["/dayBucket"]) && azurerm_cosmosdb_sql_container.this["call-audit"].partition_key_paths == tolist(["/dayBucket"]) && azurerm_cosmosdb_sql_container.this["text-conversations"].partition_key_paths == tolist(["/ownerKey"]) && azurerm_cosmosdb_sql_container.this["call-sessions"].partition_key_paths == tolist(["/id"])
    error_message = "Partition keys must match the repositories."
  }

  assert {
    condition     = azurerm_cosmosdb_sql_container.this["configuration"].default_ttl == -1 && azurerm_cosmosdb_sql_container.this["text-conversations"].default_ttl == -1 && azurerm_cosmosdb_sql_container.this["call-audit"].default_ttl == 86400
    error_message = "TTLs must follow the repositories (item TTL on, no default expiry, for configuration and text history)."
  }
}

run "history_order_is_a_read_only_partition_projection" {
  command = plan
  variables {
    records_enabled = true
  }

  assert {
    condition = (
      azurerm_cosmosdb_sql_stored_procedure.text_order[0].container_name == "text-conversations" &&
      azurerm_cosmosdb_sql_stored_procedure.text_order[0].name == "textOrder" &&
      strcontains(azurerm_cosmosdb_sql_stored_procedure.text_order[0].body, "readDocument(") &&
      strcontains(azurerm_cosmosdb_sql_stored_procedure.text_order[0].body, "doc._etag === etag") &&
      strcontains(azurerm_cosmosdb_sql_stored_procedure.text_order[0].body, "doc.goodbyeOrder") &&
      !can(regex("entries|ownerKey|createDocument|replaceDocument|deleteDocument|queryDocuments", azurerm_cosmosdb_sql_stored_procedure.text_order[0].body))
    )
    error_message = "Read one history item on the primary; never return content or refresh history."
  }
}

run "records_are_private_regional_and_runtime_only" {
  command = plan
  variables {
    records_enabled = true
  }

  override_resource {
    target          = azurerm_cosmosdb_account.this
    override_during = plan
    values = {
      id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-apps/providers/Microsoft.DocumentDB/databaseAccounts/cosmos-test"
    }
  }

  assert {
    condition = (
      one(azurerm_cosmosdb_account.this.geo_location).location == var.location &&
      azurerm_cosmosdb_sql_container.records[0].name == "conversation-records" &&
      azurerm_cosmosdb_sql_container.records[0].partition_key_paths == tolist(["/id"]) &&
      azurerm_cosmosdb_sql_container.records[0].default_ttl == -1 &&
      [for i in one(azurerm_cosmosdb_sql_container.records[0].indexing_policy[0].composite_index).index : "${i.path}:${i.order}"] == ["/startedAt:Descending", "/id:Descending"]
    )
    error_message = "Records need regional storage, item expiry and newest-first paging."
  }

  assert {
    condition = (
      azurerm_cosmosdb_sql_role_assignment.records[0].principal_id == var.data_roles.runtime.principal_id &&
      azurerm_cosmosdb_sql_role_assignment.records[0].scope == "${azurerm_cosmosdb_account.this.id}/dbs/caller/colls/conversation-records" &&
      toset(one(azurerm_cosmosdb_sql_role_definition.records[0].permissions).data_actions) == toset([
        for action in ["readMetadata", "sqlDatabases/containers/executeQuery", "sqlDatabases/containers/readChangeFeed", "sqlDatabases/containers/items/read", "sqlDatabases/containers/items/create", "sqlDatabases/containers/items/replace"] : "Microsoft.DocumentDB/databaseAccounts/${action}"
      ])
    )
    error_message = "Only the runtime may read, query, create and replace records, never delete."
  }
}

run "records_cannot_receive_contributor_grants" {
  command = plan
  variables {
    data_roles = { management = { principal_id = "00000000-0000-4000-8000-000000000011", containers = ["conversation-records"] } }
  }
  expect_failures = [var.data_roles]
}

run "roles_are_scoped_to_each_principals_own_containers" {
  command = plan

  assert {
    condition     = toset(keys(azurerm_cosmosdb_sql_role_assignment.this)) == toset(["runtime/call-sessions", "runtime/text-conversations", "management/configuration", "management/configuration-audit", "management/call-audit"])
    error_message = "Each principal may only have roles on its own containers."
  }
}

run "role_on_an_unknown_container_is_rejected" {
  command = plan

  variables {
    data_roles = { runtime = { principal_id = "00000000-0000-4000-8000-000000000010", containers = ["other"] } }
  }

  expect_failures = [var.data_roles]
}

run "invalid_backup_tier_is_rejected" {
  command = plan

  variables {
    backup_tier = "Periodic"
  }

  expect_failures = [var.backup_tier]
}
