module "private_dns" {
  source = "../modules/private-dns"

  resource_group_name      = module.network.resource_group_name
  vnet_id                  = module.network.vnet_id
  shared_resource_group_id = var.bootstrap.shared_private_dns_resource_group_id
  link_suffix              = var.bootstrap.shared_private_dns_resource_group_id == null ? "" : "-${var.environment.name}"
  tags                     = local.tags
}
