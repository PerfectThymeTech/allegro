resource "azurerm_cognitive_account" "this" {
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location
  kind                = "AIServices"
  sku_name            = "S0"
  tags                = var.tags

  custom_subdomain_name         = var.name
  project_management_enabled    = true
  local_auth_enabled            = false
  public_network_access_enabled = false

  identity {
    type = "SystemAssigned"
  }

  network_acls {
    default_action = "Deny"
  }
}

resource "azurerm_cognitive_deployment" "text" {
  name                   = var.text.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.text.model
    version = var.text.version
  }

  sku {
    name     = var.text.sku
    capacity = var.text.capacity
  }
}

# The two places for a voice deployment are equal, so either can be taken out when it isn't in use.
# The account accepts one deployment change at a time.
resource "azurerm_cognitive_deployment" "live" {
  count = var.live == null ? 0 : 1

  name                   = var.live.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.live.model
    version = var.live.version
  }

  sku {
    name     = var.live.sku
    capacity = var.live.capacity
  }

  depends_on = [azurerm_cognitive_deployment.text]
}

moved {
  from = azurerm_cognitive_deployment.live
  to   = azurerm_cognitive_deployment.live[0]
}

resource "azurerm_cognitive_deployment" "live_alternate" {
  count = var.live_alternate == null ? 0 : 1

  name                   = var.live_alternate.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.live_alternate.model
    version = var.live_alternate.version
  }

  sku {
    name     = var.live_alternate.sku
    capacity = var.live_alternate.capacity
  }

  depends_on = [azurerm_cognitive_deployment.live]
}

locals {
  live_in_use = var.live_in_use == null ? try(var.live.deployment, null) : var.live_in_use
  voice = try(one([
    for place in [var.live, var.live_alternate] : place if try(place.deployment, null) == local.live_in_use
  ]), null)
  # A call starts with this one if the voice in use refuses it.
  other_voice = try(one([
    for place in [var.live, var.live_alternate] : place if try(place.deployment, local.live_in_use) != local.live_in_use
  ]), null)
}

# Only an environment that names a speech model gets it. It waits for the others for the same reason.
resource "azurerm_cognitive_deployment" "audio" {
  count = var.audio == null ? 0 : 1

  name                   = var.audio.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.audio.model
    version = var.audio.version
  }

  sku {
    name     = var.audio.sku
    capacity = var.audio.capacity
  }

  depends_on = [azurerm_cognitive_deployment.live, azurerm_cognitive_deployment.live_alternate]
}

# Only an environment that names a second, faster text model gets it. It comes last, so that adding or removing it
# changes no other deployment.
resource "azurerm_cognitive_deployment" "text_fast" {
  count = var.text_fast == null ? 0 : 1

  name                   = var.text_fast.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.text_fast.model
    version = var.text_fast.version
  }

  sku {
    name     = var.text_fast.sku
    capacity = var.text_fast.capacity
  }

  depends_on = [
    azurerm_cognitive_deployment.text, azurerm_cognitive_deployment.live,
    azurerm_cognitive_deployment.live_alternate, azurerm_cognitive_deployment.audio,
  ]
}

resource "azurerm_role_assignment" "runtime" {
  scope                = azurerm_cognitive_account.this.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = var.runtime_principal_id
}
