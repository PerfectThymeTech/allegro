mock_provider "azurerm" {}

variables {
  resource_group_name = "rg-network"
  vnet_id             = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-network/providers/Microsoft.Network/virtualNetworks/vnet-test"
}

run "one_linked_zone_per_purpose" {
  command = plan

  assert {
    condition     = toset(keys(azurerm_private_dns_zone.this)) == toset(["cosmos", "vault", "openai", "cognitive", "ai_services", "monitor", "oms", "ods", "agentsvc", "blob"])
    error_message = "Every purpose needs a zone."
  }

  assert {
    condition     = length(azurerm_private_dns_zone_virtual_network_link.this) == 10 && alltrue([for l in azurerm_private_dns_zone_virtual_network_link.this : l.registration_enabled == false])
    error_message = "Each zone needs a link without auto-registration."
  }

  assert {
    condition     = azurerm_private_dns_zone.this["vault"].name == "privatelink.vaultcore.azure.net" && azurerm_private_dns_zone.this["cosmos"].name == "privatelink.documents.azure.com"
    error_message = "Zone names must match the Azure private link zones."
  }
}

run "own_zones_and_links_keep_their_names" {
  command = plan

  assert {
    condition     = alltrue([for purpose, l in azurerm_private_dns_zone_virtual_network_link.this : l.name == "link-${purpose}"])
    error_message = "A stage with its own zones keeps the link names, or Azure would replace the links."
  }
}

run "a_sharing_stage_only_links_the_zones_of_another_stage" {
  command = plan

  variables {
    shared_resource_group_id = "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-owner-network"
    link_suffix              = "-tst"
  }

  assert {
    condition     = length(azurerm_private_dns_zone.this) == 0
    error_message = "A sharing stage must not create a zone."
  }

  assert {
    condition     = length(azurerm_private_dns_zone_virtual_network_link.this) == 10 && alltrue([for purpose, l in azurerm_private_dns_zone_virtual_network_link.this : l.name == "link-${purpose}-tst" && l.private_dns_zone_id == output.zone_ids[purpose] && !l.registration_enabled])
    error_message = "A sharing stage links each zone under its own name and without auto-registration."
  }

  assert {
    condition     = output.zone_ids["vault"] == "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-owner-network/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
    error_message = "The output must name the shared zones."
  }

  assert {
    condition     = length(output.zone_ids) == 10 && alltrue([for id in values(output.zone_ids) : startswith(id, "${var.shared_resource_group_id}/providers/Microsoft.Network/privateDnsZones/privatelink.")])
    error_message = "All ten IDs must be in the shared resource group."
  }
}
