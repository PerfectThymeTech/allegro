# Stages

A stage is an [environment](environments.md) with its own file. Today there is one: `int`. This document says
what further stages share, why, what each one costs and what fails together. **No other stage exists**, and
nothing here creates one.

Two prices decide what is worth sharing:

| Shared | List price | What one more stage pays alone |
| --- | --- | --- |
| Private DNS zones | 0.50 USD per zone and month | 10 zones, so **5 USD a month** |
| Storage for the Terraform state | 0.0392 USD per GB and month, stored in two regions | **Less than 0.10 USD a month**, because a state is small |

So sharing saves little money. It saves work: a stage that shares creates no state account and no zones.

- **Test stages** (`dev`, `tst`) share both with `int`.
- **Production** (`prd`) shares neither. Terraform and the checks refuse it.
- Everything that holds data, keys or quota belongs to one stage alone.

```mermaid
flowchart LR
    accTitle: What int, a test stage and production share
    accDescr: From left to right, int, tst and production each have their own network, apps, data, vault, models and logs. tst uses the state account and the private DNS zones of int. Production has its own state account and zones. All three run the same images.
    subgraph INT["int, exists today"]
        IA["Network, apps, data,<br/>vault, models, logs"]
        IS["State account<br/>one pair of containers for each stage"]
        IZ["10 private DNS zones"]
    end
    subgraph TST["tst, not created"]
        TA["Network, apps, data,<br/>vault, models, logs"]
    end
    subgraph PRD["Production, not created"]
        PA["Network, apps, data,<br/>vault, models, logs"]
        PS["State account"]
        PZ["10 private DNS zones"]
    end
    IMG["Images on GitHub"]
    IA --- IS
    IA --- IZ
    IS ---|"own containers"| TA
    IZ ---|"own network link"| TA
    PA --- PS
    PA --- PZ
    TA ~~~ PA
    IMG -.->|"same digest"| IA
    IMG -.->|"same digest"| TA
    IMG -.->|"same digest"| PA
```

## What is shared

The costs are for one more stage with the sizes of the [example](../code/infra/examples/tst/tst.tfvars.json).
[How they were calculated](#prices) is below.

| Resource | Shared? | Why | USD per month for each stage | If it fails |
| --- | --- | --- | --- | --- |
| State account with its containers, lock and rights | Test stages: yes, with `int`. Production: no | One account less to set up. Each stage reaches only its own two containers | Less than 0.10, alone or shared | No sharing stage can be deployed. Running stages go on |
| Private DNS zones | Test stages: yes, with `int`. Production: no | The names are the same in every stage, and one set can serve many networks | 5 alone, 0 shared | New connections to database, vault, storage and models fail in **every** sharing stage and in `int` |
| Links from the zones to the network | No | A link belongs to one network | 0 | Only its stage loses the names |
| Network with subnets, security group and route table | No | Production must never reach test | 0 | The others go on |
| Private endpoints | No | Each one leads to the data of one stage | 22 for three, 37 for five as in `int` | The others go on |
| Images | Yes, all stages | Every stage runs exactly what was tested | 0, the packages are public | Running apps go on. No stage can start a new copy while GitHub's registry is down |
| Container Apps environment and both apps | No | Each stage has its own version, settings and access | 24 when idle to 79 when always busy, and up to 22 for load balancer and address | The others go on |
| Models in Microsoft Foundry | One account for each stage | Tests must never use up the quota of production. Quota counts for each subscription and region, so **production needs its own subscription**. Two stages in one subscription share it even with two accounts | Only what is used. A deployment alone costs nothing | The others go on, unless the region or the model itself fails |
| Database (Cosmos DB) | No | It holds conversations and settings | Only what is used: 0.305 for a million request units, 0.25 for each GB | The others go on |
| Storage for recordings and quality checks | No, and only `int` has them today | They hold voices and test results | 0 while they are off | The others go on |
| Key Vault with the signing key and the sign-in secret | No | A key of test must never open production | Less than 0.10 | The others go on |
| Identities, roles and rights, app registrations | No | Each identity may reach one stage only | 0 | The others go on |
| Logs, metrics and alerts | No | Logs can name people and need their own access | 0 to 90 for logs, at most 1 GB a day. Up to 13 for alerts | The others go on, and only this stage is blind |
| Resource groups | No | They are the border for rights and for taking a stage down | 0 | The others go on |

**One more test stage costs about 70 to 135 USD a month**, before logs, calls and data. Most of it is for
apps that always run. Sharing lowers this by 5 USD.

## The proposal, point by point

| Proposal of [#747](https://github.com/PerfectThymeTech/allegro/issues/747) | Result | Constitution and security |
| --- | --- | --- |
| Share one state account | Only among test stages | Principle VIII asks for an access-controlled, encrypted and locked state. A state can hold secrets, so production stays apart, and nobody gets rights on the whole account |
| Share one set of zones | Only among test stages | Principle II asks for the least rights. A deployment that links its network could disturb the names of `int`. That is acceptable for made-up data, not for production |
| One network for each stage | Yes | Principle II, isolation. Shared zones connect no networks: they only translate names |
| Share the images | Yes, as today | Images are public, scanned and hold no settings. Each stage names them by digest |
| One model account for each stage | Yes, with its own subscription for production | Principle I asks to check the real quota before use |
| Database, storage, vault and identities for each stage | Yes | Principle II, data and keys |
| Logs for each stage | Yes | Principle II, least rights on logs |

## Risks of sharing

| Risk | What limits it | What remains |
| --- | --- | --- |
| The deployment of `tst` disturbs the names of `int` | Only test stages share, `int` has made-up data, and the deployment gets its own role that can't change records | The role can remove the link of `int`. Then `int` loses its database, vault and models until `bootstrap` is applied again. Whether the role is enough is proven only when `tst` is created |
| The deployment of `tst` reads the state of `int`, which can hold two secrets | It has rights on its own two containers only, and the checks refuse one identity in two stages | Whoever manages the account of `int` can reach all states |
| Somebody changes a setting of the shared account by hand | `int` checks the settings before each of its own plans | `tst` doesn't notice it. Only the next plan of `int` does |
| The account or the zones are deleted | A lock protects the account. Azure deletes no zone while a network is linked | Without the account, no sharing stage can be deployed |
| A stage gets a private connection for Azure Monitor | There is none today | Its names are the same in every stage, so the last one would redirect the logs of the others. **That stage needs its own zones first** |

The owner reviews security, access and cost in
[#769](https://github.com/PerfectThymeTech/allegro/issues/769) before the first stage shares.

## Moving a version between stages

An editor can take a published version as a file out of one stage and import it in another
([#720](https://github.com/PerfectThymeTech/allegro/issues/720)).
[#721](https://github.com/PerfectThymeTech/allegro/issues/721) plans a workflow that does the same with checks
and an approval. It isn't built yet.

**No stage other than `int` can take a version today.** Export and import are on the page *Releases*, which
only Console v2 has, and Terraform refuses Console v2 outside `int`. That has to be opened first, see below. The
points in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) must be done before that, too.

Stages and versions fit together like this:

| | What | How |
| --- | --- | --- |
| **Moves** | A published version | With the file of #720, later with the workflow of #721. The target checks it first |
| **Moves separately** | The images | A pull request writes their digest into the file of the target. Do this first, so that the target understands the version |
| **Stays** | Conversations, recordings, users, rights, secrets, keys, logs and the Terraform state | Never leaves its stage |
| **Stays** | Names, addresses, model deployments and other values that differ | The target uses its own. The file of a version has only fingerprints of addresses and sign-ins, which tell that something differs |

Sharing changes nothing here: the workflow reaches the apps of a stage, never the state account or the zones.
Before a version can move to a new stage, the stage must run, have Console v2 with drafts, and have every model
and voice that the version uses. The workflow also needs the GitHub environment of the stage, with an approval
if you want one.

**Some features stay off outside `int`.** Terraform refuses Console v2, quality checks (also those with
made-up calls) and recordings in every other stage. So no other stage can require a passed quality check
before publishing either. To open one of them, its open reviews must be done and a feature of its own must
change the rule. A value in the file isn't enough.

## Prices

List prices in USD of 2027-01-02 from the
[Azure price list](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices),
for Sweden Central unless the table says otherwise, with 730 hours a month. They leave out tax, discounts,
traffic, requests to storage and DNS, and calls to models.

| Part | Price | Calculation |
| --- | --- | --- |
| Private DNS zone | 0.50 per zone, all regions | 10 zones = 5 |
| State, geo-redundant hot storage | 0.0392 per GB | Also leaves out old versions of the state |
| Private endpoint | 0.01 per hour, all regions | 3 × 730 × 0.01 = 22, 5 × 730 × 0.01 = 37 |
| Two apps, each 0.5 vCPU and 1 GiB, one copy | vCPU second 0.000003 idle and 0.000024 busy, GiB second 0.000003 | 24 idle, 79 busy, without the free amount of each subscription |
| Load balancer and address | 0.025 and 0.005 per hour. The list has no load balancer for Sweden Central, so this is the price of other regions | 730 × 0.03 = 22 |
| Logs | 2.99 per GB after the first 5 GB | 30 GB × 2.99 = 90, kept for 30 days |
| Alerts | Log alert at most 3.00, the price for a check every minute. Metric alert 0.10 after the first 10, price of other regions | 4 × 3.00 + 10 × 0.10 = 13. Ours check every 5 minutes, which should cost less |
| Key Vault | 0.03 for 10,000 operations | Less than 0.10 |
| Cosmos DB, serverless | 0.305 for a million request units, 0.25 per GB | By use |

The models of `int` weren't in the list for Sweden Central. Look up their price before you plan a stage with
many calls.
