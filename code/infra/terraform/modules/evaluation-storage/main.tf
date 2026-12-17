# ARM only: neither the deployer nor the hosted runner needs Blob data access.
resource "azapi_resource" "account" {
  type      = "Microsoft.Storage/storageAccounts@2025-01-01"
  name      = var.name
  parent_id = var.resource_group_id
  location  = var.location
  tags      = var.tags
  body = {
    kind = "StorageV2"
    sku  = { name = "Standard_LRS" }
    properties = {
      publicNetworkAccess         = "Disabled"
      allowSharedKeyAccess        = false
      allowBlobPublicAccess       = false
      allowCrossTenantReplication = false
      minimumTlsVersion           = "TLS1_2"
      supportsHttpsTrafficOnly    = true
      networkAcls                 = { defaultAction = "Deny", bypass = "None" }
    }
  }
}

resource "azapi_resource" "blobs" {
  type      = "Microsoft.Storage/storageAccounts/blobServices@2025-01-01"
  name      = "default"
  parent_id = azapi_resource.account.id
  body = {
    properties = {
      isVersioningEnabled            = false
      changeFeed                     = { enabled = false }
      deleteRetentionPolicy          = { enabled = false }
      containerDeleteRetentionPolicy = { enabled = false }
      restorePolicy                  = { enabled = false }
    }
  }
}

resource "azapi_resource" "container" {
  type      = "Microsoft.Storage/storageAccounts/blobServices/containers@2025-01-01"
  name      = "evaluation"
  parent_id = azapi_resource.blobs.id
  body      = { properties = { publicAccess = "None" } }
}

resource "azapi_resource" "lifecycle" {
  type      = "Microsoft.Storage/storageAccounts/managementPolicies@2025-01-01"
  name      = "default"
  parent_id = azapi_resource.account.id
  body = {
    properties = {
      policy = {
        rules = [{
          name    = "restricted-originals"
          type    = "Lifecycle"
          enabled = true
          definition = {
            filters = {
              blobTypes      = ["blockBlob"]
              prefixMatch    = ["evaluation/"]
              blobIndexMatch = [{ name = "classification", op = "==", value = "real" }]
            }
            actions = { baseBlob = { delete = { daysAfterCreationGreaterThan = 89 } } }
          }
        }]
      }
    }
  }
}
