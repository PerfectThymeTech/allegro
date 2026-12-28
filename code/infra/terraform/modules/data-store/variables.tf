variable "name" {
  description = "Cosmos DB account name, globally unique."
  type        = string
}

variable "resource_group_name" {
  description = "Resource group of the account."
  type        = string
}

variable "location" {
  description = "Azure region of the account."
  type        = string
}

variable "database_name" {
  description = "Name of the SQL database that holds the containers."
  type        = string
  default     = "caller"
}

variable "backup_tier" {
  description = "Continuous backup tier, Continuous7Days or Continuous30Days."
  type        = string
  default     = "Continuous7Days"

  validation {
    condition     = contains(["Continuous7Days", "Continuous30Days"], var.backup_tier)
    error_message = "The backup tier must be Continuous7Days or Continuous30Days."
  }
}

variable "configuration_audit_ttl" {
  description = "Default time to live in seconds for configuration audit items."
  type        = number
}

variable "call_audit_ttl" {
  description = "Default time to live in seconds for call audit items."
  type        = number
}

variable "call_session_ttl" {
  description = "Default time to live in seconds for call session items."
  type        = number
}

variable "records_enabled" {
  description = "Create the conversation metadata storage, the history projection and its scoped runtime role. It does not start recording."
  type        = bool
  default     = false
  nullable    = false
}

variable "records_principal_id" {
  description = "Runtime managed identity object ID for the dedicated record container role."
  type        = string
  nullable    = false
}

variable "evaluation_storage" {
  description = "Add the three evaluation containers, without expiry or data roles."
  type        = bool
  default     = false
}

variable "evaluation_enabled" {
  description = "Let the management role use the evaluation containers, and expire runs, results and audit entries after 30 days."
  type        = bool
  default     = false
  nullable    = false
}

variable "notifications_enabled" {
  description = "Add the container for the console's notifications, which expire after 30 days."
  type        = bool
  default     = false
  nullable    = false
}

variable "data_roles" {
  description = "Data role assignments by name. Each principal may use only the listed containers."
  type = map(object({
    principal_id = string
    containers   = list(string)
  }))
  default = {}

  validation {
    condition = alltrue([
      for name, role in var.data_roles : alltrue([
        for c in role.containers : contains(["configuration", "configuration-audit", "call-sessions", "call-audit", "text-conversations"], c) || (name == "management" && (
          (c == "notifications" && var.notifications_enabled) ||
          (contains(["evaluation-control", "evaluation-records", "evaluation-audit"], c) && var.evaluation_storage && var.evaluation_enabled)
        ))
      ])
    ])
    error_message = "A data role may name only the five application containers, not conversation-records. Only the management role may also name notifications and the evaluation containers, each while it is enabled."
  }
}

variable "tags" {
  description = "Tags applied to the account."
  type        = map(string)
  default     = {}
}
