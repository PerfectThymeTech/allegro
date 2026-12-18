mock_provider "azapi" {}

run "empty_private_storage" {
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
      !azapi_resource.account.body.properties.allowCrossTenantReplication &&
      azapi_resource.account.body.properties.networkAcls.defaultAction == "Deny" &&
      azapi_resource.account.body.properties.networkAcls.bypass == "None" &&
      azapi_resource.account.body.properties.minimumTlsVersion == "TLS1_2" &&
      azapi_resource.account.body.properties.supportsHttpsTrafficOnly &&
      azapi_resource.container.name == "evaluation" &&
      azapi_resource.container.body.properties.publicAccess == "None"
    )
    error_message = "Use regional private identity-only Blob storage."
  }
  assert {
    condition = (
      !azapi_update_resource.blobs.body.properties.isVersioningEnabled &&
      !azapi_update_resource.blobs.body.properties.deleteRetentionPolicy.enabled &&
      !azapi_update_resource.blobs.body.properties.containerDeleteRetentionPolicy.enabled &&
      !azapi_update_resource.blobs.body.properties.restorePolicy.enabled &&
      !azapi_update_resource.blobs.body.properties.changeFeed.enabled
    )
    error_message = "Do not enable versioning, soft delete, restore or change feeds on this new empty store."
  }
}
