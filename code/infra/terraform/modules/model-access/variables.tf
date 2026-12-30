variable "name" {
  description = "Name of the Foundry account, also its custom subdomain, so it must be globally unique."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$", var.name))
    error_message = "app_environment.model.account_name must be 2 to 64 lowercase letters, digits or hyphens, starting and ending with a letter or digit."
  }
}

variable "resource_group_name" {
  description = "Resource group of the account."
  type        = string
}

variable "location" {
  description = "Azure region of the account. The root passes application.live_region."
  type        = string
}

variable "tags" {
  description = "Tags applied to the account."
  type        = map(string)
  default     = {}
}

variable "text" {
  description = "Text deployment: deployment name, model, exact version, deployment type and capacity units."
  type = object({
    deployment = string
    model      = string
    version    = string
    sku        = string
    capacity   = number
  })

  validation {
    condition = (
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", var.text.deployment)) &&
      length(var.text.model) > 0 && length(var.text.version) > 0 &&
      contains(["GlobalStandard", "DataZoneStandard", "Standard"], var.text.sku) &&
      var.text.capacity >= 1 && floor(var.text.capacity) == var.text.capacity &&
      var.text.deployment != "gpt-live-1"
    )
    error_message = "app_environment.model.text needs a deployment name other than gpt-live-1, a model, a version, a deployment type of GlobalStandard, DataZoneStandard or Standard, and a whole capacity of at least 1."
  }
}

variable "live" {
  description = "First place for a realtime deployment for speech. Null creates none."
  type = object({
    deployment = string
    model      = string
    version    = string
    sku        = string
    capacity   = number
  })
  default = null

  validation {
    condition = var.live == null ? true : (
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", var.live.deployment)) &&
      contains(["gpt-live-1", "gpt-live-1.1", "gpt-live-1.2"], var.live.model) &&
      length(var.live.version) > 0 &&
      contains(["GlobalStandard", "DataZoneStandard", "Standard"], var.live.sku) &&
      var.live.capacity >= 1 && floor(var.live.capacity) == var.live.capacity &&
      var.live.deployment != var.text.deployment
    )
    error_message = "app_environment.model.live needs a deployment name that differs from the text one, the model gpt-live-1, gpt-live-1.1 or gpt-live-1.2, a version, a deployment type of GlobalStandard, DataZoneStandard or Standard, and a whole capacity of at least 1."
  }
}

variable "live_alternate" {
  description = "Second place for a realtime deployment, with the same rules, so that a new model can exist next to the one in use. Null creates none."
  type = object({
    deployment = string
    model      = string
    version    = string
    sku        = string
    capacity   = number
  })
  default = null

  validation {
    condition = var.live_alternate == null ? true : (
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", var.live_alternate.deployment)) &&
      contains(["gpt-live-1", "gpt-live-1.1", "gpt-live-1.2"], var.live_alternate.model) &&
      length(var.live_alternate.version) > 0 &&
      contains(["GlobalStandard", "DataZoneStandard", "Standard"], var.live_alternate.sku) &&
      var.live_alternate.capacity >= 1 && floor(var.live_alternate.capacity) == var.live_alternate.capacity &&
      !contains([var.text.deployment, try(var.live.deployment, null)], var.live_alternate.deployment)
    )
    error_message = "app_environment.model.live_alternate needs a deployment name that differs from the text and live ones, the model gpt-live-1, gpt-live-1.1 or gpt-live-1.2, a version, a deployment type of GlobalStandard, DataZoneStandard or Standard, and a whole capacity of at least 1."
  }
}

variable "live_in_use" {
  description = "Deployment name of the realtime deployment that the runtime uses. Null uses live."
  type        = string
  default     = null

  validation {
    condition = var.live_in_use == null ? var.live != null : contains(
      [for place in [var.live, var.live_alternate] : try(place.deployment, null)], var.live_in_use
    )
    error_message = "app_environment.model.live_in_use must be the deployment name of live or live_alternate. Only an environment with live can leave it out."
  }
}

variable "audio" {
  description = "Optional deployment of a model that speaks and listens. Null creates none."
  type = object({
    deployment = string
    model      = string
    version    = string
    sku        = string
    capacity   = number
  })
  default = null

  validation {
    condition = var.audio == null ? true : (
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", var.audio.deployment)) &&
      length(var.audio.model) > 0 && length(var.audio.version) > 0 &&
      contains(["GlobalStandard", "DataZoneStandard", "Standard"], var.audio.sku) &&
      var.audio.capacity >= 1 && floor(var.audio.capacity) == var.audio.capacity &&
      !contains(
        ["gpt-live-1", var.text.deployment, try(var.live.deployment, null), try(var.live_alternate.deployment, null)],
        var.audio.deployment
      )
    )
    error_message = "app_environment.model.audio needs a deployment name other than gpt-live-1 that differs from the text and voice ones, a model, a version, a deployment type of GlobalStandard, DataZoneStandard or Standard, and a whole capacity of at least 1."
  }
}

variable "text_fast" {
  description = "Optional second, faster text deployment that an agent can use. Null creates none."
  type = object({
    deployment = string
    model      = string
    version    = string
    sku        = string
    capacity   = number
  })
  default = null

  validation {
    condition = var.text_fast == null ? true : (
      can(regex("^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$", var.text_fast.deployment)) &&
      length(trimspace(var.text_fast.model)) > 0 && length(trimspace(var.text_fast.version)) > 0 &&
      contains(["GlobalStandard", "DataZoneStandard", "Standard"], var.text_fast.sku) &&
      var.text_fast.capacity >= 1 && floor(var.text_fast.capacity) == var.text_fast.capacity &&
      !contains(
        [
          "gpt-live-1", var.text.deployment, try(var.live.deployment, null),
          try(var.live_alternate.deployment, null), try(var.audio.deployment, null)
        ],
        var.text_fast.deployment
      )
    )
    error_message = "app_environment.model.text_fast needs a deployment name other than gpt-live-1 that differs from every other one, a model, a version, a deployment type of GlobalStandard, DataZoneStandard or Standard, and a whole capacity of at least 1."
  }
}

variable "runtime_principal_id" {
  description = "Object ID of the runtime's identity, which receives the least role that allows model calls."
  type        = string
}
