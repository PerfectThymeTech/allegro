# Research: A model for speech, and the release gate as a switch

Read in the code at the start of this change, unless a source is linked. No open question is left.

## The model

- **Decision**: `gpt-audio-1.5`, version `2026-02-23`, `GlobalStandard` as the documented example for `int`.
- **Rationale**: decided in the issue. Microsoft lists it for Sweden Central
  ([regions](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability))
  with retirement on 2027-08-24
  ([retirement](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule)), both read on
  2026-12-28.
- **Alternatives considered**: the Azure speech service, which needs a key in a private network.

## One more deployment

- **Decision**: a single optional resource after `live`.
- **Rationale**: the account accepts one deployment change at a time, so `live` already waits for `text`. The
  runtime's role is on the account and covers every deployment in it.
- **Alternatives considered**: a loop over a map, which would change the addresses of the existing deployments.

## Taking the model out again

- **Decision**: one more exact address in `terraform_delivery.py` that may be deleted, also when the same plan
  updates the runtime.
- **Rationale**: every deletion is blocked today except listed ones, and the runtime loses its setting in the same
  plan. The rule for the grants of the evaluation switch fits exactly.
- **Alternatives considered**: the rule for a complete removal (`REMOVABLE`), which refuses any other change in the
  plan. A changed model or deployment name is a replacement and stays blocked: take the lines out, deploy, add the
  new ones.

## The status entry

- **Decision**: `audio` with the deployment's name, only when the setting is there.
- **Rationale**: the console compares the fields of the status exactly, so an entry that is always there would break
  an older console. `testRecordingAvailable` is optional for the same reason.
- **Alternatives considered**: `reachable` as for the other two, which needs a call to the model.

## The gate in the real console

- **Decision**: allow the start, and pass the requirement to the writer and the gate.
- **Rationale**: `settings.py` refuses the gate in every case, a rule from before drafts existed in the real console
  (#481). `composition.py` builds the draft writer and the gate without the requirement, so allowing the start alone
  would show a gate that isn't enforced. The test host has both, and a check that they agree.
- **Alternatives considered**: a second gate for the real console, which would be the same rules twice.

## The default prompts command

- **Decision**: no change of code, one sentence in the documents.
- **Rationale**: it already hands the requirement to the repository, which then refuses a publish without a draft.
  The command ends with `configuration_rejected` and writes nothing.
- **Alternatives considered**: an exception for the command, which would be a way around the gate.
