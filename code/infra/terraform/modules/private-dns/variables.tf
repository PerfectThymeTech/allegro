variable "resource_group_name" {
  description = "Resource group that holds the private DNS zones."
  type        = string
}

variable "vnet_id" {
  description = "Resource ID of the virtual network that the zones are linked to."
  type        = string
}

variable "shared_resource_group_id" {
  description = "Resource group ID of another stage whose zones this stage links. Null creates own zones."
  type        = string
  default     = null
}

variable "link_suffix" {
  description = "End of each link name. It keeps the links of several stages to one zone apart."
  type        = string
  default     = ""
}

variable "tags" {
  description = "Tags applied to every resource of the module."
  type        = map(string)
  default     = {}
}
