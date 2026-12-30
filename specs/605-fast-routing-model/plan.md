# Implementation Plan: A fast model for Routing and Welcome, and quicker model requests

**Branch**: `copilot/add-fast-model-routing-welcome` | **Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Summary

- **A second text model.** An environment file can have `model.text_fast` beside `model.text`. The runtime gets its name
  in one setting. Without it, nothing changes.
- **A choice for each agent.** Agent Studio shows "Thorough" or "Fast" if the runtime reports a second model. The
  version stores only "Fast".
- **Open connections.** Today the runtime opens a new connection for each request. Now a conversation keeps its
  connections open between requests, for both models.
- **The order of the instructions** is already right. A test keeps it that way, and no instruction changes.
- **One log entry for each request of an agent**, with the model, the time, whether it used an open connection, and the
  number of reused tokens.

The plan builds on `main` with #608: the first sentence is spoken while the agent still writes, and Routing hands over
directly. Neither changes.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, security", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because the protected delivery accepts one more deletion, the published configuration gets a field, and requests of a conversation share connections. The second model follows the speech model of #520 in Terraform, the checks and the status, and the field follows the agent description of feature 007, so both use known mechanisms.

Checks: `ci.py check` (Ruff, mypy, locks), `verify_terraform.py check` with the mocked plans of `modules/model-access` and `app_environment`, and the pytest files named in [quickstart.md](quickstart.md). CI runs them in the jobs that `Project checks` aggregates.

Impact: on merge no environment gets a value, so every agent keeps the present model and Agent Studio looks as today. Two things do change everywhere: conversations keep connections open, and the log gets one more entry for each request of an agent. Later, a fast model costs only what is used, but its capacity counts against the quota of the subscription.

Rollout: this change adds no fast model. A later change does, after the platform review under *Risks and deferred reviews*: first update the console and the runtime, then add `text_fast` to the environment file, then choose "Fast" for Routing in a draft, test it in the Test Lab and publish. The recorded comparison of SC-005 and Principle XVIII comes before a release.

Success and failure checks: tests prove that without the value the plan, the settings, the status, the stored versions and the requests are those of today; that Routing uses the fast model and a specialist the strong one, in voice and in text; that five turns open one connection; that the greeting of a voice call uses a connection that is already open; and that no request is sent twice after an interruption or a closed connection. After a deployment, `check_environment.py` compares the setting and the deployments with the file. In `int`, the change has failed if the new log entries show more failures than before, or if handovers with "Fast" aren't quicker or reach the wrong agent more often. The wait of 50 ms has failed if the first handover of a conversation usually shows `connection_reused` as `false`; then it can go again.

Recovery: choose "Thorough" and publish, or restore the earlier version. That works at once for new conversations and needs no deployment. Taking `text_fast` out of the file also returns every agent to the strong model. For the connections, going back to the earlier image is enough, because they leave nothing behind. An earlier image refuses a version with "Fast", so publish without it first.

Flow: an editor opens an agent, sees "Model" with "Thorough" selected and the suggestion below it, chooses "Fast", and the draft changes as for any other field. Review, test, publish and restore work as today. Without a second model, or while the runtime can't be reached, the choice isn't there and a stored choice stays as it is.

Layout: one labeled select "Model" directly below the row with name and community, with one sentence below it. It uses the page's existing controls, in today's *Agents* page and in the *Instructions* tab of the Studio. At 320 px it takes the full width, like the other fields.

Reading order: name, community, model, its sentence, then the prompt. The sentence belongs to the select through `aria-describedby`, so it's read with it.

Accessible use: a native select with a visible label, usable by keyboard and screen reader. The suggestion is text, not a color. The checks with axe and at 320 px cover the page with the choice shown.

Diagram: the diagram in *Speaking Model and Working Agents* of `docs/architecture.md` gets the two text models: each working agent goes to the strong model, or to the fast one if its choice is "Fast" and the environment has one. Shortening a long conversation always goes to the strong one.

Diagram index: no new diagram file, so no index gets an entry. The diagram stays in `docs/architecture.md`, which `README.md` links to.

## Technical Context

**Language/Version**: Python as locked in each application, Terraform 1.17.2

**Primary Dependencies**: the existing FastAPI, Reflex, OpenAI SDK, OpenAI Agents SDK, httpx2 and azurerm versions. No new one.

**Storage**: an optional field in the existing configuration documents. No new container.

**Testing**: pytest with a local HTTP server for the connections, `terraform test` with mocked providers; Ruff, mypy, `terraform fmt` and TFLint through `ci.py check` and the `terraform` job

**Target Platform**: Azure Container Apps and the existing Foundry account

**Project Type**: two web applications with Terraform

**Performance Goals**: one connection for a conversation of five turns without an interruption (SC-003). A quicker handover with "Fast" (SC-005), measured before a release.

**Constraints**: no change of `int.tfvars.json`, of any instruction or of the order in which they are joined; no new account, network, role or key

**Scale/Scope**: seven tasks

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing account, runtime and environment file. Terraform manages the deployment.
- **II**: no key and no new permission. Each request carries its own sign-in, also on an open connection. The delivery
  accepts one more exact address, for deletion only.
- **III**: each task changes its documents in the same commit, including the diagram.
- **IX**: tests come first in each task, for what can break.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: a person answered Q1 to Q3 and Q7. Implementation waits for a person's approval.
- **XIII**: only this feature's directory, `code/` and `docs/` change, no shared asset.
- **XVI**: one optional model and one optional field, no list of models and no rule engine.
- **XVII**: one more control of a kind that the page already has.
- **XVIII**: a faster model changes how agents behave. The runbook requires the recorded comparison before a release.
  Here nothing is released.

## Design

Names, values and refusals are in [the contract](contracts/text-models.md), fields and rules in
[data-model.md](data-model.md), and what was read and tried in [research.md](research.md).

### Which model answers (US1)

- **One adapter for both models.** A conversation has one adapter for its text requests. It gets the name of the fast
  deployment as an option and picks the deployment for each request. A second adapter would double the limits, the
  waiting for running requests and the end of a conversation (FR-017).
- **The choice comes from the version** that the conversation started with. `build_agents` gives each agent its own
  model. The greeting uses the choice of Welcome, and the goodbye that of its agent.
- **Always the strong model**: the check before a voice call starts, shortening a long conversation, judges and
  simulated callers.
- **No second model**: an agent set to "Fast" uses the strong one, and the log says so (FR-011). A failed request to
  the fast model is handled by the code that handles failures today (FR-012).

### The choice in Agent Studio (US1)

- **Stored**: `model: "fast"`, or nothing. "Thorough" removes the field, so a version without "Fast" looks exactly as
  today, and an earlier release can read it.
- **Shown** when `/v1/status` names a fast model. The page reads the status in the background, as the Studio does
  today for the voice model. If that fails, the choice is hidden and the stored one stays.
- **Suggested**: a sentence, worked out from the role. It's never stored.
- **In the comparison** of versions the field is called "Model", with "Fast" and "Thorough".

### Open connections (US3)

**What the client does today**: it doesn't keep them. `FoundryTextAdapter._client()` builds a new HTTP client for each
request and closes it afterwards, so each request sets up a new encrypted connection. This part therefore needs work.

- **One pool for each conversation.** The adapter owns it and closes it at the end. Connections are never shared
  between conversations, so an answer can't reach another one (FR-015).
- **A light client for each request**, as today, with its own sign-in, size limit and time limit. Closing it ends only
  its own request and leaves the pool open.
- **Read a stream to its end.** Today the runtime stops at the last event, and that alone closes the connection. A
  trial showed it: with a pool, five requests still opened five connections, and with reading on, one. So the runtime
  reads the rest in the background, for at most one second. The answer isn't held back, and the end of a conversation
  doesn't wait for it: it cuts the rest.
- **A request that follows at once waits for at most 50 ms** (Q7). In a handover or after a tool, the next request can
  start before the rest is read. It goes on as soon as the rest is there. After 50 ms it opens a second connection, or
  uses that one if it's already there. The wait comes before the request is counted as open, and within its time
  limit. It's one constant, so it's easy to remove.
- **The first connection of a voice call is opened by the check before the call.** This request to the strong model
  exists today and runs before the voice starts and before the caller hears anything. The greeting comes next and uses
  the same adapter, so it finds this connection open, also when Welcome is "Fast", because both models have the same
  address. Nothing more is needed. In a text conversation there is no such check, so the greeting opens the first one.
- **Cutting a request closes its connection**, as today. A conversation still counts a cut request as ended only after
  that.
- **Nothing is sent twice**: no retries, as today. Before a connection is used again, the library checks whether the
  other side has closed it.
- **Not used again after 45 seconds** without use. The library's default of 5 seconds is shorter than many pauses between two
  turns.
- **Judges and generated speech** keep a connection for each request. They belong to no agent.

### The order of the instructions (US3)

This part stays small, so that #613 and #634 fit: **one test and no other change.**

| Part of a request | In each request of an agent |
| --- | --- |
| Platform rules, global prompt | The same, also for other agents in the same mode |
| Prompt of the agent and its addition | The same for this agent |
| Tools and capabilities | The same for this agent and version |
| Handovers that are offered | Mostly the same. Fewer while a caller is being transferred or when a request is too large |
| Conversation so far | Grows at the end. Starts anew when a long conversation is shortened |
| Newest message and tool results | Different each time, at the end |

- **How it was checked**: by reading how `compose_instructions` joins the texts, how the conversation builds the input
  and what the SDK sends. In the instructions and in the input, nothing that changes stands before something that stays.
- **The test** compares two requests of the same agent: the instructions are identical, start with the platform rules
  and the global prompt, and the earlier conversation is an exact beginning of the later one. It checks no fixed
  wording, so the added sentence of #613 and the language of #634 can come in.
- **#613** also adds a request for some steps at the *end* of the instructions. The beginning stays the same, but the
  instructions of those steps aren't identical. Whoever merges second then lets the test compare the beginning only.
  #634 adds a language that stays the same during a call.
- **What the service reports**: `usage.input_tokens_details.cached_tokens` in the Responses API. The name is current.
  It goes into the log entry.
- **What to expect**: the service reuses only from 1,024 tokens. The shipped instructions of Welcome and Routing have
  about 2,400 to 2,700 characters, so their first request will probably show 0. For models from GPT-5.6 on, such as
  `gpt-6.2-sol` in `int`, the service marks the newest message as the end of what it stores. As we read it, later
  requests of the same conversation can gain, and separate conversations hardly do. The number in `int` will show it.
  If it stays low, a marker for the fixed part is a possible next step, in a change of its own, because it changes the
  shape of the requests.

### The log (US3)

One entry, `test.model.request`, for each request of an agent: which model, the role of the agent, the time, how it
ended, and after an answer the tokens read and reused. It also says whether it was the agent's first request in this
conversation, so that the gain of later ones can be seen. One yes/no value, `connection_reused`, says whether the
request used an open connection. The HTTP library reports when it opens one, so this needs no private code. The
fields are closed lists, yes/no values and numbers, so no content fits in
([contract](contracts/text-models.md#log-entry)). Today's entries stay as they are.

**Does the wait of 50 ms pay off?** The first handover of a conversation shows it, because only one connection is open
then. Look at the entries with `first` as `true` and the role `routing` or `ordinary`:

- **Hardly any has `connection_reused` as `false`**: the open connection was free in time, so the wait can stay.
- **About one in each conversation has `false`**: the wait is in vain and goes.
- **Don't count later handovers.** By then a second connection can be open. They show `true` even if they waited in vain
  ([trial](research.md#wait-for-the-connection)).
- `false` is normal for the greeting of a text conversation, after an interruption, and after more than 45 seconds
  without a request.
- `true` alone doesn't say that the wait was needed. `request_seconds` includes the wait.

### Terraform, checks and delivery (US2)

- **Terraform**: `text_fast` is optional with the same fields as `text`. Its deployment comes last in the order,
  because the account accepts one change at a time, so no existing one changes.
- **Checks**: `validate_environment.py` applies the same rules before a plan, and `check_environment.py` compares the
  setting and the deployment afterwards.
- **Delivery**: the exact address of the fast deployment joins the list that has the speech model today. Only a
  deletion is accepted, and only when the file no longer names it. A replacement stays blocked.

## Rejected alternatives

| Alternative | Why not |
| --- | --- |
| One adapter for each model | Two limits, two pools and two endings for one conversation |
| One pool for the whole runtime | Fewer connections, but one conversation could disturb another, and none could close its own at its end |
| HTTP/2 | Another library, and a cut request would leave its connection open |
| Wait for the end of the stream before the answer goes on | It would add time to every answer |
| Never wait for the connection | Q7 was answered with A |
| Open a connection in advance for the greeting | The check before a voice call already does |
| Store "Thorough" too | Two ways to say the same, and an earlier release would refuse such a version |
| Store the suggestion | Q1 was answered with A |
| Ask the strong model when the fast one fails | Q2 was answered with A |
| Join the instructions in another order | It is already right, and #613 and #634 change the same lines |
| Markers for reuse in the request | See *What to expect*. First the number from `int` |

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| The fast model sends callers to the wrong agent | Nobody gets it without a choice. The comparison of SC-005 comes before a release. Choose "Thorough" again |
| A shared connection carries an old answer | A cut or unfinished request closes its connection. Tests interrupt in each phase and count the requests |
| The service closes a quiet connection sooner than 45 seconds | The library notices it before sending and opens a new one. A test closes it from the other side |
| It closes in the same moment as the request is sent | The request fails as it does today and isn't sent again. The log shows how often. Then a shorter time helps |
| #613 or #634 merges first with schema 2.4.0 | The field takes the next free number: one constant and one accepted version in each application |
| The service ends its answers slowly, so the wait is in vain | Such a request loses at most 50 ms. The log shows it, and removing the wait is one line |
| Reuse stays at 0 | No harm: nothing depends on it. The number shows it |

**Disabled increment** (constitution, Principle X). No environment gets a fast model here, and the tests of *Success
and failure checks* prove that nothing changes without one. Taking the value out undoes it. One independent review is
therefore asked to wait for [#273](https://github.com/PerfectThymeTech/allegro/issues/273), as for #586, with
@marvinbuss as owner:

- **Platform**: the second text deployment, its cost and quota, and the deletion that the delivery accepts. Due before
  a second text model is added to any environment.

The open connections and the log entry aren't part of this exception: they work from the first deployment after the
merge. The reviews of the pull request cover them and aren't deferred. The approval of this plan decides the exception.

## Project Structure

```text
code/backend/src/caller_runtime/             adapter, choice of the model, setting, status, log
code/management/management_app/              field, choice in both pages, comparison, status
code/contracts/                              schema of the published configuration
code/infra/terraform/modules/model-access/   the second text deployment
code/infra/terraform/app_environment/        value, its rules and the setting
code/tools/scripts/                          checks and delivery
docs/                                        architecture, runbooks, configuration guide, status
```
