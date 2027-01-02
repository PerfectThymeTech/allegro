variable "environment" {
  description = "Environment identity, subscription, region, tags and public access setting from the environment variable file."
  type = object({
    name            = string
    tenant_id       = string
    subscription_id = string
    client_id       = string
    location        = string
    tags            = map(string)
    public_access = optional(object({
      enabled       = optional(bool, false)
      allowed_cidrs = optional(list(string), [])
    }), {})
  })

  validation {
    condition     = contains(["int", "dev", "tst", "prd"], var.environment.name)
    error_message = "environment.name must be one of int, dev, tst or prd."
  }

  validation {
    condition = alltrue([
      for id in [var.environment.tenant_id, var.environment.subscription_id, var.environment.client_id] :
      can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", id))
    ])
    error_message = "environment.tenant_id, environment.subscription_id and environment.client_id must be GUIDs."
  }

  validation {
    condition     = can(regex("^[a-z0-9]{3,30}$", var.environment.location))
    error_message = "environment.location must be an Azure region name such as swedencentral."
  }

  validation {
    condition     = contains(keys(var.environment.tags), "owner")
    error_message = "environment.tags must include owner."
  }

  validation {
    condition     = !var.environment.public_access.enabled || length(var.environment.public_access.allowed_cidrs) > 0
    error_message = "environment.public_access.allowed_cidrs is required when public access is enabled."
  }

  validation {
    condition     = alltrue([for c in var.environment.public_access.allowed_cidrs : can(cidrhost(c, 0))])
    error_message = "environment.public_access.allowed_cidrs must contain valid CIDR ranges."
  }
}

variable "state" {
  description = "Coordinates of the remote state storage, used to read the bootstrap outputs. The state object of the environment variable file."
  type = object({
    resource_group_name  = string
    storage_account_name = string
    container_name       = optional(string, "tfstate")
  })
}

variable "app_environment" {
  description = "Services, images, identities and references from the app_environment object of the environment variable file."
  type = object({
    resource_group_name = string

    # Optional private evaluation AI services (#192); absent creates nothing.
    # Kept raw so validation sees undeclared attributes before any conversion;
    # local.synthetic_schema lists the closed schema.
    synthetic_evaluation = optional(any)

    recordings = optional(object({
      account_name = string
      enabled      = optional(bool, false)
    }))

    # Lets the workflow move-version.yml publish here; absent creates nothing. The subject has the IDs of owner and repository.
    version_move = optional(object({ repository = string, subject = string }))

    container_apps = object({
      environment_name = string
      runtime = object({
        app_name = string
        image = object({
          repository = string
          tag        = optional(string)
          digest     = optional(string)
        })
        cpu    = optional(number, 0.5)
        memory = optional(string, "1Gi")
      })
      management = object({
        app_name = string
        image = object({
          repository = string
          tag        = optional(string)
          digest     = optional(string)
        })
        cpu    = optional(number, 0.5)
        memory = optional(string, "1Gi")
      })
    })

    identity = object({
      resource_group_name      = string
      management_app_client_id = string
      runtime_app_client_id    = string
      runtime_identity_name    = string
      roles = object({
        editor     = string
        tester     = string
        runtime    = string
        management = string
        # Set it only where the approver role exists; the identity script creates it.
        approver = optional(string)
      })
      user_group_id = string
    })

    model = object({
      account_name = string
      text = object({
        deployment = string
        model      = string
        version    = string
        sku        = string
        capacity   = number
      })
      # Two equal places for a voice deployment, and the name of the one that speaks. The validations below
      # refuse any other field.
      live           = optional(any)
      live_alternate = optional(any)
      live_in_use    = optional(string)
      # Optional speech model with the fields of text. The validation below refuses any other field.
      audio = optional(any)
      # Optional second, faster text model with the fields of text. The validation below refuses any other field.
      text_fast = optional(any)
    })

    # Preserve unknown keys and raw types for validation before object conversion.
    evaluation = optional(any)

    data_store = object({
      name                    = string
      backup_tier             = optional(string, "Continuous7Days")
      configuration_audit_ttl = number
      call_session_ttl        = number
      call_audit_ttl          = number
      # Adds the notifications container, the console's access to it and its setting together.
      notifications_enabled = optional(bool, false)
      # Creates the conversation records storage, its access and alert. It can't be taken back with this value.
      records_storage_enabled = optional(bool, false)
      # Adds only the console's setting. Drafts use the configuration container and its access.
      drafts_enabled = optional(bool, false)
    })

    secret_store = object({
      name             = string
      soft_delete_days = optional(number, 30)
    })

    signing_key = object({
      key_id = string
      # Public keys of earlier pairs the runtime still accepts during a rotation overlap (FR-051).
      previous_public_keys = optional(map(string), {})
    })

    application = object({
      review_reference        = string
      reviewed_fingerprint    = string
      available_live_sessions = number
      max_input_tokens        = number
      max_output_tokens       = number
      voice                   = string
      live_region             = string
      text_history_ttl        = optional(number, 86400)
      records_enabled         = optional(bool, false)
      record_production_ttl   = optional(number, 7776000)
      record_test_ttl         = optional(number, 2592000)
      management_shell        = optional(string, "legacy")
      shell_v2 = optional(object({
        environment_name        = string
        environment_description = string
        tenant_display_name     = string
      }))
      # true: only a draft that passed its quality run can be published (docs/runbooks/platform.md).
      quality_gate_required = optional(bool, false)
      # true: editors can add public MCP servers that only read (docs/configuration-guide.md).
      mcp_servers_enabled = optional(bool, false)
      # Optional runtime tuning of feature 007; an unset value keeps the runtime default.
      tuning = optional(object({
        transcription_wait_seconds = optional(number)
        reasoning_effort           = optional(string)
        voice_delegation_updates   = optional(bool)
      }), {})
    })

    monitoring = object({
      workspace_name = string
      retention_days = number
      daily_cap_gb   = number
      action_group = object({
        name            = string
        short_name      = string
        email_receivers = map(string)
      })
      # Monthly cost of the models that sends an e-mail at 80 % and 100 %; no budget without it.
      monthly_model_budget = optional(number)
      alerts = object({
        owner          = string
        runbook_url    = string
        http_5xx_count = number
        restart_count  = number
        cpu_percent    = number
        memory_percent = number
      })
    })
  })

  validation {
    condition = var.app_environment.synthetic_evaluation == null ? true : try(alltrue(flatten([
      for name, node in {
        evaluation = var.app_environment.synthetic_evaluation
        names      = var.app_environment.synthetic_evaluation.names
        evidence   = var.app_environment.synthetic_evaluation.evidence
        model      = var.app_environment.synthetic_evaluation.evidence.model
        language   = var.app_environment.synthetic_evaluation.evidence.language
        network    = var.app_environment.synthetic_evaluation.evidence.network
        handling   = var.app_environment.synthetic_evaluation.evidence.handling
        sizing     = var.app_environment.synthetic_evaluation.evidence.sizing
        } : [
        toset(keys(node)) == toset(keys(local.synthetic_schema[name])),
        [for key, kind in local.synthetic_schema[name] : can(regex(local.synthetic_kinds[kind], jsonencode(node[key])))]
      ]
    ])), false)
    error_message = "synthetic_evaluation accepts exactly names, capacity, language_tier and the five evidence items with their documented fields: no attribute may be missing or unknown, and each must be a string, number or object as documented."
  }

  validation {
    condition = var.app_environment.synthetic_evaluation == null ? true : try(
      var.environment.name == "int" && var.environment.location == "swedencentral" &&
      alltrue([for name in values(var.app_environment.synthetic_evaluation.names) :
        can(regex("^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", name)) && name != var.app_environment.model.account_name
      ]) &&
      var.app_environment.synthetic_evaluation.names.model != var.app_environment.synthetic_evaluation.names.language &&
      contains(["S", "S0"], var.app_environment.synthetic_evaluation.language_tier) &&
      var.app_environment.synthetic_evaluation.capacity > 0 &&
      floor(var.app_environment.synthetic_evaluation.capacity) == var.app_environment.synthetic_evaluation.capacity,
      false
    )
    error_message = "synthetic_evaluation requires int in Sweden Central, two distinct lowercase account names of one DNS label (at most 63 characters) other than the runtime model account, Language tier S or S0 and a positive whole capacity."
  }

  validation {
    condition = var.app_environment.evaluation == null ? true : try(
      length(setsubtract(keys(var.app_environment.evaluation), ["storage_account", "enabled"])) == 0 &&
      contains(["true", "false"], jsonencode(try(var.app_environment.evaluation.enabled, false))) &&
      jsonencode(var.app_environment.evaluation.storage_account) == jsonencode(tostring(var.app_environment.evaluation.storage_account)) &&
      can(regex("^[a-z0-9]{3,24}$", var.app_environment.evaluation.storage_account)) &&
      var.app_environment.evaluation.storage_account != var.state.storage_account_name &&
      var.app_environment.evaluation.storage_account != try(var.app_environment.recordings.account_name, null) &&
      var.environment.name == "int" &&
      var.environment.location == "swedencentral",
      false
    )
    error_message = "app_environment.evaluation accepts only a distinct storage_account string of 3-24 lowercase letters or digits and an optional boolean enabled, in the int environment in Sweden Central."
  }

  validation {
    condition = alltrue([
      for place in [var.app_environment.model.live, var.app_environment.model.live_alternate] :
      place == null ? true : try(
        toset(keys(place)) == toset(["deployment", "model", "version", "sku", "capacity"]),
        false
      )
    ])
    error_message = "app_environment.model.live and app_environment.model.live_alternate accept exactly deployment, model, version, sku and capacity."
  }

  validation {
    condition = var.app_environment.model.audio == null ? true : try(
      toset(keys(var.app_environment.model.audio)) == toset(["deployment", "model", "version", "sku", "capacity"]),
      false
    )
    error_message = "app_environment.model.audio accepts exactly deployment, model, version, sku and capacity."
  }

  validation {
    condition = var.app_environment.model.text_fast == null ? true : try(
      toset(keys(var.app_environment.model.text_fast)) == toset(["deployment", "model", "version", "sku", "capacity"]),
      false
    )
    error_message = "app_environment.model.text_fast accepts exactly deployment, model, version, sku and capacity."
  }

  validation {
    condition = var.app_environment.application.management_shell == "legacy" || (
      var.app_environment.application.management_shell == "v2" &&
      var.environment.name == "int" && var.app_environment.application.shell_v2 != null
    )
    error_message = "management_shell must be legacy or v2; v2 requires int and the complete shell_v2 group."
  }

  validation {
    condition     = !var.app_environment.application.quality_gate_required || try(var.app_environment.evaluation.enabled == true, false)
    error_message = "app_environment.evaluation.enabled must be true, because app_environment.application.quality_gate_required is true."
  }

  validation {
    condition     = !var.app_environment.application.quality_gate_required || var.app_environment.data_store.drafts_enabled
    error_message = "app_environment.data_store.drafts_enabled must be true, because app_environment.application.quality_gate_required is true."
  }

  validation {
    condition     = !var.app_environment.application.quality_gate_required || var.app_environment.application.management_shell == "v2"
    error_message = "app_environment.application.management_shell must be v2, because app_environment.application.quality_gate_required is true."
  }

  validation {
    condition = var.app_environment.version_move == null ? true : (
      can(regex("^repo:[A-Za-z0-9-]+@[0-9]+/[A-Za-z0-9._-]+@[0-9]+$", var.app_environment.version_move.subject)) &&
      replace(var.app_environment.version_move.subject, "/@[0-9]+/", "") == "repo:${var.app_environment.version_move.repository}" &&
      var.app_environment.data_store.drafts_enabled && var.app_environment.application.management_shell == "v2"
    )
    error_message = "version_move needs repository as owner/name, subject as repo:owner@ID/name@ID of the same repository, drafts_enabled and management_shell v2."
  }

  validation {
    condition = var.app_environment.application.shell_v2 == null ? true : alltrue([
      for label in values(var.app_environment.application.shell_v2) :
      label == null ? false : label == trimspace(label) && can(regex("^[\\p{L}\\p{M}\\p{N}\\p{P}\\p{S} ]+$", label))
    ])
    error_message = "Shell v2 requires complete, nonempty, trimmed and printable display labels."
  }

  validation {
    condition = var.app_environment.recordings == null ? true : (
      can(regex("^[a-z0-9]{3,24}$", var.app_environment.recordings.account_name)) &&
      var.app_environment.recordings.account_name != var.state.storage_account_name &&
      (!var.app_environment.recordings.enabled || var.environment.name == "int")
    )
    error_message = "Recordings require a dedicated Azure storage account name. Only int may enable test recording."
  }

  validation {
    condition = alltrue([
      for time in [
        { ttl = var.app_environment.application.record_production_ttl, longest = 7776000 },
        { ttl = var.app_environment.application.record_test_ttl, longest = 2592000 },
      ] : time.ttl >= 1 && time.ttl <= time.longest && floor(time.ttl) == time.ttl
    ])
    error_message = "record_production_ttl must be whole seconds from 1 to 7776000 (90 days), and record_test_ttl from 1 to 2592000 (30 days)."
  }

  validation {
    condition     = var.app_environment.data_store.records_storage_enabled || !var.app_environment.application.records_enabled
    error_message = "application.records_enabled requires data_store.records_storage_enabled."
  }

  validation {
    condition = alltrue([
      for app in [var.app_environment.container_apps.runtime, var.app_environment.container_apps.management] :
      (app.image.tag == null) != (app.image.digest == null)
    ])
    error_message = "app_environment.container_apps image must set exactly one of tag and digest."
  }

  validation {
    condition = (
      var.app_environment.application.tuning.transcription_wait_seconds == null ? true : (
        var.app_environment.application.tuning.transcription_wait_seconds >= 0 &&
        var.app_environment.application.tuning.transcription_wait_seconds <= 2 &&
        can(regex("^[0-9](\\.[0-9]{1,3})?$", tostring(var.app_environment.application.tuning.transcription_wait_seconds)))
      )
    )
    error_message = "app_environment.application.tuning.transcription_wait_seconds must be 0 to 2 with at most 3 decimals."
  }

  validation {
    condition = (
      var.app_environment.application.tuning.reasoning_effort == null ? true :
      contains(["minimal", "low", "medium"], var.app_environment.application.tuning.reasoning_effort)
    )
    error_message = "app_environment.application.tuning.reasoning_effort must be minimal, low or medium."
  }

  validation {
    condition     = contains(["canadacentral", "centralus", "eastus2", "swedencentral"], var.app_environment.application.live_region)
    error_message = "app_environment.application.live_region must be canadacentral, centralus, eastus2 or swedencentral."
  }

  validation {
    condition     = var.app_environment.application.available_live_sessions >= 5 && var.app_environment.application.available_live_sessions <= 10000
    error_message = "app_environment.application.available_live_sessions must be between 5 and 10000."
  }

  # The runtime reserves 4096 tokens plus 1024 per tool; community agents carry at least four tools.
  validation {
    condition     = var.app_environment.application.max_input_tokens >= 16384 && var.app_environment.application.max_input_tokens <= 131072
    error_message = "app_environment.application.max_input_tokens must be between 16384 and 131072; smaller limits refuse every community agent's model request."
  }

  validation {
    condition = (
      length(var.app_environment.signing_key.previous_public_keys) <= 3 &&
      !contains(keys(var.app_environment.signing_key.previous_public_keys), var.app_environment.signing_key.key_id) &&
      alltrue([for k in keys(var.app_environment.signing_key.previous_public_keys) : can(regex("^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$", k))])
    )
    error_message = "app_environment.signing_key.previous_public_keys must hold at most three entries with valid key IDs that differ from key_id."
  }

  validation {
    condition = (
      can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.app_environment.identity.runtime_app_client_id)) &&
      var.app_environment.identity.runtime_app_client_id != var.app_environment.identity.management_app_client_id
    )
    error_message = "app_environment.identity.runtime_app_client_id must be a GUID that differs from management_app_client_id."
  }

  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.app_environment.identity.user_group_id))
    error_message = "app_environment.identity.user_group_id must be a GUID."
  }
}

variable "management_signin_secret" {
  description = "Client secret of the management sign-in registration. Supplied through TF_VAR_management_signin_secret and stored in the Key Vault."
  type        = string
  sensitive   = true
}
