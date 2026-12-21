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
  })
}

variable "app_environment" {
  description = "Services, images, identities and references from the app_environment object of the environment variable file."
  type = object({
    resource_group_name = string

    synthetic_controller = optional(object({
      run_control_sha = optional(string)
      digest          = string
      source_sha      = string
      api_client_id   = string
      owner_id        = string
      reviewers       = set(number)
    }))
    synthetic_evaluation = optional(object({
      mode          = string
      region        = optional(string)
      capacity      = optional(number)
      language_tier = optional(string)
      names = optional(object({
        model      = string
        language   = string
        job        = string
        controller = string
        storage    = string
      }))
      release = optional(object({
        repository_id   = number
        pr              = number
        review_id       = number
        workflow        = string
        control_sha     = string
        run_id          = number
        attempt         = number
        artifact_id     = number
        checksum        = string
        scan            = string
        source_sha      = string
        digest          = string
        profile         = string
        fixture_hash    = string
        image           = string
        model_version   = string
        expected_counts = object({ cases = number, checks = number })
        expected_calls  = object({ model = number, detection = number, pii = number })
      }))
      # value_or_ref is a category-specific object or a sizing reference. A
      # homogeneous list would coerce these payloads before validation.
      evidence = optional(any)
      sizing = optional(object({
        fingerprint = string
        workloads = map(object({
          r           = number
          k           = number
          d           = number
          p           = number
          concurrency = number
          time_budget = number
          maxima      = map(number)
          sources     = list(object({ observed = string, ref = string }))
        }))
        reserve = map(number)
        schedule = object({
          model_calls                 = number
          approval_seconds            = number
          queue_seconds               = number
          startup_seconds             = number
          verification_seconds        = number
          cancellation_margin_seconds = number
          evaluation_seconds          = number
          backlog_cases               = number
          backlog_drain_seconds       = number
        })
        prices = object({
          observed                 = string
          currency                 = string
          per_thousand_tokens      = number
          per_language_transaction = number
          per_cpu_second           = number
          per_gib_second           = number
          control_per_run          = number
          telemetry_per_run        = number
          standing_per_hour        = number
        })
        cost_controls = object({
          cpu               = number
          memory_gib        = number
          replicas          = number
          timeout_seconds   = number
          planned_run       = number # CI plus application backlog, including abandoned calls
          residual_per_hour = number
          alert_threshold   = number
          period_hours      = number
          currency          = string
          recipient         = string
          escalation        = string
        })
      }))
    }))

    recordings = optional(object({
      account_name = string
      enabled      = optional(bool, false)
    }))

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
      live = object({
        deployment = string
        model      = string
        version    = string
        sku        = string
        capacity   = number
      })
    })

    # Preserve unknown keys and raw types for validation before object conversion.
    evaluation = optional(any)

    data_store = object({
      name                    = string
      backup_tier             = optional(string, "Continuous7Days")
      configuration_audit_ttl = number
      call_session_ttl        = number
      call_audit_ttl          = number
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
      management_shell        = optional(string, "legacy")
      shell_v2 = optional(object({
        environment_name        = string
        environment_description = string
        tenant_display_name     = string
      }))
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
    condition = try(
      try(var.app_environment.synthetic_evaluation.mode, "off") == "off" ? var.app_environment.synthetic_controller == null : (
        contains(["enabled", "retire"], var.app_environment.synthetic_evaluation.mode) &&
        (var.app_environment.synthetic_evaluation.mode == "retire" || (
          can(regex("^[0-9a-f]{40}$", var.app_environment.synthetic_controller.run_control_sha)) &&
          var.app_environment.synthetic_controller.run_control_sha != "0000000000000000000000000000000000000000" &&
          var.app_environment.synthetic_controller.run_control_sha != var.app_environment.synthetic_evaluation.release.control_sha
        )) &&
        can(regex("^sha256:[0-9a-f]{64}$", var.app_environment.synthetic_controller.digest)) &&
        alltrue([for revision in [
          var.app_environment.synthetic_controller.source_sha,
          var.app_environment.synthetic_evaluation.release.source_sha,
          var.app_environment.synthetic_evaluation.release.control_sha
        ] : can(regex("^[0-9a-f]{40}$", revision)) && revision != "0000000000000000000000000000000000000000"]) &&
        can(regex("^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", var.app_environment.synthetic_controller.api_client_id)) &&
        !contains([
          lower(var.environment.client_id),
          lower(var.app_environment.identity.management_app_client_id),
          lower(var.app_environment.identity.runtime_app_client_id)
        ], lower(var.app_environment.synthetic_controller.api_client_id)) &&
        can(regex("^[1-9][0-9]*$", var.app_environment.synthetic_controller.owner_id)) &&
        length(var.app_environment.synthetic_controller.reviewers) > 0 &&
        var.app_environment.synthetic_controller.digest != var.app_environment.synthetic_evaluation.release.digest &&
        var.app_environment.synthetic_evaluation.release.image == "ghcr.io/perfectthymetech/allegro/synthetic-evaluation" &&
        var.app_environment.synthetic_evaluation.release.model_version == "2026-09-22" &&
        can(regex("^sha256:[0-9a-f]{64}$", var.app_environment.synthetic_evaluation.release.digest)) &&
        can(regex("^[0-9a-f]{64}$", var.app_environment.synthetic_evaluation.release.fixture_hash))
      ), false
    )
    error_message = "Synthetic delivery requires separate pinned evaluator and controller releases."
  }

  validation {
    condition = var.app_environment.evaluation == null ? true : try(
      length(keys(var.app_environment.evaluation)) == 1 &&
      jsonencode(var.app_environment.evaluation.storage_account) == jsonencode(tostring(var.app_environment.evaluation.storage_account)) &&
      can(regex("^[a-z0-9]{3,24}$", var.app_environment.evaluation.storage_account)) &&
      var.app_environment.evaluation.storage_account != var.state.storage_account_name &&
      var.app_environment.evaluation.storage_account != try(var.app_environment.recordings.account_name, null) &&
      var.environment.name == "int" &&
      var.environment.location == "swedencentral",
      false
    )
    error_message = "app_environment.evaluation accepts only a distinct storage_account string of 3-24 lowercase letters or digits in the int environment in Sweden Central."
  }

  validation {
    condition = var.app_environment.application.management_shell == "legacy" || (
      var.app_environment.application.management_shell == "v2" &&
      var.environment.name == "int" && var.app_environment.application.shell_v2 != null
    )
    error_message = "management_shell must be legacy or v2; v2 requires int and the complete shell_v2 group."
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
