mock_provider "azurerm" {}

variables {
  resource_group_name  = "rg-state"
  location             = "swedencentral"
  storage_account_name = "callerstate0001"
  state_retention_days = 30
  writer_principal_ids = ["00000000-0000-4000-8000-000000000004", "00000000-0000-4000-8000-000000000008"]
}

run "defaults_are_identity_only_and_protected" {
  command = plan

  assert {
    condition     = azurerm_storage_account.state.shared_access_key_enabled == false
    error_message = "Shared keys must be disabled."
  }

  assert {
    condition     = azurerm_storage_account.state.min_tls_version == "TLS1_2" && azurerm_storage_account.state.https_traffic_only_enabled
    error_message = "TLS 1.2 and HTTPS only are required."
  }

  assert {
    condition     = azurerm_storage_account.state.blob_properties[0].versioning_enabled
    error_message = "Blob versioning must be on."
  }

  assert {
    condition     = azurerm_storage_account.state.blob_properties[0].delete_retention_policy[0].days == 30 && azurerm_storage_account.state.blob_properties[0].container_delete_retention_policy[0].days == 30
    error_message = "Soft delete must follow state_retention_days."
  }

  assert {
    condition     = azurerm_management_lock.state.lock_level == "CanNotDelete"
    error_message = "A delete lock is required."
  }

  assert {
    condition     = azurerm_storage_container.state.name == "tfstate" && azurerm_storage_container.plans.name == "tfplans"
    error_message = "Containers tfstate and tfplans are required."
  }
}

run "writers_are_scoped_to_the_two_containers" {
  command = plan

  assert {
    condition     = length(azurerm_role_assignment.writer) == 4
    error_message = "Each writer needs a role on exactly the two containers."
  }

  assert {
    condition     = alltrue([for r in azurerm_role_assignment.writer : r.role_definition_name == "Storage Blob Data Contributor"])
    error_message = "Writers get blob data access only."
  }
}

run "exposes_only_non_secret_coordinates" {
  command = plan

  assert {
    condition     = output.container_name == "tfstate" && output.plan_container_name == "tfplans" && output.storage_account_name == "callerstate0001"
    error_message = "The module exposes backend coordinates only."
  }
}

run "rejects_invalid_account_name" {
  command = plan

  variables {
    storage_account_name = "Bad_Name"
  }

  expect_failures = [var.storage_account_name]
}

run "rejects_retention_outside_range" {
  command = plan

  variables {
    state_retention_days = 6
  }

  expect_failures = [var.state_retention_days]
}

run "nothing_is_shared_by_default" {
  command = plan

  assert {
    condition     = length(azurerm_storage_container.shared) == 0 && length(azurerm_role_assignment.shared) == 0
    error_message = "Without shared_with there must be no further container and no further right."
  }
}

run "a_sharing_stage_reaches_only_its_own_containers" {
  command = plan

  variables {
    shared_with = { tst = ["00000000-0000-4000-8000-000000000011", "00000000-0000-4000-8000-000000000012"] }
  }

  # The IDs are known only after apply, so the plan gets two that can be told apart.
  override_resource {
    target          = azurerm_storage_container.shared["tst/tfstate"]
    override_during = plan
    values          = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintstate0001/blobServices/default/containers/tfstate-tst" }
  }

  override_resource {
    target          = azurerm_storage_container.shared["tst/tfplans"]
    override_during = plan
    values          = { id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintstate0001/blobServices/default/containers/tfplans-tst" }
  }

  assert {
    condition     = toset([for c in azurerm_storage_container.shared : c.name]) == toset(["tfstate-tst", "tfplans-tst"])
    error_message = "A sharing stage gets exactly tfstate-<stage> and tfplans-<stage>."
  }

  assert {
    condition     = alltrue([for c in azurerm_storage_container.shared : c.container_access_type == "private"])
    error_message = "The containers of a sharing stage must be private."
  }

  assert {
    condition = toset([for r in azurerm_role_assignment.shared : "${r.principal_id} ${r.scope}"]) == toset([
      for pair in setproduct(var.shared_with.tst, ["/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintstate0001/blobServices/default/containers/tfstate-tst", "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test/providers/Microsoft.Storage/storageAccounts/callerintstate0001/blobServices/default/containers/tfplans-tst"]) : "${pair[0]} ${pair[1]}"
    ]) && length(azurerm_role_assignment.shared) == 4
    error_message = "Each identity of a sharing stage needs one right on each of its two containers and none elsewhere."
  }

  assert {
    condition     = alltrue([for r in azurerm_role_assignment.shared : r.role_definition_name == "Storage Blob Data Contributor"])
    error_message = "A sharing stage gets blob data access only."
  }

  assert {
    condition     = length(azurerm_role_assignment.writer) == 4
    error_message = "The rights of the owner must not change."
  }
}
