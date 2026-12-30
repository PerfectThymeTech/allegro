# Feature Specification: Use GPT-Live 1.1 and switch between voice models

**Feature Branch**: `copilot/feature-use-gpt-live-1-1`

**Issue**: #586

**Created**: 2026-12-30

**Status**: Draft

**Input**: [Use GPT-Live 1.1 and choose how quickly the voice replies](https://github.com/PerfectThymeTech/allegro/issues/586): choose the voice model per environment, switch without a gap and back, and give each model the right words. `int` itself isn't changed. The issue also asks for a reply timing; it moves to an issue of its own (Q1).

**Observed**: The voice model is fixed to `gpt-live-1` in the runtime, the status page and the infrastructure. A better successor is available in the region of `int` but can't be used.

**Expected**: An operator adds a second voice model, switches to it and back with one setting, and the voice gets instructions that its model understands. Without the new values everything stays as it is today.

```sdd-scope
{
  "repair": false,
  "expected": "An operator can run a second GPT-Live model beside the first, choose with one setting which one speaks, and switch back the same way, while the shipped voice text fits each model",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators get new values, and callers hear another model after a switch"},
    "intentChanged": {"value": "yes", "fact": "Today only gpt-live-1 is allowed as the voice model, on purpose; the issue replaces that rule"},
    "interaction": {"value": "no", "fact": "No page changes; the status page only shows another name in the field it already has"},
    "interface": {"value": "yes", "fact": "Adds optional environment values and runtime settings"},
    "data": {"value": "no", "fact": "Stored texts and published versions stay as they are; the words change only in what is sent"},
    "access": {"value": "no", "fact": "The runtime's existing role on the model account covers the new deployment"},
    "security": {"value": "yes", "fact": "The protected delivery accepts one more kind of deletion; sign-in, network, approved hosts and the checks of model output stay the same"},
    "privacy": {"value": "no", "fact": "The same call audio goes to the same account in the same region; nothing more is stored or logged"},
    "breaking": {"value": "no", "fact": "Without the new values, the plan, the requests and the published versions stay as they are"},
    "destructive": {"value": "no", "fact": "No data is deleted; a model deployment holds none and can be created again"},
    "irreversible": {"value": "no", "fact": "Switching back is one setting"}
  }
}
```

Acceptance scenarios: User Story 1 covers the second model and the switch, and User Story 2 the words for each model.

Visual decision: No mockup, because no page changes. The status page shows the name of the voice model where it does today.

Diagram decision: not required

## Clarifications

### Session 2026-12-30

Answered by @marvinbuss in [one reply](https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207382402):

- Q: Does Foundry accept the field `speech_eagerness`, so that *Reply timing* stays in this feature? (Q1) → A: Not tried, because nothing is run by hand in the container of `int`. *Reply timing* moves to an issue of its own once `gpt-live-1.1` is in `int`.
- Q: May the protected delivery delete a voice deployment that isn't in use? (Q2) → A: Yes, but only one that is in use neither before nor after the deployment.
- Q: Which stored voice texts count as shipped? (Q3) → A: The current shipped text and those of earlier releases.
- Also asked: the text of the simulated caller will say "Do not generate `<|SpawnThinking|>`" (#581). The later models need "Do not delegate" there. The replacement stays in one place, so that the second to merge of this change, #581 and #583 has little to adapt.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch the voice model and back (Priority: P1)

The operator adds GPT-Live 1.1 beside the current voice model, switches to it, and switches back if calls get worse.

**Why this priority**: The successor improves exactly what was weak in the test calls, and nothing else here has a use without it.

**Independent Test**: Plan an environment with today's values, with a second voice model, and with the second one in use. Start a voice session in each case and compare the model that is requested.

**Acceptance Scenarios**:

1. **Given** today's environment files, **When** the operator plans, **Then** the plan adds, changes and deletes nothing.
2. **Given** a second voice model in the file that isn't in use, **When** the operator deploys, **Then** one deployment is added in the existing account, and calls still use the first one.
3. **Given** both deployments exist, **When** the operator chooses the second one and deploys, **Then** new calls, simulated callers and the status page use it. The plan changes only settings of the runtime.
4. **Given** the second one is in use, **When** the operator restores the earlier setting and deploys, **Then** new calls use the first one again, and no deployment changes.
5. **Given** a setting that names no voice deployment of the file, or a model that isn't supported, **When** the files are checked or planned, **Then** both refuse it and name the value.

---

### User Story 2 - The right words for each model (Priority: P1)

The operator switches the model without editing texts, and the voice still hands requests to the agents.

**Why this priority**: With the wrong words the voice may answer itself instead of handing over the request.

**Independent Test**: Start sessions with each model, once with the shipped text and once with an own text, and compare the instructions that are sent.

**Acceptance Scenarios**:

1. **Given** `gpt-live-1` is in use, **When** a session starts, **Then** its instructions are exactly those of today.
2. **Given** `gpt-live-1.1` or `gpt-live-1.2` is in use and the workflow has the shipped text, **When** a session starts or gets an update of what the agents can do, **Then** every place says "Delegate to the backend" or "Do not delegate" and none contains `<|SpawnThinking|>`.
3. **Given** a workflow with its own text, **When** a session starts with any model, **Then** that text is sent unchanged. Only the parts that the runtime adds itself fit the model.
4. **Given** `gpt-live-1.1` is in use, **When** a simulated caller speaks, **Then** its instructions fit the model in the same way.

### Edge Cases

- A call is running during the switch: it ends with the model it started with, as in every deployment of the runtime.
- The deployment has another name than its model, for example `voice-next`: the runtime still knows which words the model needs. It never guesses them from the name.
- The runtime gets a deployment without its model, an unknown model or an invalid name: it refuses to start with the existing reason for an invalid setting.
- A voice deployment has the name of the text or speech model's deployment: the check of the files and the plan refuse it.
- The workflow has the default text of an earlier release: it counts as shipped and gets the words for the model.
- The workflow has a shipped text with a change of its own, even a small one: it's an own text and is sent unchanged.
- A description of a community contains the command: it is an author's text and is sent unchanged, also inside a part that the runtime adds.
- The operator takes out the voice model in use: the check of the files and the plan refuse it. Switching and taking the old one out in the same deployment: the delivery blocks it. It takes two deployments.
- The delivery can't tell which voice deployment is in use: it blocks the deletion.
- The new model answers the start of a session with a field that the runtime doesn't know: the call fails with the existing reason, as today. The first check after a switch finds it, and the operator switches back.
- An older console gets a status that names another model: it shows the name, because it accepts any.

## Requirements *(mandatory)*

### Functional Requirements

**Voice model per environment**

- **FR-001**: An environment MUST be able to have a second voice deployment beside today's. Each voice deployment MUST have its own name, model, version, type and capacity. The allowed models are `gpt-live-1`, `gpt-live-1.1` and `gpt-live-1.2`.
- **FR-002**: One setting of the environment MUST choose the voice deployment in use. Without it, today's deployment is used.
- **FR-003**: The runtime MUST take the name of the deployment and its model from its configuration, and MUST use the name for calls and simulated callers. Without them it uses `gpt-live-1`, as today.
- **FR-004**: The status page MUST name the voice deployment in use. Its check of the voice stays free of charge: it tests the connection, not a session.
- **FR-005**: Switching, and switching back, MUST change only settings of the runtime. It MUST NOT create, replace or delete a deployment.
- **FR-006**: With today's environment files, the plan MUST NOT add, change or delete anything, and the runtime's settings MUST be the same as today. This change MUST NOT edit the file of any environment.
- **FR-007**: The check of the files and the plan MUST refuse an unsupported voice model, a deployment name that is used twice, and a choice that names no voice deployment. The check after a deployment MUST know the new settings.
- **FR-008**: The protected delivery MUST accept the deletion of a voice deployment only if it is in use neither before nor after that deployment (Q2). It MUST keep blocking every other deletion and every replacement of a voice deployment.

**Words for each model**

- **FR-009**: With `gpt-live-1`, the instructions of a session MUST stay the same as today, byte for byte.
- **FR-010**: With a later model, the runtime MUST replace `Generate <|SpawnThinking|>` with "Delegate to the backend" and `Do not generate <|SpawnThinking|>` with "Do not delegate". This applies to the shipped voice text, to every text that the runtime adds itself, at the start and in later updates, and to its own instructions for the voice of a simulated caller. The words for the models MUST be kept in one place.
- **FR-011**: A workflow's own voice text MUST be sent unchanged with every model. The current shipped text and those of earlier releases count as shipped (Q3), and only if they are identical to the character.
- **FR-012**: The stored texts, the text shown in the console and the limits of their size MUST NOT change.

**Documents and checks** (FR-013 to FR-017 were the reply timing. They moved out with Q1, and their numbers aren't used again.)

- **FR-018**: The documents MUST name the settings and describe how to add a second voice model, switch, check and switch back, including the evaluation that the constitution (Principle XVIII) requires before a release with another model. They MUST also tell editors which words to change in an own voice text.
- **FR-019**: The contract tests of the voice adapter MUST cover the start of a session with `gpt-live-1` and `gpt-live-1.1`: the deployment, the instructions and the check of the answer.
- **FR-020**: The scripts that open a voice session (probes and voice samples) MUST use the deployment from the configuration, with `gpt-live-1` as the default.

### Key Entities

- **Voice deployment**: name, model, version, type and capacity of a GPT-Live model in the account of an environment. One of them is in use.
- **Shipped voice text**: the default voice text of this or an earlier release. Every other voice text is an own text.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With today's files, the plan adds, changes and deletes nothing, and the start of a session is identical to today's.
- **SC-002**: Switching to another voice deployment and back needs one changed setting each time, and changes no deployment.
- **SC-003**: With a later model and the shipped text, no instruction that is sent contains `<|SpawnThinking|>`. With an own text, that text is identical to the stored one.
- **SC-004**: Every combination that can't work is refused before a deployment, with a message that names the value.

## Out of Scope

- *Reply timing* (`speech_eagerness`). It gets an issue of its own once `gpt-live-1.1` is in `int`, because nobody has tried yet whether Foundry accepts the field.
- Changing `int` or any other environment, and any deployment.
- Better default voice texts (#583). Both changes touch the same text; the second to merge adapts to the first.
- `gpt-live-1.2` in `int`: it isn't listed for the region yet. The value is only allowed.
- A choice of the voice model in the console, or different models for different calls.
- New voice samples from the new model.

## Assumptions

- The names and shape of the new environment values are a technical choice for the plan, within FR-001 to FR-007.
- The runtime can't check in advance that a deployment exists. The check after a deployment does, and the last real call on the status page shows a failure.
- Tests prove what is sent, not how a model behaves. Only calls in `int` show that, after this is merged and deployed.
- The wording for each model follows the [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting) of 2026-12-30: `gpt-live-1` needs the command, `gpt-live-1.1` and `gpt-live-1.2` plain words.
