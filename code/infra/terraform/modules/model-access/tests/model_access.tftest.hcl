mock_provider "azurerm" {}

variables {
  name                 = "aif-caller-test"
  resource_group_name  = "rg-caller-test-apps"
  location             = "swedencentral"
  tags                 = { owner = "platform-team" }
  runtime_principal_id = "00000000-0000-4000-8000-000000000010"

  text = {
    deployment = "gpt-6.2-sol"
    model      = "gpt-6.2-sol"
    version    = "2026-11-17"
    sku        = "DataZoneStandard"
    capacity   = 50
  }

  live = {
    deployment = "gpt-live-1"
    model      = "gpt-live-1"
    version    = "2026-09-10"
    sku        = "GlobalStandard"
    capacity   = 10
  }
}

run "creates_a_private_foundry_account" {
  command = plan

  assert {
    condition     = azurerm_cognitive_account.this.kind == "AIServices" && azurerm_cognitive_account.this.sku_name == "S0" && azurerm_cognitive_account.this.project_management_enabled
    error_message = "The account must be a Foundry (AIServices) account with project management."
  }

  assert {
    condition     = azurerm_cognitive_account.this.custom_subdomain_name == "aif-caller-test" && azurerm_cognitive_account.this.location == "swedencentral"
    error_message = "The custom subdomain equals the name, so the endpoints follow the name."
  }

  assert {
    condition     = azurerm_cognitive_account.this.local_auth_enabled == false && azurerm_cognitive_account.this.public_network_access_enabled == false
    error_message = "Key access and public network access must be off."
  }

  assert {
    condition     = azurerm_cognitive_account.this.network_acls[0].default_action == "Deny" && azurerm_cognitive_account.this.identity[0].type == "SystemAssigned"
    error_message = "Network rules deny by default and the account has its own identity."
  }
}

run "creates_both_deployments_pinned" {
  command = plan

  assert {
    condition     = azurerm_cognitive_deployment.text.name == "gpt-6.2-sol" && azurerm_cognitive_deployment.text.model[0].name == "gpt-6.2-sol" && azurerm_cognitive_deployment.text.model[0].version == "2026-11-17" && azurerm_cognitive_deployment.text.model[0].format == "OpenAI"
    error_message = "The text deployment follows the variable file."
  }

  assert {
    condition     = azurerm_cognitive_deployment.text.sku[0].name == "DataZoneStandard" && azurerm_cognitive_deployment.text.sku[0].capacity == 50
    error_message = "The text deployment type and capacity follow the variable file."
  }

  assert {
    condition     = azurerm_cognitive_deployment.live.name == "gpt-live-1" && azurerm_cognitive_deployment.live.model[0].version == "2026-09-10" && azurerm_cognitive_deployment.live.sku[0].capacity == 10
    error_message = "The realtime deployment follows the variable file."
  }

  assert {
    condition     = azurerm_cognitive_deployment.text.version_upgrade_option == "NoAutoUpgrade" && azurerm_cognitive_deployment.live.version_upgrade_option == "NoAutoUpgrade"
    error_message = "The reviewed model versions must not change underneath the runtime."
  }
}

run "grants_the_runtime_least_privilege_model_access" {
  command = plan

  assert {
    condition     = azurerm_role_assignment.runtime.role_definition_name == "Cognitive Services OpenAI User" && azurerm_role_assignment.runtime.principal_id == "00000000-0000-4000-8000-000000000010"
    error_message = "The runtime needs the OpenAI user role on the account only."
  }

  assert {
    condition     = output.name == "aif-caller-test" && output.text_deployment == "gpt-6.2-sol" && output.live_deployment == "gpt-live-1"
    error_message = "The outputs name the account and both deployments."
  }
}

run "the_rollback_text_model_stays_valid" {
  command = plan

  # Switching the text model back (docs/runbooks/platform.md) uses these values.
  variables {
    text = {
      deployment = "gpt-6.1-sol"
      model      = "gpt-6.1-sol"
      version    = "2026-09-29"
      sku        = "GlobalStandard"
      capacity   = 50
    }
  }

  assert {
    condition     = azurerm_cognitive_deployment.text.name == "gpt-6.1-sol" && azurerm_cognitive_deployment.text.model[0].version == "2026-09-29" && azurerm_cognitive_deployment.text.sku[0].name == "GlobalStandard" && azurerm_cognitive_deployment.text.sku[0].capacity == 50
    error_message = "The rollback values of the text model must stay valid."
  }
}

run "rejects_an_invalid_account_name" {
  command = plan

  variables {
    name = "Not_A_Valid_Name"
  }

  expect_failures = [var.name]
}

run "identical_deployments_are_rejected" {
  command = plan

  variables {
    text = {
      deployment = "gpt-live-1"
      model      = "gpt-6.2-sol"
      version    = "2026-11-17"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text]
}

run "realtime_deployment_must_be_the_name_the_runtime_requests" {
  command = plan

  variables {
    live = {
      deployment = "realtime"
      model      = "gpt-live-1"
      version    = "2026-09-10"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.live]
}

run "unknown_deployment_type_is_rejected" {
  command = plan

  variables {
    text = {
      deployment = "gpt-6.2-sol"
      model      = "gpt-6.2-sol"
      version    = "2026-11-17"
      sku        = "Premium"
      capacity   = 50
    }
  }

  expect_failures = [var.text]
}

run "capacity_below_one_is_rejected" {
  command = plan

  variables {
    live = {
      deployment = "gpt-live-1"
      model      = "gpt-live-1"
      version    = "2026-09-10"
      sku        = "GlobalStandard"
      capacity   = 0
    }
  }

  expect_failures = [var.live]
}

run "creates_no_speech_model_without_the_value" {
  command = plan

  assert {
    condition     = length(azurerm_cognitive_deployment.audio) == 0 && output.audio_deployment == null
    error_message = "Without the value there must be no third deployment."
  }
}

run "adds_the_speech_model_pinned" {
  command = plan

  variables {
    audio = {
      deployment = "speech"
      model      = "gpt-audio-1.5"
      version    = "2026-02-23"
      sku        = "GlobalStandard"
      capacity   = 1
    }
  }

  assert {
    condition = (
      azurerm_cognitive_deployment.audio[0].name == "speech" &&
      azurerm_cognitive_deployment.audio[0].model[0].name == "gpt-audio-1.5" &&
      azurerm_cognitive_deployment.audio[0].model[0].version == "2026-02-23" &&
      azurerm_cognitive_deployment.audio[0].sku[0].name == "GlobalStandard" &&
      azurerm_cognitive_deployment.audio[0].sku[0].capacity == 1 &&
      output.audio_deployment == "speech"
    )
    error_message = "The speech deployment follows the variable file."
  }

  assert {
    condition     = azurerm_cognitive_deployment.audio[0].version_upgrade_option == "NoAutoUpgrade"
    error_message = "The reviewed model version must not change on its own."
  }
}

run "the_speech_model_needs_a_name_of_its_own" {
  command = plan

  variables {
    audio = {
      deployment = "gpt-6.2-sol"
      model      = "gpt-audio-1.5"
      version    = "2026-02-23"
      sku        = "GlobalStandard"
      capacity   = 1
    }
  }

  expect_failures = [var.audio]
}
