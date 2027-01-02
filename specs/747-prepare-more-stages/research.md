# Research: Prepare more stages and share what can be shared

## Trial

On 2027-01-02, the whole design except tests and documents was built in a copy of the repository,
outside the working tree. Terraform ran with mocked providers, without access to Azure.

| Question | Result |
| --- | --- |
| How many lines? | 80 new and 5 removed in 11 Terraform files, see the [plan](plan.md#lines-for-each-file) |
| Does the plan of `int` change? | No. With the real file of `int`, the planned resources and outputs before and after are identical: `state` 7, `bootstrap` 28, `app_environment` 84 |
| What does an entry for `tst` in the file of `int` do? | The `state` root adds 2 containers and 2 rights. Nothing else is added, changed or removed |
| Does a sharing `tst` plan? | `bootstrap` has 10 links and no zone, and the links point to the zones of `int`. `app_environment` plans 73 resources |
| Do the checks accept the example? | Yes, beside the real `int`, which passes unchanged. Selecting `tst` is refused in the real tree, and the `state` root is refused for it |
| Do they refuse the rest? | Yes, 15 edited copies, among them production, another account, another group and another container. A file without `state` is reported as today |
| Do the existing tests pass? | All Terraform tests of the changed roots and modules pass. Of 636 tests of the three scripts, 635 pass. `test_each_root_receives_only_the_environment_and_its_own_object` expects exactly two values for the state and now gets the container too, so its expectation changes |

Six existing mocked runs of `app_environment` that apply first differ between two executions of the
old code as well, because the mock makes up random IDs. They prove nothing about a change, so the
comparison uses a plan of the real file without an apply.

The example of the trial still had the two app registrations and the user group of `int`, which FR-011
forbids. The checks accepted that, because they don't compare these IDs between stages. So T004 tests
the example for it, and the checklist names these values.

**Not proven without Azure**: that the deployment of `tst` can link and use the zones with the named
right, also from another subscription, and that the lock blocks removing a container.

**Not run in the trial**: the security scan of the Terraform code and `ci.py check`.

## Decisions

**The owner creates the storage areas, in its own file (Q4).** If the sharing stage ran the `state`
root itself, it would need the right to manage the account of `int`, and the root would need a second
way without the account.

**One value for all zones (Q3).** Ten separate IDs could be incomplete or mixed. The names of the
zones are fixed in the module, so the group is enough.

**The references are compared with the file of `int` (Q5).** A wrong account or group is found in the
pull request and not during the first deployment.

**No check that `int` names the stage.** A forgotten entry stops the first step of the new stage with
a refused access, before anything is created. The checklist has the order.

Rejected: a separate subscription for shared things (a new thing to own, and the resources of `int`
would have to move), and sharing the network, models, data, keys or logs (the issue and the
constitution keep them apart).

## What is worth sharing

| Resource | Decision | Main reason |
| --- | --- | --- |
| State account | Test stages use the one of `int`, production has its own (Q1) | 0.0392 USD per GB and month, so the gain is less setup, not money |
| Private DNS zones | Test stages use those of `int`, production has its own (Q2) | 10 zones at 0.50 USD, so 5 USD a month for each stage |
| Images | One set for all | Every stage must run what was tested |
| Network, models, database, storage, vault, identities, logs | One for each stage | Data, keys and quota stay apart |

These are list prices of 2027-01-02, without requests, queries, tax or discounts. The state price is
for geo-redundant storage in Sweden Central. The document gets the prices of the other resources from
the [price list of Azure](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices),
with region and date. Durations that nobody measured are marked as estimates.

## Facts from Microsoft and HashiCorp

- With Entra ID, the state backend needs *Storage Blob Data Contributor* on the container. It needs the
  subscription and resource group only if it has to look up the address
  ([azurerm backend](https://developer.hashicorp.com/terraform/language/backend/azurerm)). So a stage in
  another subscription can use the account, and needs no right on the account itself.
- A delete lock also prevents deleting role assignments, and stops deletions that go through Azure
  Resource Manager
  ([locks](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/lock-resources)).
- A private DNS zone can't be deleted while any network link exists
  ([troubleshooting](https://learn.microsoft.com/en-us/troubleshoot/azure/dns/troubleshoot-private-dns-zone-deletion-migration-failure)).
  So `int` can't be taken down before the stages that share its zones.
- Private connections for Azure Monitor use the same names for every stage, and the last one overwrites
  the records
  ([design guide](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/private-link-design)).
  Allegro has no such connection today.
- I found no documented smaller right than *Private DNS Zone Contributor* for using the zones of another
  stage. Whether an own, smaller role is enough can be tried when `tst` is created.
