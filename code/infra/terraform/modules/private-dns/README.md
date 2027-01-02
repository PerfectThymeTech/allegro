# private-dns

Creates one private DNS zone for each private-link purpose the environment uses, and links each zone to
the virtual network. A test stage can link the zones of another stage instead.

## Purpose

Private endpoints resolve through these zones. Bootstrap owns the zones so a customer network can supply
its own (FR-005, FR-045).

## Inputs

See [variables.tf](variables.tf): the resource group and the virtual network ID. With
`shared_resource_group_id` the module creates no zone and links the ten zones in that resource group,
which can be in another subscription. `link_suffix` keeps the link names of several stages apart.

## Outputs

See [outputs.tf](outputs.tf): a map from purpose to zone ID, with own and with shared zones.

## Behavior and failure

The module creates no DNS record. Records are created by the zone groups of the private endpoints.
With shared zones, the plan doesn't check that they exist. A missing zone fails at the first link.

## Security assumptions

Zones are private to the linked networks. Auto-registration is off. With shared zones, each linked network
resolves the names of the private endpoints of all stages that share, but the networks stay separate.
The `bootstrap` root allows shared zones only for `dev` and `tst`, so production has its own.

## References

- [Private endpoint DNS zone values](https://learn.microsoft.com/azure/private-link/private-endpoint-dns)
