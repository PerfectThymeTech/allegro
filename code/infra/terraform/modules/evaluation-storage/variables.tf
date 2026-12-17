variable "name" {
  description = "Globally unique evaluation storage account name."
  type        = string
}

variable "location" {
  description = "Application region for all originals."
  type        = string
}

variable "resource_group_id" {
  description = "Application resource group ID."
  type        = string
}

variable "tags" {
  description = "Environment and ownership tags."
  type        = map(string)
  default     = {}
}
