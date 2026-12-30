# Feature Specification: A fast model for Routing and Welcome, and quicker model requests

**Feature Branch**: `copilot/add-fast-model-routing-welcome`

**Issue**: #605 · Part of [the plan for a voice that feels like a person (#596)](https://github.com/PerfectThymeTech/allegro/issues/596), step 2

**Created**: 2026-12-30

**Status**: Draft

**Input**: [A fast model for Routing and Welcome, and quicker model requests](https://github.com/PerfectThymeTech/allegro/issues/605): a second, faster text model in the environment, a choice for each agent in Agent Studio, and less waiting before each answer of either model.

**Observed**: Every agent uses the same strong text model. Welcome and Routing only greet and decide who is responsible, but they take as long as a specialist. In the test calls of 30 December, one handover cost about 3 seconds. Each request also opens a new connection to the model and closes it afterwards.

**Expected**: An operator can add a second, faster text model next to the present one. An editor chooses for each agent whether it thinks thoroughly or answers fast. Requests to both models lose less time before the model starts. Without a second model, every agent keeps the present model, and Agent Studio looks as it does today.

```sdd-scope
{
  "repair": false,
  "expected": "An environment can run a second, faster text model, an editor chooses Thorough or Fast for each agent, and requests to both models reuse open connections and an unchanged beginning of the instructions",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators get a new environment value, editors a new choice, and callers hear agents set to Fast sooner"},
    "intentChanged": {"value": "yes", "fact": "Today one text model answers for every agent; the issue replaces that rule"},
    "interaction": {"value": "yes", "fact": "Agent Studio shows one more choice for each agent when the environment has a second model"},
    "interface": {"value": "yes", "fact": "Adds an optional environment value, optional runtime settings, an optional field of an agent in the configuration, and what the runtime tells the console about its models"},
    "data": {"value": "yes", "fact": "Drafts and published versions can store the choice of an agent; stored versions without it stay as they are"},
    "access": {"value": "no", "fact": "The same editors change agents, and the runtime's existing role on the model account covers the new deployment"},
    "security": {"value": "yes", "fact": "The protected delivery accepts one more deletion, of the second text model only; sign-in, network, approved hosts and the checks of model output stay the same"},
    "privacy": {"value": "no", "fact": "The same text goes to the same account; the log gets which model answered, how long it took, how much was reused and whether a connection was already open, and no content"},
    "breaking": {"value": "no", "fact": "Without the new values, the plan, the model that answers and the published versions stay as they are"},
    "destructive": {"value": "no", "fact": "No data is deleted; a model deployment holds none and can be created again"},
    "irreversible": {"value": "no", "fact": "Choosing Thorough again and publishing restores the strong model"}
  }
}
```

Acceptance scenarios: User Story 1 covers the two models and the choice, User Story 2 the environment, and User Story 3 the quicker requests and the log.

Visual decision: One labeled choice "Model" with "Thorough" and "Fast" in the fields of an agent, below its name and community, in today's page and in the new Studio. A short sentence below it says what the choice means and which one is suggested. It uses the controls that the page already has, so there is no mockup.

Diagram decision: required

## Clarifications

### Session 2026-12-30

The first three answers are by @marvinbuss in [the reply to P605C1](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517).

- Q: Which model does an agent use as long as nobody has chosen one? → A: Thorough. Agent Studio marks "Fast" as suggested for Routing and Welcome, and it applies once an editor chooses it and publishes. (Q1, FR-008)
- Q: What happens when a request to the fast model fails or takes too long? → A: The same as today when the present model fails: no second attempt. The log says that it was the fast model. (Q2, FR-012)
- Q: May the protected delivery delete the fast model once the environment file no longer names it? → A: Yes, in one deployment, like the speech model. Agents set to "Fast" then use the strong model. (Q3, FR-005)
- The same reply adds that the log also says how much of a request the service had already read and reused, without any content. (FR-018, SC-006)

The next answer is by @marvinbuss in [the reply to P605A3](https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229803291).

- Q: Should a request that directly follows another one wait briefly for the open connection? → A: Yes, for at most 50 ms. Only then does it open another one. (Q7, FR-014)
- The same reply adds that the log also says whether a request used an open connection, as one yes/no value. (FR-018, SC-004)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Let an agent answer with the fast model (Priority: P1)

An editor opens Routing in Agent Studio, chooses "Fast" and publishes. From then on, Routing decides sooner who is responsible, and the specialist still thinks as thoroughly as before.

**Why this priority**: Callers wait for this on every handover.

**Independent Test**: Publish a version in which Routing uses "Fast" and a specialist "Thorough". Hold one conversation in voice and one in text that go from Routing to the specialist. Compare which model each request names.

**Acceptance Scenarios**:

1. **Given** an environment with a second model and Routing set to "Fast", **When** a caller speaks or writes, **Then** Routing's request goes to the fast model, and the specialist's request after the handover goes to the strong one.
2. **Given** an environment with a second model, **When** an editor opens Routing or Welcome, **Then** the choice is shown and "Fast" is suggested. For all other agents, "Thorough" is suggested.
3. **Given** an environment without a second model, **When** an editor opens any agent, **Then** the choice isn't shown, and no text mentions it.
4. **Given** a conversation is running, **When** an editor publishes another choice, **Then** this conversation keeps the choice it started with, and new ones use the new choice.
5. **Given** an environment with a second model and an agent without a choice, **When** it answers, **Then** it uses the strong model, also if it is Routing or Welcome.
6. **Given** Welcome is set to "Fast", **When** a conversation starts, **Then** its greeting comes from the fast model, in voice and in text.

---

### User Story 2 - Add a fast model to an environment (Priority: P1)

The operator adds a second text model to the environment file, next to the present one, and deploys.

**Why this priority**: Without the second model, there is nothing to choose.

**Independent Test**: Plan an environment with today's values and with a second text model, and compare the two plans.

**Acceptance Scenarios**:

1. **Given** today's environment files, **When** the operator plans, **Then** the plan has no change.
2. **Given** a second text model in the file, **When** the operator deploys, **Then** one deployment is added in the existing account, the runtime learns its name, and the present text model stays as it is. Every agent still answers with the present model.
3. **Given** a second text model with a missing or unknown value, or with the name of another deployment, **When** the file is checked or planned, **Then** both refuse it and name the value.
4. **Given** agents set to "Fast", **When** the second model is taken out of the environment, **Then** the protected delivery deletes only that deployment, and new conversations with these agents use the strong model.

---

### User Story 3 - Lose less time on each request (Priority: P2)

Every agent answers sooner, also in an environment without a second model, because the runtime no longer starts from zero for each request.

**Why this priority**: It helps every turn, but less than a faster model does for a handover.

**Independent Test**: Hold a text conversation with several turns. Count the connections that are opened, compare the beginning of the requests, and read the log.

**Acceptance Scenarios**:

1. **Given** a request to a model has ended normally, **When** the next request goes to the same model within a short time, **Then** it uses the connection that is already open.
2. **Given** two requests of the same agent in the same mode and version, **When** they are compared, **Then** both begin with the same instructions, and only what follows differs.
3. **Given** a model answers, fails or is too slow, **When** the request ends, **Then** the log says which of the two models it was and how long it took, and contains no word of the conversation or the instructions. It also says whether the request used an open connection and, after an answer, how much of it was reused.

### Edge Cases

- The other side has closed an open connection in the meantime: the runtime notices it before it sends, where it can, and opens a new one. A request that may already have arrived is never sent again.
- A request directly follows another one, as in a handover, and the end of the last answer hasn't arrived yet: it waits for the connection for at most 50 ms, and then uses or opens another one.
- The fast model fails or is too slow: the caller hears or reads the same as when the present model fails, and the strong model isn't asked.
- The second model is deleted while conversations run: their agents set to "Fast" can lose an answer. The guide says to choose "Thorough" and publish first.
- A caller interrupts, or a request runs out of time: its connection isn't used again if it could still carry the old answer.
- A conversation ends while a request still runs: the end is as clean and as quick as today.
- The runtime's sign-in to the model is renewed: later requests use the renewed one, also on an open connection.
- A published version contains the choice, but the runtime is an older one that doesn't know it: the guide says in which order to update, as for earlier additions to the configuration.
- The console can't reach the runtime, so it doesn't know whether a second model exists: a choice that is already stored isn't lost when the editor saves.
- An earlier version with a choice is restored, or a draft with a choice is tested in the Test Lab: the choice applies there too.

## Requirements *(mandatory)*

### Functional Requirements

**The second model**

- **FR-001**: An environment file MUST be able to name a second text model next to the present one, with the same values as that one. It is optional.
- **FR-002**: Without a second text model, the plan MUST have no change, and every agent MUST answer with the present model.
- **FR-003**: The checks of the environment file and the plan MUST refuse an incomplete second model, an unknown value, or a name that another deployment has, and MUST name the value.
- **FR-004**: The runtime MUST refuse to start with incomplete or invalid settings for the second model, instead of ignoring them.
- **FR-005**: The protected delivery MUST accept that the second text model is deleted, in one deployment, once the environment file no longer names it. It MUST still refuse to delete the present text model.

**The choice**

- **FR-006**: If the environment has a second text model, Agent Studio MUST show the choice "Thorough" or "Fast" for each agent, and the people who can edit the agent today MUST be able to change it. Otherwise it MUST NOT show the choice.
- **FR-007**: Agent Studio MUST suggest "Fast" for Routing and Welcome, and "Thorough" for all others.
- **FR-008**: As long as nobody has chosen a model for an agent, it MUST use the strong one. The suggestion alone changes nothing, and Agent Studio MUST show "Thorough" for such an agent.
- **FR-009**: The choice MUST be part of the draft and of the published version, like the agent's other values: it can be reviewed, compared, restored and tested before it is published. A version without a choice MUST stay as it is.
- **FR-010**: In voice and in text, each request of an agent MUST go to the model of that agent's choice in the version that the conversation started with. This includes the greeting of Welcome and the goodbye of its agent.
- **FR-011**: An agent set to "Fast" MUST answer with the strong model if the environment has no second one. The log MUST say so.
- **FR-012**: When a request to the fast model fails or takes too long, the same MUST happen as with the present model. The runtime MUST NOT ask the strong model instead.
- **FR-013**: Work that belongs to no agent MUST stay with the strong model: shortening a long conversation, judging, and the words of simulated callers.

**Quicker requests**

- **FR-014**: Requests to either model MUST reuse an open connection where one is available. If the previous answer of the conversation is still ending, a request MUST wait for its connection for at most 50 ms, and then use or open another one. The limits for hosts, size, time and sign-in MUST stay as they are.
- **FR-015**: A reused connection MUST NOT cause a request to be sent twice, and an answer MUST NOT reach another request or conversation.
- **FR-016**: In every request of an agent, the parts that are the same for all agents MUST come first, then the agent's own parts, then the conversation. The words that an agent receives MUST NOT change.
- **FR-017**: The number of requests that a conversation may have open at once, and how a running request is ended, MUST stay as they are.

**What people can see**

- **FR-018**: For each request of an agent, the log MUST say which of the two models was used and how long the request took, also when it failed. If the service reports how much of the request it reused from earlier ones, the log MUST say that number too. As one yes/no value, it MUST say whether the request used a connection that was already open. The log MUST NOT contain content, sign-in data or instructions.
- **FR-019**: The guides MUST describe how to add, choose and take out a second text model, in which order to update, and the check in the Test Lab before a release.

### Key Entities

- **Second text model**: an optional deployment of the environment, next to the present text model and with the same values.
- **Choice of an agent**: "Thorough", "Fast" or not chosen. It belongs to the agent and is published with it.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For every environment file of today, the plan has 0 changes.
- **SC-002**: In a test in voice and one in text, all of Routing's requests go to the fast model and all of the specialist's to the strong one.
- **SC-003**: In a text conversation of five turns with one model and no interruption, only one connection to that model is opened.
- **SC-004**: Every request of an agent in the tests has one log entry with the model, the time and whether it used an open connection, and none of the entries contains a word of the conversation.
- **SC-005**: Once an environment has a fast model, the same 20 simulated calls are held with Routing on "Thorough" and on "Fast". With "Fast", the median time of a handover is lower, and no more requests reach the wrong agent. This is checked before the release, not in this pull request.
- **SC-006**: In a test in which the service reports a reused part, the log entry of that request has exactly this number. In `int`, the entries show whether later requests of an agent reuse more than the first one.

## Out of Scope

- Other providers, a choice for each request, and starting work before the caller has finished.
- More than two text models.
- Adding a second model to `int`. As in #586, a change of its own does that, after the platform review.
- A new voice model, or other words in the shipped instructions.
- How long a model thinks before it answers. Both models use today's setting.

## Dependencies

- #586 (pull request #594) and #587 (pull request #608) are merged.

## Assumptions

- Faster text models that can use tools are available, such as `gpt-6-luna` and `gpt-6.1-terra` in [Microsoft's list](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure). The plan checks their regions, deployment types and limits. The operator picks one in the environment file and checks the quota of the subscription first.
- The model reuses what it has already read without a further setting, if the beginning of a request is long enough and identical ([Microsoft's description](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/prompt-caching)).
- "Thorough" is the present text model, and "Fast" the second one. The names say what to expect, not which product is behind them.
- The Status page keeps showing the strong text model as today.
