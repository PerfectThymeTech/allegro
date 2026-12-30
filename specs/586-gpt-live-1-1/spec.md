# Feature Specification: Use GPT-Live 1.1 and choose how quickly the voice replies

**Feature Branch**: `copilot/feature-use-gpt-live-1-1`

**Issue**: #586

**Created**: 2026-12-30

**Status**: Draft

**Input**: [Use GPT-Live 1.1 and choose how quickly the voice replies](https://github.com/PerfectThymeTech/allegro/issues/586): choose the voice model per environment, switch without a gap and back, give each model the right words, and let editors choose the reply timing if Foundry accepts it. `int` itself isn't changed.

**Observed**: The voice model is fixed to `gpt-live-1` in the runtime, the status page and the infrastructure. A better successor is available in the region of `int` but can't be used. Editors can't choose how long the voice waits before it replies.

**Expected**: An operator adds a second voice model, switches to it and back with one setting, and the voice gets instructions that its model understands. Without the new values everything stays as it is today.

```sdd-scope
{
  "repair": false,
  "expected": "An operator can run a second GPT-Live model beside the first, choose with one setting which one speaks, and switch back the same way, while the shipped voice text fits each model, and editors can choose the reply timing if Foundry accepts it",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators get new values, editors may get a new setting, and callers hear another model after a switch"},
    "intentChanged": {"value": "yes", "fact": "Today only gpt-live-1 is allowed as the voice model, on purpose; the issue replaces that rule"},
    "interaction": {"value": "yes", "fact": "Channels gets the setting Reply timing with three choices, if Foundry accepts the field"},
    "interface": {"value": "yes", "fact": "Adds optional environment values and runtime settings, and an optional field in the published conversation settings"},
    "data": {"value": "yes", "fact": "A published version can store the reply timing; versions without it stay valid and unchanged"},
    "access": {"value": "no", "fact": "The runtime's existing role on the model account covers the new deployment"},
    "security": {"value": "no", "fact": "Sign-in, network, approved hosts and the checks of model output stay the same"},
    "privacy": {"value": "no", "fact": "The same call audio goes to the same account in the same region; nothing more is stored or logged"},
    "breaking": {"value": "no", "fact": "Without the new values, the plan, the requests and the published versions stay as they are"},
    "destructive": {"value": "no", "fact": "No data is deleted; a model deployment holds none and can be created again"},
    "irreversible": {"value": "no", "fact": "Switching back is one setting"}
  }
}
```

Acceptance scenarios: User Story 1 covers the second model and the switch, User Story 2 the words for each model, and User Story 3 the reply timing.

Visual decision: No mockup. *Reply timing* uses the existing look of a small choice, in the card *Conversation timing* of Channels, Voice.

Diagram decision: not required

## Clarifications

None yet. Round 1 is open in [questions.md](questions.md).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch the voice model and back (Priority: P1)

The operator adds GPT-Live 1.1 beside the current voice model, switches to it, and switches back if calls get worse.

**Why this priority**: The successor improves exactly what was weak in the test calls, and nothing else here has a use without it.

**Independent Test**: Plan an environment with today's values, with a second voice model, and with the second one in use. Start a voice session in each case and compare the model that is requested.

**Acceptance Scenarios**:

1. **Given** today's environment files, **When** the operator plans, **Then** the plan shows no change.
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
2. **Given** `gpt-live-1.1` or `gpt-live-1.2` is in use and the workflow has the shipped text, **When** a session starts or gets an update of what the agents can do, **Then** every place says "Delegate to the backend" and none contains `<|SpawnThinking|>`.
3. **Given** a workflow with its own text, **When** a session starts with any model, **Then** that text is sent unchanged. Only the parts that the runtime adds itself fit the model.

---

### User Story 3 - Choose the reply timing (Priority: P2)

An editor chooses whether the voice waits longer or replies sooner when a caller pauses.

**Why this priority**: It improves calls with pauses, for example in order numbers, but the switch of the model works without it. It is built only if Foundry accepts the field (Q1).

**Independent Test**: Publish each of the three choices and compare the start of the voice session.

**Acceptance Scenarios**:

1. **Given** a version without the setting, **When** an editor opens Channels, Voice, **Then** *Reply timing* shows Balanced as the default.
2. **Given** Patient or Quick is published, **When** a new call starts, **Then** the session asks for a low or high eagerness to speak.
3. **Given** Balanced or no value, **When** a new call starts, **Then** the start of the session is the same as today.
4. **Given** a published choice, **When** the editor restores the default and publishes, **Then** new calls behave as before.

### Edge Cases

- A call is running during the switch: it ends with the model it started with, as in every deployment of the runtime.
- The deployment has another name than its model, for example `voice-next`: the runtime still knows which words the model needs. It never guesses them from the name.
- The runtime gets a deployment without its model, an unknown model or an invalid name: it refuses to start with the existing reason for an invalid setting.
- A voice deployment has the name of the text or speech model's deployment: the check of the files and the plan refuse it.
- The workflow has the default text of an earlier release: open, see Q3.
- The operator takes out a voice model that is in use: refused before the deployment. One that isn't in use: open, see Q2.
- The new model answers the start of a session with a field that the runtime doesn't know: the call fails with the existing reason, as today. The first check after a switch finds it, and the operator switches back.
- The new model and the reply timing together: a check with `gpt-live-1` doesn't prove that `gpt-live-1.1` accepts the field. The check is repeated in `int` after the switch.
- An older console gets a status that names another model: it shows the name, because it accepts any.

## Requirements *(mandatory)*

### Functional Requirements

**Voice model per environment**

- **FR-001**: An environment MUST be able to have a second voice deployment beside today's. Each voice deployment MUST have its own name, model, version, type and capacity. The allowed models are `gpt-live-1`, `gpt-live-1.1` and `gpt-live-1.2`.
- **FR-002**: One setting of the environment MUST choose the voice deployment in use. Without it, today's deployment is used.
- **FR-003**: The runtime MUST take the name of the deployment and its model from its configuration, and MUST use the name for calls and simulated callers. Without them it uses `gpt-live-1`, as today.
- **FR-004**: The status page MUST name the voice deployment in use. Its check of the voice stays free of charge: it tests the connection, not a session.
- **FR-005**: Switching, and switching back, MUST change only settings of the runtime. It MUST NOT create, replace or delete a deployment.
- **FR-006**: With today's environment files, the plan and the runtime's settings MUST be the same as today. This change MUST NOT edit the file of any environment.
- **FR-007**: The check of the files and the plan MUST refuse an unsupported voice model, a deployment name that is used twice, and a choice that names no voice deployment. The check after a deployment MUST know the new settings.
- **FR-008**: The protected delivery MUST keep blocking the replacement of every voice deployment and the deletion of the one in use. Q2 decides about the deletion of one that isn't in use.

**Words for each model**

- **FR-009**: With `gpt-live-1`, the instructions of a session MUST stay the same as today, byte for byte.
- **FR-010**: With a later model, the runtime MUST replace the command `Generate <|SpawnThinking|>` with "Delegate to the backend" in the shipped voice text and in every text that it adds itself, at the start and in later updates.
- **FR-011**: A workflow's own voice text MUST be sent unchanged with every model. Q3 decides which stored texts count as shipped.
- **FR-012**: The stored texts, the text shown in the console and the limits of their size MUST NOT change.

**Reply timing**, only if Foundry accepts the field (Q1)

- **FR-013**: Channels, Voice MUST offer *Reply timing* with Patient, Balanced (default) and Quick. It MUST be part of the draft, the review of changes, the publishing and the version, like the other settings there.
- **FR-014**: Patient MUST start a session with `speech_eagerness` `low` and Quick with `high`. Balanced MUST leave the field out, so that the start of the session stays as today.
- **FR-015**: The setting MUST apply to the voice that answers callers, in real, test and simulated calls. The voice of a simulated caller MUST NOT get it.
- **FR-016**: A version without the setting MUST stay valid and keep its content hash.
- **FR-017**: If Foundry refuses the field, FR-013 to FR-016 and User Story 3 don't apply, and the documents say that Foundry doesn't offer it.

**Documents and checks**

- **FR-018**: The documents MUST name the settings and describe how to add a second voice model, switch, check and switch back, including the evaluation that the constitution (Principle XVIII) requires before a release with another model. They MUST also tell editors which words to change in an own voice text.
- **FR-019**: The contract tests of the voice adapter MUST cover the start of a session with `gpt-live-1` and `gpt-live-1.1`: the deployment, the instructions and the check of the answer.
- **FR-020**: The scripts that open a voice session (probes and voice samples) MUST use the deployment from the configuration, with `gpt-live-1` as the default.

### Key Entities

- **Voice deployment**: name, model, version, type and capacity of a GPT-Live model in the account of an environment. One of them is in use.
- **Reply timing**: Patient, Balanced or Quick, an optional part of a version's conversation settings.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With today's files, the plan shows no change, and the start of a session is identical to today's.
- **SC-002**: Switching to another voice deployment and back needs one changed setting each time, and changes no deployment.
- **SC-003**: With a later model and the shipped text, no instruction that is sent contains `<|SpawnThinking|>`. With an own text, that text is identical to the stored one.
- **SC-004**: Every combination that can't work is refused before a deployment, with a message that names the value.
- **SC-005**: Each of the three reply timings starts a session with the matching value, if Foundry accepts the field.

## Out of Scope

- Changing `int` or any other environment, and any deployment.
- Better default voice texts (#583). Both changes touch the same text; the second to merge adapts to the first.
- `gpt-live-1.2` in `int`: it isn't listed for the region yet. The value is only allowed.
- A choice of the voice model in the console, or different models for different calls.
- New voice samples from the new model.

## Assumptions

- The names and shape of the new environment values are a technical choice for the plan, within FR-001 to FR-007.
- *Reply timing* appears on Channels only, as the issue says, and not on the older Settings page.
- The runtime can't check in advance that a deployment exists. The check after a deployment does, and the last real call on the status page shows a failure.
- Tests prove what is sent, not how a model behaves. Only calls in `int` show that, after this is merged and deployed.
- The wording for each model follows the [prompting guide](https://developers.openai.com/api/docs/guides/live-prompting) of 2026-12-30: `gpt-live-1` needs the command, `gpt-live-1.1` and `gpt-live-1.2` plain words.
