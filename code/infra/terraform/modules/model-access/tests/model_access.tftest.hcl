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
    condition     = azurerm_cognitive_deployment.live[0].name == "gpt-live-1" && azurerm_cognitive_deployment.live[0].model[0].version == "2026-09-10" && azurerm_cognitive_deployment.live[0].sku[0].capacity == 10
    error_message = "The realtime deployment follows the variable file."
  }

  assert {
    condition     = azurerm_cognitive_deployment.text.version_upgrade_option == "NoAutoUpgrade" && azurerm_cognitive_deployment.live[0].version_upgrade_option == "NoAutoUpgrade"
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

run "the_first_voice_deployment_needs_a_name_of_its_own" {
  command = plan

  variables {
    live = {
      deployment = var.text.deployment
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

run "creates_no_fast_text_model_without_the_value" {
  command = plan

  assert {
    condition     = length(azurerm_cognitive_deployment.text_fast) == 0 && output.text_fast_deployment == null
    error_message = "Without the value there must be no further deployment."
  }
}

run "adds_the_fast_text_model_pinned" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6-luna"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  assert {
    condition = (
      azurerm_cognitive_deployment.text_fast[0].name == "gpt-6-luna" &&
      azurerm_cognitive_deployment.text_fast[0].model[0].name == "gpt-6-luna" &&
      azurerm_cognitive_deployment.text_fast[0].model[0].version == "2026-09-22" &&
      azurerm_cognitive_deployment.text_fast[0].model[0].format == "OpenAI" &&
      azurerm_cognitive_deployment.text_fast[0].sku[0].name == "DataZoneStandard" &&
      azurerm_cognitive_deployment.text_fast[0].sku[0].capacity == 50 &&
      azurerm_cognitive_deployment.text_fast[0].version_upgrade_option == "NoAutoUpgrade" &&
      output.text_fast_deployment == "gpt-6-luna"
    )
    error_message = "The fast text deployment follows the variable file, and its version never changes on its own."
  }

  assert {
    condition     = azurerm_cognitive_deployment.text.name == "gpt-6.2-sol" && output.text_deployment == "gpt-6.2-sol"
    error_message = "The present text deployment must stay as it is."
  }
}

run "the_fast_text_model_refuses_the_name_of_the_text_model" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6.2-sol"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_the_reserved_name" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-live-1"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_an_empty_model" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6-luna"
      model      = ""
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_an_empty_version" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6-luna"
      model      = "gpt-6-luna"
      version    = ""
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_another_deployment_type" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6-luna"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "Premium"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_a_capacity_below_one" {
  command = plan

  variables {
    text_fast = {
      deployment = "gpt-6-luna"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 0
    }
  }

  expect_failures = [var.text_fast]
}

run "the_fast_text_model_refuses_the_name_of_a_voice_or_speech_model" {
  command = plan

  variables {
    live = {
      deployment = "voice"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
    audio = {
      deployment = "speech"
      model      = "gpt-audio-1.5"
      version    = "2026-02-23"
      sku        = "GlobalStandard"
      capacity   = 1
    }
    text_fast = {
      deployment = "speech"
      model      = "gpt-6-luna"
      version    = "2026-09-22"
      sku        = "DataZoneStandard"
      capacity   = 50
    }
  }

  expect_failures = [var.text_fast]
}

run "one_voice_deployment_without_the_new_values" {
  command = plan

  assert {
    condition = (
      length(azurerm_cognitive_deployment.live) == 1 &&
      length(azurerm_cognitive_deployment.live_alternate) == 0 &&
      output.live_deployment == "gpt-live-1" &&
      output.live_model == "gpt-live-1"
    )
    error_message = "The values of today give one voice deployment, and it is the one in use."
  }
}

run "adds_the_second_voice_deployment_pinned" {
  command = plan

  variables {
    live_alternate = {
      deployment = "voice-next"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 5
    }
  }

  assert {
    condition = (
      azurerm_cognitive_deployment.live[0].name == "gpt-live-1" &&
      azurerm_cognitive_deployment.live_alternate[0].name == "voice-next" &&
      azurerm_cognitive_deployment.live_alternate[0].model[0].name == "gpt-live-1.1" &&
      azurerm_cognitive_deployment.live_alternate[0].model[0].version == "2026-11-19" &&
      azurerm_cognitive_deployment.live_alternate[0].sku[0].name == "GlobalStandard" &&
      azurerm_cognitive_deployment.live_alternate[0].sku[0].capacity == 5 &&
      azurerm_cognitive_deployment.live_alternate[0].version_upgrade_option == "NoAutoUpgrade" &&
      output.live_deployment == "gpt-live-1" &&
      output.live_other_deployment == "voice-next" &&
      output.live_other_model == "gpt-live-1.1"
    )
    error_message = "The second voice deployment follows the variable file and changes nothing about the first."
  }
}

run "the_choice_names_the_voice_in_use" {
  command = plan

  variables {
    live_alternate = {
      deployment = "voice-next"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
    live_in_use = "voice-next"
  }

  assert {
    condition = (
      azurerm_cognitive_deployment.live[0].name == "gpt-live-1" &&
      output.live_deployment == "voice-next" &&
      output.live_model == "gpt-live-1.1" &&
      output.live_other_deployment == "gpt-live-1" &&
      output.live_other_model == "gpt-live-1"
    )
    error_message = "The choice changes only the outputs."
  }
}

run "the_first_voice_deployment_can_be_taken_out" {
  command = plan

  variables {
    live = null
    live_alternate = {
      deployment = "gpt-live-1.2"
      model      = "gpt-live-1.2"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
    live_in_use = "gpt-live-1.2"
  }

  assert {
    condition = (
      length(azurerm_cognitive_deployment.live) == 0 &&
      length(azurerm_cognitive_deployment.live_alternate) == 1 &&
      output.live_deployment == "gpt-live-1.2" &&
      output.live_other_deployment == null &&
      output.live_other_model == null
    )
    error_message = "Either place works alone."
  }
}

run "an_unknown_voice_model_is_rejected" {
  command = plan

  variables {
    live = {
      deployment = "gpt-live-2"
      model      = "gpt-live-2"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.live]
}

run "an_unknown_second_voice_model_is_rejected" {
  command = plan

  variables {
    live_alternate = {
      deployment = "gpt-realtime"
      model      = "gpt-realtime"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.live_alternate]
}

run "the_second_voice_deployment_needs_a_name_of_its_own" {
  command = plan

  variables {
    live_alternate = {
      deployment = "gpt-live-1"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.live_alternate]
}

run "the_voice_in_use_must_exist" {
  command = plan

  variables {
    live_alternate = {
      deployment = "gpt-live-1.1"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
    live_in_use = "gpt-live-1.2"
  }

  expect_failures = [var.live_in_use]
}

run "the_second_place_alone_needs_the_choice" {
  command = plan

  variables {
    live = null
    live_alternate = {
      deployment = "gpt-live-1.1"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.live_in_use]
}

run "a_voice_deployment_is_required" {
  command = plan

  variables {
    live = null
  }

  expect_failures = [var.live_in_use]
}

run "the_speech_model_cannot_have_the_reserved_name" {
  command = plan

  variables {
    live = {
      deployment = "voice"
      model      = "gpt-live-1.1"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
    audio = {
      deployment = "gpt-live-1"
      model      = "gpt-audio-1.5"
      version    = "2026-11-19"
      sku        = "GlobalStandard"
      capacity   = 10
    }
  }

  expect_failures = [var.audio]
}
