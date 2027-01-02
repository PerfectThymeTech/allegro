output "zone_ids" {
  description = "Map from purpose (cosmos, vault, openai, cognitive, ai_services, monitor, oms, ods, agentsvc, blob) to private DNS zone ID."
  value       = local.zone_ids
}
