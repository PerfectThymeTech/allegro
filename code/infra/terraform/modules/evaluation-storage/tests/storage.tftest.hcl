mock_provider "azapi" {}

run "regional_erasable_objects" {
  command = plan
  variables {
    name              = "syntheticevaluation"
    resource_group_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test"
    location          = "swedencentral"
  }
  assert {
    condition = (
      azapi_resource.account.location == var.location &&
      azapi_resource.account.body.sku.name == "Standard_LRS" &&
      azapi_resource.account.body.properties.publicNetworkAccess == "Disabled" &&
      !azapi_resource.account.body.properties.allowSharedKeyAccess &&
      !azapi_resource.account.body.properties.allowBlobPublicAccess &&
      azapi_resource.account.body.properties.supportsHttpsTrafficOnly &&
      azapi_resource.container.body.properties.publicAccess == "None"
    )
    error_message = "Use regional private identity-only Blob storage."
  }
  assert {
    condition = (
      !azapi_resource.blobs.body.properties.isVersioningEnabled &&
      !azapi_resource.blobs.body.properties.deleteRetentionPolicy.enabled &&
      !azapi_resource.blobs.body.properties.containerDeleteRetentionPolicy.enabled &&
      !azapi_resource.blobs.body.properties.restorePolicy.enabled &&
      length(azapi_resource.lifecycle.body.properties.policy.rules) == 1 &&
      azapi_resource.lifecycle.body.properties.policy.rules[0].definition.filters.blobIndexMatch[0].name == "classification" &&
      azapi_resource.lifecycle.body.properties.policy.rules[0].definition.filters.blobIndexMatch[0].value == "real" &&
      azapi_resource.lifecycle.body.properties.policy.rules[0].definition.actions.baseBlob.delete.daysAfterCreationGreaterThan == 89
    )
    error_message = "No recoverable originals; lifecycle must apply only to restricted objects."
  }
}
