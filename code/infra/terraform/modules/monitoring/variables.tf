variable "workspace_name" {
  description = "Name of the Log Analytics workspace."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group of the monitoring resources."
  type        = string
}

variable "location" {
  description = "Azure region of the monitoring resources."
  type        = string
}

variable "retention_days" {
  description = "Log retention in days, 30 to 730."
  type        = number

  validation {
    condition     = var.retention_days >= 30 && var.retention_days <= 730
    error_message = "monitoring.retention_days must be between 30 and 730."
  }
}

variable "daily_cap_gb" {
  description = "Daily ingestion cap in GB."
  type        = number
}

variable "action_group" {
  description = "Action group name, short name (at most 12 characters) and e-mail receivers by name."
  type = object({
    name            = string
    short_name      = string
    email_receivers = map(string)
  })

  validation {
    condition     = length(var.action_group.short_name) <= 12 && length(var.action_group.email_receivers) > 0
    error_message = "The action group needs a short name of at most 12 characters and at least one receiver."
  }
}

variable "alerts" {
  description = "Alert owner, runbook link and thresholds. An alert without an owner and a runbook URL is rejected."
  type = object({
    owner          = string
    runbook_url    = string
    http_5xx_count = number
    restart_count  = number
    cpu_percent    = number
    memory_percent = number
    latency_ms     = optional(number, 3000)
  })

  validation {
    condition     = length(trimspace(var.alerts.owner)) > 0 && startswith(var.alerts.runbook_url, "https://")
    error_message = "Every alert needs an owner and an https runbook URL."
  }
}

variable "monthly_model_budget" {
  description = "Monthly cost of the account with the models that the action group hears of at 80 % and 100 %, in the billing currency. Without it, no budget is planned."
  type        = number
  default     = null

  validation {
    condition     = var.monthly_model_budget == null ? true : var.monthly_model_budget > 0
    error_message = "monitoring.monthly_model_budget must be more than 0. Leave it out for no budget."
  }
}

variable "resource_group_id" {
  description = "Resource ID of the resource group that the budget belongs to."
  type        = string
}

variable "model_account_id" {
  description = "Resource ID of the account with the models, the only cost that the budget counts."
  type        = string
}

variable "records_enabled" {
  description = "Create the conversation metadata drop alert, together with the storage and independent of test audio."
  type        = bool
  default     = false
  nullable    = false
}

variable "app_ids" {
  description = "Resource IDs of the container apps to alert on, by app name."
  type        = map(string)
}

variable "tags" {
  description = "Tags applied to every resource of the module."
  type        = map(string)
  default     = {}
}
