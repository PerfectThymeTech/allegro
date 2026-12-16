locals {
  supervisor_settings = local.evaluating ? {
    AZURE_CLIENT_ID     = module.synthetic_identity["job"].client_id
    AZURE_TENANT_ID     = var.environment.tenant_id
    CONTROL_ORIGIN      = "https://${local.evaluation.names.controller}.${module.container_app_environment.default_domain}"
    CONTROL_AUDIENCE    = local.control.api_client_id
    MODEL_ENDPOINT      = local.evaluation_services.model_endpoint
    MODEL_PRIVATE_IP    = module.synthetic_endpoint["model"].private_ip_address
    MODEL_DEPLOYMENT    = local.evaluation_services.deployment
    LANGUAGE_ENDPOINT   = local.evaluation_services.language_endpoint
    LANGUAGE_PRIVATE_IP = module.synthetic_endpoint["language"].private_ip_address
    LANGUAGE            = "en"
    RELEASE             = jsonencode(local.evaluation.release)
    SCHEDULE            = jsonencode(local.schedule)
    WORKLOAD_LIMITS     = jsonencode(local.evaluation.sizing.workloads.ci)
    SIZING_FINGERPRINT  = local.evaluation.sizing.fingerprint
  } : {}
}

# Manual trigger only. Admission, one-use claims and the original dispatch deadline
# are enforced by the controller and supervisor, not by the replica settings.
resource "azurerm_container_app_job" "synthetic" {
  count = local.evaluating ? 1 : 0

  name                         = local.evaluation.names.job
  resource_group_name          = azurerm_resource_group.apps.name
  location                     = var.environment.location
  container_app_environment_id = module.container_app_environment.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = local.limits.timeout_seconds
  replica_retry_limit          = 0
  tags                         = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [module.synthetic_identity["job"].id]
  }
  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }
  template {
    container {
      name    = "supervisor"
      image   = "${local.evaluation.release.image}@${local.evaluation.release.digest}"
      command = ["python", "-m", "synthetic_evaluation.supervisor"]
      cpu     = local.limits.cpu
      memory  = "${local.limits.memory_gib}Gi"

      dynamic "env" {
        for_each = local.supervisor_settings
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}
