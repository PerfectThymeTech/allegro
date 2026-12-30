# Research: Use GPT-Live 1.1 and switch between voice models

Read in the code at the start of this change, unless a source is linked. No open question is left.

## The models

- **Decision**: allow `gpt-live-1`, `gpt-live-1.1` and `gpt-live-1.2`. The version of each is in the environment file.
- **Rationale**: decided in the issue. `gpt-live-1.1` (2026-11-19) is available as Global Standard in Sweden Central,
  `gpt-live-1.2` isn't listed there yet
  ([regions](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)).
- **Alternatives considered**: any model name. A model with other words would then start with the wrong ones.

## The voices

- **Decision**: the catalog of voices stays the same for all three models.
- **Rationale**: the
  [table of voices](https://developers.openai.com/api/docs/guides/live-conversations#voice-options), read on
  2026-12-30, has every voice of the catalog and names no model. The default `marin` is the same too. Foundry's
  [overview](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/gpt-live) lists no voices, so the first
  check after a switch confirms it.
- **Alternatives considered**: a catalog for each model. No source shows a difference.

## The words

- **Decision**: `Generate <|SpawnThinking|>` becomes `Delegate to the backend`, and `Do not generate <|SpawnThinking|>`
  becomes `Do not delegate`, in one pure function.
- **Rationale**: the first pair is in the issue, the second one in the answer of 2026-12-30. The two phrases differ in
  their case, so the order of the replacements doesn't matter. Both new phrases are shorter, so every limit of size
  still holds.
- **Alternatives considered**: a second set of texts for the later models. Each change of a text would need both.

## Which texts are shipped

- **Decision**: a list of SHA-256 hashes beside the runtime's copy of the text.
- **Rationale**: publishing stores the default text in the version, so the runtime can't see from a version whether
  somebody wrote it. The history since 2026-11-13 has three voice texts. Hashes keep old texts out of the code. The
  model of a version checks this field but doesn't change it. A test covers the whole way, from publishing to the call.
- **Alternatives considered**: the full old texts in the code (long, and never read), and a mark in the version (a
  change of stored data that older versions wouldn't have).

| Release from | SHA-256 of the voice text |
| --- | --- |
| 2026-11-13, and today | `dbb482b3a5fb5ccbfa7df75f4ce8c1be8a8de2eed256e0bd46fdef6943e68a54` |
| 2026-11-30 | `81d094e6a214c739ffaa1c2aa1114072d75a74212c59ce466091301b2dfcc38b` |
| 2026-12-03 | `4fd7531984d7ae1ea7f5dcea69da8945e30f55daf20ca7a865451a85709d41fe` |

## Two places instead of a fixed one and an addition

- **Decision**: `live` and `live_alternate` are equal, one of them may be empty, and one is in use. `live` gets a
  `count` and a `moved` block.
- **Rationale**: Q2 wants the old model to go, so that the next one has a place. After the first switch the old one is
  in `live`. `moved` keeps the deployment and changes only its address in the state; `modules/monitoring` and
  `modules/data-store` do the same. The delivery counts such a move as no change.
- **Alternatives considered**: see the table in [plan.md](plan.md#rejected-alternatives).

## What is in use, as the delivery sees it

- **Decision**: read `CALLER_LIVE_DEPLOYMENT` of the runtime's container app from the plan, before and after.
- **Rationale**: this is what the runtime really requests. The plan holds the app also when it doesn't change. The
  value of the file alone wouldn't show what runs now.
- **Alternatives considered**: comparing two versions of the environment file. A failed deployment in between would
  make that wrong.

## The answer of Foundry

- **Decision**: accept the name of the deployment or of the model in `session.started`.
- **Rationale**: today both are `gpt-live-1`, and no source says which one comes back when they differ. Refusing the
  other one would break every call. The documents recommend the same name for both.
- **Alternatives considered**: not comparing the field at all, which would hide an answer from a wrong model.

## Reply timing

- **Decision**: not part of this feature (Q1).
- **Rationale**: nobody has tried whether Foundry accepts `speech_eagerness`.
