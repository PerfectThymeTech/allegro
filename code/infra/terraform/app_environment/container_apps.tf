locals {
  shell_v2 = var.app_environment.application.shell_v2
  shell_settings = local.shell_v2 == null ? {} : {
    CALLER_ENVIRONMENT_CODE        = upper(var.environment.name)
    CALLER_ENVIRONMENT_NAME        = local.shell_v2.environment_name
    CALLER_ENVIRONMENT_DESCRIPTION = local.shell_v2.environment_description
    CALLER_TENANT_DISPLAY_NAME     = local.shell_v2.tenant_display_name
  }
  recording_settings = local.recordings == null ? {} : {
    CALLER_RECORDING_ACCOUNT     = local.recording_name
    CALLER_RECORDING_ENVIRONMENT = var.environment.name
  }
  capture_setting = local.recordings == null ? {} : {
    CALLER_TEST_RECORDING_ENABLED = tostring(local.recordings.enabled)
  }
}

module "container_app_environment" {
  source = "../modules/container-app-environment"

  name                       = local.apps.environment_name
  resource_group_name        = azurerm_resource_group.apps.name
  location                   = var.environment.location
  infrastructure_subnet_id   = local.network.container_apps_subnet_id
  log_analytics_workspace_id = module.monitoring.workspace_id
  public_access_enabled      = var.environment.public_access.enabled
  tags                       = local.tags
}

module "runtime_app" {
  source = "../modules/container-app"

  name                         = local.apps.runtime.app_name
  resource_group_name          = azurerm_resource_group.apps.name
  container_app_environment_id = module.container_app_environment.id
  user_assigned_identity_id    = data.azurerm_user_assigned_identity.runtime.id
  image_repository             = local.apps.runtime.image.repository
  image_tag                    = local.apps.runtime.image.tag
  image_digest                 = local.apps.runtime.image.digest
  cpu                          = local.apps.runtime.cpu
  memory                       = local.apps.runtime.memory
  target_port                  = 8000
  public_access_enabled        = var.environment.public_access.enabled
  allowed_cidrs                = var.environment.public_access.allowed_cidrs
  tags                         = local.tags

  settings = merge(local.recording_settings, local.capture_setting, {
    CALLER_MODE                     = "live"
    AZURE_CLIENT_ID                 = data.azurerm_user_assigned_identity.runtime.client_id
    CALLER_REVIEW_REFERENCE         = var.app_environment.application.review_reference
    CALLER_COSMOS_ENDPOINT          = module.data_store.endpoint
    CALLER_COSMOS_DATABASE          = module.data_store.database_name
    CALLER_TEXT_HISTORY_TTL_SECONDS = tostring(var.app_environment.application.text_history_ttl)

    CALLER_RECORDS_ENABLED               = tostring(var.app_environment.application.records_enabled)
    CALLER_SUMMARIES_ENABLED             = tostring(var.app_environment.application.summaries_enabled)
    CALLER_RECORD_PRODUCTION_TTL_SECONDS = tostring(var.app_environment.application.record_production_ttl)
    CALLER_RECORD_TEST_TTL_SECONDS       = tostring(var.app_environment.application.record_test_ttl)

    CALLER_MANAGEMENT_ENDPOINT      = local.management_origin
    CALLER_MANAGEMENT_AUDIENCE      = var.app_environment.identity.management_app_client_id
    CALLER_TEXT_ENDPOINT            = local.text_endpoint
    CALLER_TEXT_DEPLOYMENT          = module.model_access.text_deployment
    CALLER_LIVE_ENDPOINT            = local.live_endpoint
    CALLER_LIVE_REGION              = var.app_environment.application.live_region
    CALLER_LIVE_VOICE               = var.app_environment.application.voice
    CALLER_APPROVED_HOSTS           = join(",", [local.management_host, "${local.model_account_name}.openai.azure.com", "${local.model_account_name}.services.ai.azure.com"])
    CALLER_MAX_INPUT_TOKENS         = tostring(var.app_environment.application.max_input_tokens)
    CALLER_MAX_OUTPUT_TOKENS        = tostring(var.app_environment.application.max_output_tokens)
    CALLER_AVAILABLE_LIVE_SESSIONS  = tostring(var.app_environment.application.available_live_sessions)
    CALLER_MANAGER_ISSUER           = local.management_origin
    CALLER_MANAGER_AUDIENCE         = local.runtime_origin
    CALLER_PERMIT_VERIFICATION_KEYS = jsonencode(merge(var.app_environment.signing_key.previous_public_keys, { (module.permit_key.key_id) = module.permit_key.public_key_pem }))
    CALLER_MAX_CLOCK_SKEW_SECONDS   = "1"
    CALLER_TENANT_ID                = var.environment.tenant_id
    CALLER_WORKLOAD_AUDIENCE        = var.app_environment.identity.runtime_app_client_id
    CALLER_WORKLOAD_ROLE            = var.app_environment.identity.roles.management
    CALLER_WORKLOAD_PRINCIPAL_ID    = module.management_identity.principal_id
    # Feature 007 tuning; empty when unset in the variable file.
    CALLER_TRANSCRIPTION_WAIT_SECONDS = local.runtime_tuning.transcription_wait_seconds
    CALLER_REASONING_EFFORT           = local.runtime_tuning.reasoning_effort
    CALLER_VOICE_DELEGATION_UPDATES   = local.runtime_tuning.voice_delegation_updates
    }, var.app_environment.model.audio != null ? {
    CALLER_AUDIO_DEPLOYMENT = module.model_access.audio_deployment
    } : {}, var.app_environment.model.text_fast != null ? {
    CALLER_TEXT_FAST_DEPLOYMENT = module.model_access.text_fast_deployment
    } : {},
    # Without these two, the runtime uses the model and the deployment gpt-live-1.
    module.model_access.live_deployment == "gpt-live-1" && module.model_access.live_model == "gpt-live-1" ? {} : {
      CALLER_LIVE_DEPLOYMENT = module.model_access.live_deployment
      CALLER_LIVE_MODEL      = module.model_access.live_model
    },
    module.model_access.live_other_deployment == null ? {} : {
      CALLER_LIVE_OTHER_DEPLOYMENT = module.model_access.live_other_deployment
      CALLER_LIVE_OTHER_MODEL      = module.model_access.live_other_model
  })

  depends_on = [
    module.secret_store, module.data_store, module.model_access,
    module.recording_endpoint, azurerm_role_assignment.recordings,
    azapi_resource.recording_policy, azurerm_monitor_diagnostic_setting.recordings,
    azurerm_monitor_scheduled_query_rules_alert_v2.recordings,
  ]
}

module "management_app" {
  source = "../modules/container-app"

  name                         = local.apps.management.app_name
  resource_group_name          = azurerm_resource_group.apps.name
  container_app_environment_id = module.container_app_environment.id
  user_assigned_identity_id    = module.management_identity.id
  image_repository             = local.apps.management.image.repository
  image_tag                    = local.apps.management.image.tag
  image_digest                 = local.apps.management.image.digest
  cpu                          = local.apps.management.cpu
  memory                       = local.apps.management.memory
  target_port                  = 3000
  public_access_enabled        = var.environment.public_access.enabled
  allowed_cidrs                = var.environment.public_access.allowed_cidrs
  tags                         = local.tags

  settings = merge(local.recording_settings, local.shell_settings, {
    CALLER_MODE                    = "live"
    AZURE_CLIENT_ID                = module.management_identity.client_id
    CALLER_REVIEW_REFERENCE        = var.app_environment.application.review_reference
    CALLER_REVIEWED_FINGERPRINT    = var.app_environment.application.reviewed_fingerprint
    CALLER_COSMOS_ENDPOINT         = module.data_store.endpoint
    CALLER_COSMOS_DATABASE         = module.data_store.database_name
    CALLER_AUDIT_RETENTION_SECONDS = tostring(var.app_environment.data_store.configuration_audit_ttl)
    CALLER_TENANT_ID               = var.environment.tenant_id
    CALLER_ENTRA_CLIENT_ID         = var.app_environment.identity.management_app_client_id
    CALLER_API_AUDIENCE            = var.app_environment.identity.management_app_client_id
    CALLER_MANAGER_ROLE            = var.app_environment.identity.roles.editor
    CALLER_MANAGER_SCOPE           = "api://${var.app_environment.identity.management_app_client_id}/.default"
    CALLER_TEST_ROLE               = var.app_environment.identity.roles.tester
    CALLER_RUNTIME_ROLE            = var.app_environment.identity.roles.runtime
    CALLER_MANAGEMENT_ORIGIN       = local.management_origin
    CALLER_PUBLIC_ORIGIN           = local.management_origin
    CALLER_RUNTIME_ENDPOINT        = local.runtime_origin
    CALLER_RUNTIME_AUDIENCE        = var.app_environment.identity.runtime_app_client_id
    CALLER_RUNTIME_CLIENT_ID       = data.azurerm_user_assigned_identity.runtime.client_id
    CALLER_PERMIT_ISSUER           = local.management_origin
    CALLER_PERMIT_AUDIENCE         = local.runtime_origin
    CALLER_SIGNING_KEY_ID          = module.permit_key.key_id
    }, var.app_environment.application.management_shell == "v2" ? {
    CALLER_MANAGEMENT_SHELL = "v2"
    } : {}, var.app_environment.data_store.notifications_enabled ? {
    CALLER_NOTIFICATION_STORAGE = "enabled"
    } : {}, local.evaluation_enabled ? {
    CALLER_EVALUATION_STORAGE = "https://${var.app_environment.evaluation.storage_account}.blob.core.windows.net"
    } : {}, var.app_environment.data_store.drafts_enabled ? {
    CALLER_DRAFT_STORAGE = "enabled"
    } : {}, var.app_environment.identity.roles.approver != null ? {
    CALLER_APPROVER_ROLE = var.app_environment.identity.roles.approver
    } : {}, var.app_environment.application.quality_gate_required ? {
    CALLER_QUALITY_GATE = "required"
    } : {}, var.app_environment.application.mcp_servers_enabled ? {
    CALLER_MCP_SERVERS = "enabled"
  } : {})

  # Secrets reach the container only as Key Vault references.
  secret_references = {
    CALLER_ENTRA_CLIENT_SECRET = module.signin_secret.secret_id
    CALLER_SIGNING_KEY_PEM     = module.permit_private_key_secret.secret_id
  }

  depends_on = [
    module.secret_store, module.data_store, module.data_store_endpoint,
    module.evaluation_endpoint, azurerm_role_assignment.evaluation,
    module.recording_endpoint, azurerm_role_assignment.recordings,
    azapi_resource.recording_policy, azurerm_monitor_diagnostic_setting.recordings,
    azurerm_monitor_scheduled_query_rules_alert_v2.recordings,
  ]
}
