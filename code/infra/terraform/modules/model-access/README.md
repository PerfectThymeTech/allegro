# model-access

Creates the Microsoft Foundry account with its text and realtime model deployments, and grants the
runtime's identity the least role that allows model calls.

## Purpose

The environment is complete from its files (FR-039): the module creates an `AIServices` account with
project management, a text deployment and one or two realtime deployments. `live` and `live_alternate` are
equal places, so a new voice model can exist next to the old one, and `live_in_use` names the one that the
runtime uses (`live` without it). An environment can add a model that speaks and listens with `audio`,
and a second, faster text model with `text_fast`, which is created after all others.

## Inputs

See [variables.tf](variables.tf). The account name is also the custom subdomain, so the text endpoint is
`https://<name>.openai.azure.com` and the live endpoint is `https://<name>.services.ai.azure.com`.

## Outputs

See [outputs.tf](outputs.tf): account ID, name, endpoint, the deployment names (`audio_deployment` and
`text_fast_deployment` are null without that model; `live_deployment` and `live_model` are those of the voice in use) and the role assignment ID.

## Behavior and failure

It fails, naming the setting, for an invalid account name, equal deployment names, a text, fast text or speech
deployment called `gpt-live-1`, a realtime model other than `gpt-live-1`, `gpt-live-1.1` and `gpt-live-1.2`, no
realtime deployment, a `live_in_use` that names none, an unknown deployment type or a capacity below 1. The deployments are
created one after the other because the account accepts one deployment change at a time. Model versions
never upgrade automatically. The `moved` block keeps the deployment that was created before `live` had a count. Missing quota in the subscription fails the apply with the provider's reason.
The private endpoint is created by the root; its approval and the role are reported by the environment
check.

## Security assumptions

Key-based access and public network access are off, so the account is reached only with an Entra token
through the private endpoint. The runtime holds `Cognitive Services OpenAI User` on the account and has no
management rights.

## References

- [Use Terraform to create Microsoft Foundry](https://learn.microsoft.com/azure/foundry/how-to/create-resource-terraform)
- [Azure OpenAI role-based access](https://learn.microsoft.com/azure/ai-services/openai/how-to/role-based-access-control)
- [Deployment types](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types)
