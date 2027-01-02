# Configuration Guide

## Scope and Entry

Management owns one organization, `default`. Authorized managers share its complete active
configuration; there is no customer/tenant selector, organization-creation workflow, draft
approval, scheduling, explicit rollback screen or agent playground. The console v2 shell can
[show and compare published revisions](#view-and-compare-revisions-console-v2). Runtime reads management
APIs, never its private Cosmos containers. Relationships configure handover permissions, not
which same-community peers an ordinary agent can discover.

Feature 002 now uses fresh-start configuration schema/HTTP v2. The shared foundation includes
publication, runtime policy projection, cache freshness and protected-role admission controls.
The Community and Agent page (one graph of default and custom communities) and the Settings page
are implemented locally.
The shared text/speech runtime, signed-ticket gateway, same-origin relay and browser console
are implemented behind explicit reviewed composition. Controlled graph/runtime/browser tests
do not qualify actual providers or physical devices. Feature-001 evidence below remains historical.

Default local startup remains the credential-free foundation shell. The configuration editor
has an explicit guarded non-test factory, `create_managed_app`, separate from the default
module application. It requires reviewed resources and independent authorization; neither a
browser header nor an environment flag supplies that authorization. The lower-level
`create_app(editor=EditorServices(...))` and `editor_asgi(application)` remain available for
explicit assembly and the synthetic test host. Actual live composition remains unconfigured
and blocked by the separate qualification gates.

For synthetic local editing from the repository root:

```powershell
uv run --directory code/tools --locked --no-sync python scripts/smoke.py --editor
```

Open the emitted loopback HTTPS URL. The self-signed certificate and `/_test/login/manager-one`
route belong only to the excluded test host, not the management wheel or a real Entra flow.
Only declared synthetic managers exist. The host rejects live identity injection before work.
All data is volatile; Ctrl+C stops owned processes and disposes the temporary profile.

Dependency preparation uses the Microsoft Python/npm proxies described in
[setup](development-setup.md) and [repository layout](repository-layout.md), with ordinary TLS validation.
Normal SSR export, isolated generated directories, a 180-second build budget and a 120-second
readiness budget are retained. A healthy foundation probe is not proof of live editor or call
readiness. See [US2 evidence](acceptance/us2.md) for measured results and remaining limits.

## Guarded Management Composition

The non-test entry is implemented in
[management_app.py](../code/management/management_app/management_app.py) and
[composition.py](../code/management/management_app/composition.py). It returns a `ManagedApplication`
that is directly callable as ASGI, with the Reflex event guard and ingress boundary already
installed. Its `reflex_app` and `api` attributes support explicit host integration; do not
serve an unwrapped underlying app instead. No default startup, environment toggle or test
login route selects this factory.

Prepare the frontend separately, then use Reflex's normal backend-host configuration
(`__REFLEX_SKIP_COMPILE=true`, also used by the local smoke host) to avoid package installation
and frontend compilation during backend construction. This framework control does not grant
composition authority or disable any identity, review or storage checks. Controlled backend
tests reject frontend-install attempts; the separate browser suite retains its normal build.

A deployment-owned `ManagementRequest` binds opaque environment, configuration-container,
audit-container and review references to the Entra policy and distinct runtime audience,
role and permitted workload clients. Settings and request form a canonical SHA-256
fingerprint, excluding the transient process instance ID. A trusted `ManagementAuthority`
must independently verify actual resource/review scope and return an exact-bound UTC grant
valid for at most five minutes. Supplying reference strings or constructing a grant in
application code is not independent environment qualification.

Authorization precedes resource construction and is rechecked before protected-role
bootstrap, after bootstrap and at ASGI lifespan startup. Construction shares one ten-second
deadline; teardown has a separate bounded ten-second budget. Denial, expiry, binding changes,
construction failures and cancellation cannot fall back to local storage or fixture login.
Once returned, resources close exactly once on failed startup or normal shutdown. A caller
that abandons an unstarted handle must explicitly close its supplied resources. A resource
factory owns cleanup of partial allocations if it fails before returning them. Provider
exception details are replaced with fixed composition errors.

The trusted `ManagementResourcesFactory` supplies management-owned Cosmos configuration and
audit ports, `EntraSigningKeys` and `MsalCodeFlow` from the existing Entra adapter, immutable
reviewed capabilities, secret-detection policy, approved destination/credential references,
explicit readiness and resource cleanup. It is responsible for independently qualified
identity, container ownership, consistency, network and TLS configuration; the composition
does not discover credentials, provision resources or certify these facts itself.
The factory reuses the actual Cosmos repositories, bootstrap/audit services, authenticated
configuration/runtime/capability routers and session-bound `EditorServices`. Only approved
`secret://` aliases reach the credential resolver. Direct public-read and maintained MCP
transports retain pinned public DNS/TLS, reviewed schemas/actions, output allowlists and
current-policy revocation checks. The extra write ingress is limited to the existing
authenticated capability and revocation endpoints, not arbitrary business paths.

```mermaid
sequenceDiagram
    participant Host as Explicit reviewed host
    participant Factory as Management composition
    participant Authority as Independent review authority
    participant Resources as Approved resource factory
    participant Store as Management-owned Cosmos ports
    participant ASGI as Guarded Reflex and API
    Host->>Factory: Request, settings, authority and resource factory
    Factory->>Authority: Verify scope and exact fingerprint before effects
    Authority-->>Factory: Short-lived bound startup grant
    Factory->>Resources: Construct explicit ports within original deadline
    Resources-->>Factory: Bound resources and cleanup
    Factory->>Authority: Recheck before bootstrap
    Factory->>Store: Idempotent protected-role bootstrap
    Factory->>Authority: Recheck after bootstrap
    Factory-->>Host: Initialized guarded ASGI handle
    Host->>ASGI: Lifespan startup
    ASGI->>Authority: Fresh startup authorization
    Host->>ASGI: Lifespan shutdown
    ASGI->>Resources: Close once
```

The focused local contracts use the existing Entra/MSAL and MCP adapters with controlled
HTTP transports, real signed test JWTs and a Cosmos SDK double. They check authenticated
HTTP and session-bound Reflex draft editing, complete publication, conflict preservation,
runtime consumption, public-read execution, revocation and cleanup. They are not actual
Entra login, cloud resource validation, physical process restart or real-Cosmos durability.
The default health shell remains credential-free, with management configuration and live
calls false. A successfully authorized composed lifespan may report management configuration
true after its supplied readiness probe succeeds; `live_calls` remains false.

The following T122 paragraph records feature-001 verification of its earlier source revision;
its counts and qualification boundaries are preserved, not reasserted for schema 2.

T122 local verification: all 17 focused composition cases and all 430 management tests,
including the existing real-browser editor regressions, pass on Windows. The required local
repository gates pass, including strict management/runtime typing, credential-free Terraform
validation, secret/publication guards and all 203 tooling tests. All 33 documents validate
and all 30 Mermaid diagrams render with the unchanged sandboxed validator. The final focused
run also verifies isolated backend work directories and rejects frontend-install attempts;
the tracked frontend lock and private-feed configuration are unchanged. These are local
results, not new hosted CI, image publication or live-environment acceptance.

## Approval before Publishing

An environment can require that someone other than the draft's owner approves a draft before it
goes live. It is off by default.

| Setting | Value |
| --- | --- |
| `CALLER_APPROVER_ROLE` | Name of the app role that may approve. Optional, and different from every other role. Terraform passes it from `app_environment.identity.roles.approver`. |
| `CALLER_DRAFT_APPROVAL` | Absent, or `required`. |

An approver must also have the editor role, because only editors can read drafts. The start is
refused with `approval_needs_role` if approval is required without a role, with
`approval_needs_drafts` while drafts are off, and with `settings_invalid` for any other value.
No deployed console can require approval yet: also with [drafts](#draft-storage) on, the console
and the default prompts command both refuse the setting with `approval_needs_drafts`. The reviews in
[#298](https://github.com/PerfectThymeTech/allegro/issues/298) come first, then
[#297](https://github.com/PerfectThymeTech/allegro/issues/297) assigns the role and switches
approval on.

Where drafts are on and approval is required, only an approved draft can be published:

| Refused publish | What to do |
| --- | --- |
| A draft without an approval, or changed after it | Select **Request review** on **Releases** and wait for the approval |
| Any publish without a draft, by session or access token (`approval_required`) | Save the change as a draft and ask for a review |
| The default prompts command, once drafts are on (`configuration_rejected`, exit code 1) | Make the change in a draft; nothing was written |

Only the first configuration of a new environment needs no approval. The
[diagram](#personal-drafts-in-the-disposable-host) shows request, approval and publish.

## MCP Servers from the Console

An environment can let editors add public MCP servers without a sign-in, whose tools only read. It
is off by default, and no environment selects it yet.

| Setting | Value |
| --- | --- |
| `CALLER_MCP_SERVERS` | Absent, or `enabled`. Terraform sets it when `app_environment.application.mcp_servers_enabled` is `true`. |

The start is refused with `settings_invalid` for any other value. In the older console it changes
nothing. The setting is part of the reviewed fingerprint, so switching it on or off needs a new
review.

To add a server, choose **Manage tools and connections** > **Add MCP server** in Agent Studio:

1. **Address**: enter a name and the address, and choose **Connect**. The address must be public, start
   with `https://` and contain no user, password or key. One sentence says what is wrong, and nothing
   is saved.
2. **Tools**: open a tool to see its description and inputs, and choose **Try it** to read a result.
   Then choose the tools to allow. A tool that changes or deletes data can't be chosen.
   Nor can one whose inputs could take too long to check: with a `pattern` or an `$id`, a reference
   to itself or to another place than a definition or an input, five or more lists of unique
   entries, a long list of fixed values that aren't all text, a whole number above 64 bits, or about
   1,000 parts or more.
3. **Save**: confirm that the chosen tools only read data, and choose **Save to draft**. The server and
   its tools are then in your draft only. Give the tools to agents in the
   [Tools tab](#tools-tab-console-v2), and publish.

A try sends what you enter to the server, and so does each call of an agent. A call can contain what a
caller said. The console records who allowed a tool and when, and replaces any other entry that a
request contains. It never records inputs or results.

If the address is already in your draft, the page says so and shows its allowed tools as chosen. Saving
then replaces them: a tool that you no longer choose also leaves every agent that had it.

The dialog lists the servers in your draft with name, host, number of allowed tools and state. The
console asks each server when you open the dialog or the Tools tab, and never in the background:

| State | Meaning | What to do |
| --- | --- | --- |
| **OK** | The server offers each allowed tool exactly as it was allowed | Nothing |
| **Changed** | A tool has another description, mark or other inputs, or is gone. Each of its calls is refused | See below |
| **Not reachable** | The server gave no list that can be used. Its calls may fail | Try again later, or remove the server |
| **Off** | The setting is off, the connection is turned off, or a manager has blocked the server | Ask an operator or a manager, or turn the connection on |

To allow a changed tool again, choose **Tools** next to the server. Open the tool to compare
**Allowed** with **Offered now** side by side, and choose **Try it** if you like. Characters that you
can't see are shown as a code such as `\u{200b}`. A changed tool stays chosen, and the page names each
one. Clear the ones you don't want any more, which takes them from every agent. Then choose
**Allow again**, confirm that the tools only read, and publish. Until then, the published version
still refuses the tool. A tool that is gone or can't be chosen any more is named, and saving removes
it from every agent.

When the setting is off, a version that already has such a server can still be published unchanged or
with fewer tools. A new or changed server is refused. The servers stay in the list as **Off**, and
agents can't use their tools.

## Quality Result before Publishing

An environment can require that a draft passed its run on the **Quality** page before it goes
live. It is off by default, and no environment selects it yet. Without it, a missing or failed result
is only a warning on **Releases**.

| Setting | Value |
| --- | --- |
| `CALLER_QUALITY_GATE` | Absent, or `required`. Terraform sets it when `app_environment.application.quality_gate_required` is `true`. |

The start is refused with `quality_gate_needs_evaluation` without `CALLER_EVALUATION_STORAGE`,
with `quality_gate_needs_drafts` while [drafts](#draft-storage) are off or with the older
console, and with `settings_invalid` for any other value. The default prompts command reads the
same setting and refuses in the same way. Terraform and `validate_environment.py` refuse these
combinations before a deployment. The setting is part of the reviewed fingerprint, so switching
it on or off needs a new review. To do so, follow
[Release gate of the console](runbooks/platform.md#release-gate-of-the-console).

Before an environment requires the result, it needs test cases, and callers with at least one
judge that blocks a release. Without them no draft can pass, so nothing could be published. The
independent security and privacy reviews in
[#273](https://github.com/PerfectThymeTech/allegro/issues/273) come first too.

Where the result is required, only a draft that passed with exactly its current content can be
published. The newest run on the draft counts. If part of its result is missing, it is treated
as damaged, even if the run was cancelled or stopped. If the result is readable and the run
was cancelled or stopped, the draft is treated as not run. Neither case falls back to an
earlier pass.

| Refused publish | What to do |
| --- | --- |
| Failed (`quality_failed`) | Correct the draft and run it again |
| Changed after its run (`quality_outdated`) | Run it again, or undo the change |
| No run yet, or the newest run was cancelled or stopped and its result is readable (`quality_not_run`) | Run the draft on **Quality** |
| Run or scoring not finished (`quality_pending`) | Wait for the result |
| No judge that blocks a release (`quality_no_verdict`) | Turn on **Release gate** for a judge and run it again |
| Part of the result is missing, even if the run was cancelled or stopped (`quality_damaged`) | Run it again |
| Result can't be read within 5 seconds (`quality_unavailable`) | Try again |
| Any publish without a draft, by session or access token (`quality_needs_draft`) | Save the change as a draft and run it |

Only the first configuration of a new environment needs no result. If an approval is required
too, the answer names each condition that isn't met. The new live version starts as "Not run",
because publishing can write the same content in a newer format.

## Notification Storage

`CALLER_NOTIFICATION_STORAGE` turns on the [notifications](architecture.md#notifications) of the
v2 console. `enabled` is the only valid value. Without the setting there is no bell, no API, no
session field and no client for the container. The older console ignores a valid value. Any other
value, even an empty one, stops the start with `settings_invalid`.

It is on in `int` since 2026-12-28, for tests of the maintainer with made-up data. The independent
privacy and security reviews in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) are still
open. Don't set it in any other environment before they are recorded.

- **Upgrade:** without the setting, the reviewed fingerprint stays the same.
- **Turn on:** the fingerprint of the v2 console changes, so the new settings need their own review.
- **Turn off or roll back:** remove the setting and restore the earlier reviewed fingerprint
  together. Stored notifications stay until they expire, or go at once when Terraform removes the
  container.

Terraform sets it together with the container and the console's access. See
[how to switch it on and off](runbooks/platform.md#notifications-of-the-console).

### Send an event from another feature

Call `send` once, after the feature's own change has succeeded:

```python
notifications.send({
    "type": "revision-published",
    "subject": "revision-13",
    "audience": ["editor", "tester"],
    "revision": 13,
    "person": "Kim Lee",
})
```

`send` returns at once and never raises. The event is stored in the background within two seconds,
without a retry; a failure is logged without content and the event is lost. The type and subject
form the ID, so sending the same event twice stores it once. A new event needs its type, values and
text template in `management_app/models/notifications.py`. Use labels, counts and a colleague's name
only, never prompts, notes, conversations or data about callers.

## Draft Storage

`CALLER_DRAFT_STORAGE` turns on [drafts](architecture.md#drafts-in-the-live-console) in the v2
console: an editor's save stays their own draft until they publish it. `enabled` is the only valid
value. Without the setting there is no draft, no API and no query for one, and a save goes live as
before. The older console ignores a valid value. Any other value, even an empty one, stops the
start with `settings_invalid`.

It is on in `int` since 2026-12-28, for tests of the maintainer with made-up data.
Before other people get access or another environment sets it, the reviews by another person in
[#298](https://github.com/PerfectThymeTech/allegro/issues/298) must be recorded.

- **Upgrade:** without the setting, the reviewed fingerprint stays the same.
- **Turn on:** the fingerprint of the v2 console changes, so the new settings need their own review.
- **Turn off or roll back:** remove the setting and restore the earlier reviewed fingerprint
  together. Stored drafts stay unused until they expire, 30 days after their last change. If the
  setting returns before that, their owners find them again.

Terraform sets it with `app_environment.data_store.drafts_enabled`, and changes nothing else. See
[how to switch it on and off](runbooks/platform.md#drafts-of-the-console).

## Evaluation Storage

`CALLER_EVALUATION_STORAGE` turns on the management app's
[evaluation module](architecture.md#evaluation-module), including the background tasks for
evaluation runs and for judging.

| Value | Effect |
| --- | --- |
| Missing | The module is off: no evaluation container is opened, no task starts, and the [Datasets](#read-and-change-datasets-console-v2), [Judges](management-frontend.md#judges) and [Simulated callers](management-frontend.md#simulated-callers) pages say that they aren't set up here |
| `enabled` | The module is on, without audio clips |
| `https://<account>.blob.core.windows.net` | The module is on, and dataset cases can have [made-up audio clips](security.md#audio-clips-of-dataset-cases). They are stored in the `evaluation` container of this account. [Generated speech](management-frontend.md#generate-speech-and-variants) also needs this, and a runtime with a [speech model](runbooks/platform.md#speech-model) |
| Anything else, also an empty value | The start stops with `settings_invalid` |

After changing the address back to `enabled` or removing it, delete the unused clips by hand within
24 hours, as the [runbook](runbooks/evaluation.md#after-switching-audio-off) describes.

Terraform sets the address while `app_environment.evaluation.enabled` is `true` in the environment
file. The same value gives the management app access to the evaluation storage and deletes runs, their
conversations and results after 30 days. Never set the setting or grant the access by hand. The
[runbook](runbooks/evaluation.md#switch-it-on) has the steps.

It is on in `int` since 2026-12-28, for tests of the maintainer with made-up data.
Before other people get access or real data is used, the reviews by another person in
[#273](https://github.com/PerfectThymeTech/allegro/issues/273) must be recorded.

Before turning it on, deploy a runtime version that accepts the `origin` field in
[text permits](conversation-endpoints.md) and has the
[judge endpoint](conversation-endpoints.md#judge-a-test-conversation). Without the field, the runtime
refuses every conversation of a run. Without the endpoint, judging waits, and after 60 minutes the
results become **Error** and stay so.

Test runs leave [audio cases](security.md#audio-clips-of-dataset-cases) out. The details of a dataset
and the estimate of a run say how many there are. A run without any text case is refused.

Judges read handovers and tool calls from the runtime's own text history, which Terraform keeps for
1 day after the last turn (`text_history_ttl`). A conversation that isn't scored by then, for example
because the management app was off, gives **Error** for the judges that need them.

- **Upgrade:** without the setting, the reviewed fingerprint stays the same.
- **Turn on:** the fingerprint changes, so the new settings need their own review.
- **Turn off or roll back:** remove `app_environment.evaluation.enabled` and restore the earlier
  reviewed fingerprint together. Stored items stay unchanged and can be read again after turning it
  back on, apart from runs older than 30 days, which are deleted then. Items that were running then
  fail, and waiting ones continue. Missing results are made up. Remove the setting before you roll
  the runtime back to a version without the judge endpoint.

### Read and change datasets (console v2)

A dataset is a named set of made-up test cases for comparing versions of Allegro. **Datasets**
(`/datasets`) needs both the [console v2 shell](management-frontend.md#console-v2-candidate) and
the setting above. Both are on only in `int`. The page shows who saved each version. Without the
setting, the page says that datasets aren't set up here.

Testers and editors can read:

- The table lists every dataset, and the source filter narrows it. Select a dataset to see its
  cases, and open a case to see every caller turn. Copy the address to share the dataset; the link
  always opens its latest version.
- **Coverage** counts the cases of each scenario per source, in the latest versions. A cell without
  cases is marked as a gap, and a sentence names the gaps. Archived datasets and those for judges
  don't count, and the source filter doesn't change the card. With more than 50 scenarios, the
  card shows the 50 with the most gaps and says how many more there are.
- **Versions** lists who saved each version and when. An older version opens read-only, also for
  editors. **Back to latest** returns to the current one.
- If a case names an agent that is no longer live, the page marks that stored name. Testers get
  this note, not the live agent list. No note is shown if the live revision cannot be read.

Only editors can change datasets. Use made-up text only, never data of real people:

- **New dataset** creates an empty dataset. **Add case** adds a case, and **Remove case**, inside
  an opened case, removes it after a confirmation. To correct a case, remove it and add a new one.
- **Scenario** suggests the scenarios that datasets already use, and also accepts a new one. If you
  type a known scenario in upper or lower case, it is saved in the spelling that is already shown.
  Stored cases don't change. While the coverage can't be read, the scenario is saved as typed.
- **Import** adds many text cases from one file, see [below](#import-text-cases).
- Each change saves a new version, and a message names it. Earlier versions never change, so a
  removed case can still be read there.
- If someone else saved first, nothing is saved, and the page shows their version. When you add a
  case, a message names that version and its number of cases, and your text is kept; **Save** again
  adds it to that version. A removal has to be started again.
- If it's unclear whether a change was saved, **Save** or **Remove** again. The page never saves
  the same change twice.

#### Import text cases

**Import** is offered to editors as soon as there is a dataset. The file has one case per line in
[JSON Lines](https://jsonlines.org), in UTF-8, with at most 200 cases and 1 MB. **Download a
template** in the dialog gives you a file with two made-up cases:

```json
{"name": "Lost card", "scenario": "cards", "channel": "text", "turns": ["I lost my card."], "expectedOutcome": "The card is blocked."}
{"name": "New address", "scenario": "address", "channel": "both", "turns": ["I moved.", "The street is Example Road 1."], "expectedOutcome": "The address is changed."}
```

| Field | Required | Value |
| --- | --- | --- |
| `name` | Yes | At most 128 characters, unique in the file and the dataset |
| `scenario` | Yes | At most 200 characters |
| `channel` | Yes | `voice`, `text` or `both` |
| `turns` | Yes | 1 to 50 texts of at most 4,096 bytes each |
| `expectedOutcome` | Yes | At most 1,000 characters |
| `expectedAgent` | No | The name of an agent, or `null` |

Other fields and repeated fields are problems. Empty lines are skipped.

1. Choose **Import**, the dataset and the file. The file is checked right away, and nothing is
   saved.
2. Read the result: the number of cases that are ready, and each problem with its line and reason.
   A name that the dataset or the file already has is a problem, also if only upper and lower case
   differ. A text that looks like a secret is one too. An expected agent that isn't live is only a
   warning.
3. Correct the file and choose it again, or import only the good cases. They are saved together as
   one new version, and a message names it.

If the cases don't fit into the dataset, the import is refused and says how many still fit. If
someone else saved first, nothing is saved. The file is then checked against their version, and you
can confirm again. **Import** only ever confirms the result that you see. If it is unclear whether
the import was saved, **Try again** first compares with the stored version, so the cases are never
added twice. The file itself is never stored or logged.

## Explicit Browser-Test Runtime

The non-default runtime entry is [composition.py](../code/backend/src/caller_runtime/composition.py)
and `create_app(test_runtime=...)` in [main.py](../code/backend/src/caller_runtime/main.py).
It requires reviewed exact management/Azure model hosts, distinct management audience,
reasoning deployment, voice deployment with its model (`gpt-live-1` in its pinned version, or a
later model) and region, available Live quota of at least five,
identity/private-store/lifecycle/retention review, model limits and explicit existing resource/
credential factories. Reasoning review covers streaming, function tools, disabled storage
and structured output. No default credential, resource discovery, container initialization or
environment-toggle activation is provided.

Two settings choose the voice deployment for calls, simulated callers and the status page. Set both or
neither; without them the runtime uses `gpt-live-1`:

| Setting | Value |
|---------|-------|
| `CALLER_LIVE_DEPLOYMENT` | Name of the voice deployment, different from the text and speech model's deployment |
| `CALLER_LIVE_MODEL` | Its model: `gpt-live-1`, `gpt-live-1.1` or `gpt-live-1.2`. It decides the words of the instructions |

Only one of them, an empty one, an unknown model or an invalid name stops the start with
`settings_invalid`. The runtime never guesses the model from the name.

Two more settings name the other voice deployment of the environment. A call starts with it if the voice in use
refuses twice. Terraform sets them for an environment with two voice deployments. Set both or neither:

| Setting | Value |
|---------|-------|
| `CALLER_LIVE_OTHER_DEPLOYMENT` | Name of the other voice deployment, different from the voice in use and from the text, fast and speech model's deployment |
| `CALLER_LIVE_OTHER_MODEL` | Its model, one of the three above |

Without them there is no other voice. The same mistakes as above stop the start with `settings_invalid`.

One optional setting adds a second, faster text model. It uses the endpoint, the sign-in and the reasoning effort of
the present text model:

| Setting | Value |
|---------|-------|
| `CALLER_TEXT_FAST_DEPLOYMENT` | Name of the fast text deployment, different from the text, voice and speech model's deployment |

Without it there is no second model and every request uses the present one. An empty or invalid name, one of another
deployment, or `gpt-live-1` stops the start with `settings_invalid`.

The existing runtime authority must already be initialized explicitly and independently
reviewed. Missing/corrupt authority fails before acquiring credentials. New admission reads
the latest authenticated management publication; old sessions keep their exact pin and both
hashes. The shared configured Welcome model is checked without tools before initial ready;
speech additionally validates its Live session. Text never allocates Live to start or clean up.
The pending management console cannot select a revision, agent, provider URL or identity.

One test per stable tenant/actor applies across cookies, modes, tabs and devices; uncertain
cleanup occupies one of five slots. Startup has the original signed ten-second deadline,
then new accepted work has its own immutable budget (20 seconds for text; for voice
`speech_work_seconds`, 30 by default) including queue/model/tool/transfer time, at most eight
steps and no retries. Initial startup expiry is not a later-session timer.
Only accepted user text or verified input speech resets 120-second idle; lifetime stays 600
seconds and earlier login/security expiry wins. Stop requires no surviving business/login
permission and uses the separate bounded cleanup path.

A voice agent change keeps the one Live session and its generation: the old agent's work is
fenced by the agent epoch, and nothing is closed or reconnected (feature 007). There is no
interrupt command; the caller interrupts the voice assistant by speaking. Unknown closure at the
end of a test ends it with capacity still occupied, not reconnect or success. Closure evidence
is resource-specific: verified no-attempt disposal, definitively settled/disposed text work, or
exact authenticated Live close plus settled work. Never use time, restart, a missing provider
ID, cancelled coroutine or TCP close as evidence that capacity is free. Reviewed recovery uses
the same verifier, not direct store editing, force-clear, socket adoption or replay.

Runtime context is volatile and bounded to 256 KiB, transcript to 64 KiB; user text is at most
4 KiB and complete text reply at most 64 KiB. Invalid/busy/duplicate text, heartbeat and output
cannot refresh idle. Timed transcript fragments are not authoritative turns or consent.
The active agent gets every voice request with words together with the shared history and asks
back itself; a request without words only makes the voice assistant ask the caller to repeat it,
and no agent or capability runs. Only directed published paths and current reviewed management
grants can authorize actions; provider/model claims and append acknowledgements cannot establish
action success or audible playback.

Current local verification passes 845 backend and 246 tools cases, including real local TLS,
signed permits, twenty publications/new starts, retained pins and current-grant revocation
with controlled external ports. Native CI and actual Foundry identity/deployment/features/
quota/region/lifecycle/retention, supported physical devices and real-duration five-manager
capacity remain separate evidence gates. No actual provider call, deployment or excluded
phone/hosting integration is implied.

## Identity and Permissions

HTTP configuration routes and Reflex events require an authorized configuration manager.
Entra verification pins tenant, issuer, distinct web/API audiences, time validity, role and
delegated scope; OIDC browser login additionally uses one-use state, PKCE and nonce. Runtime
roles cannot manage configuration. There is no actor-header or environment-variable bypass.

Browser cookies contain opaque handles, not OAuth tokens. They are Secure/HttpOnly,
SameSite=Strict, host-only and expire at the earlier of token expiry or 15 minutes. Writes
require matching Origin and CSRF; never mix bearer and cookie identities. Reflex binds the
server-owned socket/state token to an actor and checks session validity before enqueue and
execution. Do not put OAuth tokens in browser storage or public Reflex state.

Sessions and editor drafts are process-local. Restart requires reauthentication; deployment
must not claim shared-session scale-out without separately reviewed routing/storage. A fresh
state token is required when switching actors. Test fixture login does not qualify live Entra.

## Graph Contract

The authoritative structural contract is [configuration.schema.json](../code/contracts/configuration.schema.json),
with matching strict Pydantic models and a schema-parity test. Extra fields/coercion are not
accepted. IDs are opaque, nonempty identifiers of at most 128 characters. Names are trimmed,
nonempty and at most 128 characters; agent-name uniqueness is case-sensitive.

| Entity | Fields and meaning |
|---|---|
| Complete graph | `schemaVersion=2.0.0`, `agents`, `communities`, `relationships`, `communityConnections`, `layout`, `tools`, `mcpConnections`; all references resolve within this graph |
| Published revision | Graph plus server-owned `id`, `organizationId=default`, increasing `revisionNumber`, UTC `createdAt`, verified opaque `createdBy`, canonical SHA-256 `graphHash`; immutable after publication |
| Active pointer | `id=active`, `organizationId`, `revisionId`, `revisionNumber`, UTC `publishedAt`, server `_etag`; conditional publication base, not an editable graph field |
| Agent | `agentId`, unique `name`, `prompt`, `enabled`, `role`, nullable `communityId`, `capabilityAssignments`, optional `description` (schema 2.3.0, at most 1 KiB of UTF-8), optional `model` (schema 2.5.0, only `fast`); nonempty prompt when enabled |
| Community | `communityId`, `name`, `routingDescription` (not blank when saved or published, feature 008), `enabled`, `entryAgentId`; entry is an ordinary member, and an enabled community requires an enabled entry |
| Relationship | `relationshipId`, `sourceAgentId`, `targetAgentId`, `allowedContextFields`; distinct ordinary endpoints in one community, unique ordered pair, only `request_summary` and `transfer_reason` context names. Since feature 007 the context names are kept as stored but filter nothing: every agent sees the whole conversation |
| Community connection | `connectionId`, `sourceCommunityId`, `targetCommunityId`, `allowedContextFields`; distinct existing communities and a unique ordered pair, never an implied reverse path. A connection is a direct handover to the target's entry agent; its context names are kept but ignored |
| Layout | `communities` positions and `agentsByCommunity`; each position has `nodeId`, finite `x`/`y` within -100000 through 100000, belongs to that view and grants no permission |
| Tool | `toolId`, `name`, `description`, `schemaVersion`, `inputSchema`, `outputAllowlist`, `enabled`, `approvedDestinationRef`, optional `mcpConnectionId`, fixed `effect=read_only`, fixed `classification=public` |
| MCP connection | `connectionId`, `name`, `approvedEndpointRef`, `enabled`, `reviewedCapabilityCatalog`, and either an opaque `credentialRef` or, for a server added in the console (schema 2.7.0), its public `address` |
| Reviewed action | `actionName`, `inputSchema`, `outputAllowlist`, fixed `effect=read_only`, fixed `classification=public`; for a server added in the console also `allowed`: the `description` the editor saw, `readOnly` if the server said so, `allowedBy` and `allowedAt` |
| Assignment | `agentId`, `toolId`, exact `permittedActionNames`, JSON-object `allowedInputConstraints`; owner matches the enclosing ordinary agent, with no classification override |

Input schemas use JSON Schema 2020-12 and cannot fetch external references. Output allowlists
are nonempty. Approved destinations are administrator-owned HTTPS references. The only
addresses that editors enter are those of public MCP servers (schema 2.7.0); they have no credential. Input constraints configure a desired restriction object; the later
capability gateway must interpret/enforce them before live attempts. Catalog editing alone
does not execute a tool or grant permission to private/mutating data.

Serialized revisions, including server metadata, are limited to 512 KiB. Permission authority
is capped at 128 KiB; revision/pointer/policy publication plus reserved envelope space stays
below 768 KiB. Untrusted document depth is capped at 64. Reduce a rejected graph rather than
splitting it into partial writes.

There are at most 50 communities, 200 agents and 1000 total directed connections. Prompt and
routing-description limits are 16 KiB and 4 KiB of UTF-8 respectively; each agent has at most
128 effective reviewed tools/actions. Existing stricter catalog/review restrictions remain.
Schema 1 is rejected rather than translated. No old publications exist for this fresh-start
change; no compatibility endpoint, data migration, reset or direct store edit is provided.

Managers use `GET/PUT /v2/configuration`. Runtime uses the distinct workload-only
`GET /v2/runtime/configuration`, with immutable revision provenance and two hashes. Management
first verifies full `graphHash`, which includes layout. It removes layout and MCP credential
references, then calculates canonical `policyHash` over the projected policy. Runtime verifies
that policy hash and retains the management-verified full hash without falsely recalculating
it from missing fields. Neither browser data nor the model chooses revision/security identity.

New runtime admission needs a valid publication less than 30 seconds old and an enabled
eligible business community. A matching authenticated ETag/304 revalidates the exact current
snapshot from request acceptance time; authentication/transport time does not extend the
window. Outages, invalid replies, absent data, backward time or stale publications deny new
admission. Existing holders retain their immutable pin; last-good content is not new-session
authority. A fresh protected-only bootstrap remains editable but cannot admit a conversation.

## Community and Agent Page

Open **Community and Agent** (`/communities`) from the sidebar; it needs the editor role. The old
`/configuration` routes redirect here (`/configuration/test` redirects to `/test`). See
[management-frontend.md](management-frontend.md) for the frame, roles and node conventions.

The page shows one graph of all communities with their agents inside. Three default communities,
Welcome, Routing and Goodbye, hold the pre-defined agents. They are drawn with a dashed border, a
lock icon and a **Default** label and cannot be renamed, deleted, disabled or joined by links; a
custom community uses a solid border, a pencil icon and a **Custom** label. Select a node (or its
entry in the outline below the graph, which is the keyboard and screen-reader route) to open its
settings panel under the graph.

- **Communities**: add one from **Add a community** (name, routing description, entry agent). A
  link from Routing to a custom community marks it routable; a custom community that nothing
  routes to is flagged **Unreachable**, and one without an enabled entry agent is flagged
  **Invalid** and blocks publishing. Deleting a community names the connections it removes first.
- **Community description (required)**: every community needs a routing description, shown as
  **Description (required)** in its settings. Routing chooses the community by it, and the voice
  assistant learns what the service can do from it. Publishing a community whose description is
  empty or only spaces is refused with `community_description_required` at
  `communities[N].routingDescription`, and the editor shows
  `Community "<name>" needs a description.` under the field for each such community. A revision
  published before this rule still opens, so its descriptions can be filled in.
- **Agents**: add, rename, enable or disable, move to another custom community and delete custom
  agents. The entry agent of a community cannot be disabled, moved or deleted until another entry
  is chosen. The settings panel shows when and by whom the agent last changed in a published
  revision, and holds the agent's **Description (used to choose handover destinations)**, with
  a byte counter (see [Handovers](#handovers-schema-230)).
- **Handovers**: draw a link between two agents of the same custom community. Links across
  communities, to pre-defined agents or between default communities are refused with the rule
  that blocked them; the refusal changes nothing. A link carries no context fields: every agent
  sees the whole conversation. A community connection is labelled **Direct handover to the entry
  agent**.
- **Tools**: the Tools section below the graph lists the reviewed tools, the agents that use each
  one, and confirms a removal by naming the agents that lose it.

Positions and collapsed communities are kept in this browser only (local storage per origin and
user, at most 400 entries); they are not part of a revision.

Edits stay in a draft until **Publish**, which shows a summary (new revision number, communities
that will be unreachable, and communities that block publishing) before it writes. While the page
is open, a newer publication by someone else shows a notice with its revision number; the draft
is never replaced silently, and **Reload** is your choice.

In the [Console v2 candidate](management-frontend.md#console-v2-candidate) the same editor is
**Agent Studio** (`/studio`). Its settings open in the inspector beside the canvas instead of under
the graph, **Show outline** in the toolbar of the canvas opens the list of communities and agents,
and **Manage tools and connections** opens the Tools section in a dialog. **Add** opens a menu for a
community, agent, handover, community connection or Routing link. An agent or a connection starts at
the selected community and a handover at the
selected agent; an entry that can't be used now says why and keeps the menu open. A bar below the canvas lists the problems
of the draft, the ones that block publishing first. **Open** selects a community to correct;
**Add handover from Routing** and **Disable** fix all communities that callers can't reach at once,
in the draft only. All rules above apply unchanged. **Test agent** opens the
[Test Lab](management-frontend.md#console-v2-candidate), which starts on the published configuration,
not on the draft. The browser first warns about unsaved changes. A change counts from the first
key, also before the server has answered it. Without the tester role the button is unavailable and
says so. See
[Agent Studio canvas](management-frontend.md#agent-studio-canvas-v2) for its symbols and lines.

**View** next to the title changes only what you see. **Voice** and **Text** highlight the agents
with a voice or text addition and fade the others. A faded agent still works in both channels.
The toolbar at the bottom left zooms, and **Fit to screen** shows everything. While the canvas has
the focus, these keys work too:

| Key | Action |
|------|------|
| `+` or `-` | Zoom in or out by 10 percentage points, between 20 and 200 percent |
| `0` | Go to 100 percent |
| `F` | Fit everything to the screen |

The minimap at the bottom right shows all communities and the part you see. Click or drag in it to
jump to another part. Dashed means unreachable, dotted invalid and a thick outline selected. A small
canvas doesn't show it.

When you come back in the same browser, view, zoom and position are as you left them. Another browser
or another user starts with everything on the screen.

### Inspector (console v2)

The inspector exists only in the v2 shell, which is on only in `int`. Select an
agent to see its name, its role and community, and an on/off switch at the top. Below them, labels
show **Changed in draft**, the number of tools and handovers, and in words whether the agent is
disabled or its community is disabled, invalid or unreachable. A pre-defined agent can't be switched
off; the inspector says why. **Delete agent**, next to the switch, asks for confirmation.

| Tab | Holds |
|---|---|
| Instructions | Name, community, the [prompt stack](#prompt-stack-console-v2) and the description |
| Handovers | Everyone the agent can hand over to, and why |
| Tools | [The agent's tools](#tools-tab-console-v2) and whether their calls work |
| History | The published revisions that changed the agent |

The open tab stays open when you select another agent, and text you typed survives a change of tab.

- **Handovers** shows the entry agent of the agent's community as a locked row, **Entry agent of this
  community**, unless a link leads there already. It can't be removed. If callers don't get it, the
  row says why, for example because the entry agent is disabled.
- **Changed in draft** stays until the change is published or undone. It covers the agent's or
  community's own settings and tools, not a changed handover or connection alone.
- **History** lists revisions newest first, with number, date (UTC) and editor, and marks the one
  that created the agent. **Show older** adds ten more. A revision that changed only the agent's
  handovers isn't listed. To see what a revision changed, open
  [Releases](#view-and-compare-revisions-console-v2).
- The line at the bottom says when the agent was last published, by whom and in which revision, or
  **Not published yet**.

**Handovers** lists where the agent can send a caller: colleagues, connected communities with their
entry agent, Routing with the communities it can reach from here, and Goodbye. Each row says why it
is there.

- **Locked** rows are fixed and can't be removed, but they aren't always offered. For example,
  Routing stays in the list when it can reach no other community from here.
- **Not offered to callers** marks a row that callers don't get now, for example because the target
  is disabled. If the agent or its community is disabled, a notice says that none is offered.
- The number at the top counts the handovers you can remove, offered or not. Handovers *to* the
  agent are listed at the colleague that has them.
- **Add a handover target** opens a list with a filter. It offers only allowed targets: colleagues in
  the same community that aren't in the list yet, and other communities. A connection to another
  community applies to every agent of the agent's community, so removing it asks first. The bin
  removes a handover, and a refused change shows its reason in the tab. At 1,000 handovers and
  connections in total, nothing can be added.
- Routing lists the communities it leads to. Adding or removing one changes only its **Routable**
  setting, and removing asks first; the limit doesn't apply. A sentence above the list says that
  Routing can hand over to any enabled agent of these communities, even without a link.
- Welcome hands over to Routing automatically after the greeting, and Goodbye hands over to no one.

A community has the same layout with the tabs **Settings** and **Connections**. **Routable** shows
the setting, so a disabled or invalid community can carry it too. A default community shows
**Fixed** and has no switch or tabs.

### Prompt stack (console v2)

The Instructions tab shows every text the agent receives, from top to bottom, with its size. Switch
between **Voice** and **Text**; the choice stays when you select another agent. Select a layer to
open it.

| Layer | Where you change it |
|---|---|
| Voice frontend (Voice only) | Channels. It speaks with the caller, passes each request to the agent and never sees the agent's texts |
| Platform rules, with the rule added by **Announce agent changes** and a line that there are no progress reports when a text asks for `report_progress`. They always end with the fixed line about being an AI | Channels, except the fixed line |
| Global prompt | Channels |
| Agent prompt | Here. **Restore default** resets a pre-defined agent |
| Voice or text addition | Here, with **Add** and **Remove** |

- **Set in Channels** opens the section that holds the text. Your unsaved Studio changes stay.
- A layer without text says **empty**, and the agent doesn't receive it.
- **New** and **Changed** compare an addition with the loaded version.
- A text over its own limit says so. It stays in the draft, but publishing refuses it.
- Shared layers show the version the Studio has loaded, not unsaved changes in Channels.
- The total below the stack is the full text with your unsaved changes and the blank lines between
  the layers. The voice frontend and the fixed line about being an AI don't count. If voice or
  text is over 36 KiB, a warning names it, also when the other mode is selected.
- **Preview full prompt** shows that text for the selected mode, read-only, with **Copy**.
- While a request runs, the runtime can add a short text that the tab doesn't show: that another
  agent passed the request on, or that the agent must answer now (see
  [Handovers](#handovers-schema-230)). In a call, it also says what the voice's words count for and
  how to read a [number that is said twice](#voice-and-text-behavior-schema-220). It doesn't count
  toward the 36 KiB.
- **Try in Test Lab** opens the Test page. It needs the tester role and tests the published version.
- **Handover description** isn't part of the instructions. Colleagues, Routing and the agents of
  other communities read it to decide on a handover. Other communities read only the beginning. For an
  entry agent, Routing reads the community's routing description instead, and other communities read
  both. Pre-defined agents have no such field.

**Review prompt** below the agent prompt asks a model what to improve. It reads the prompt and the
handover description together with everything the agent gets: the shared texts, the additions, its
handovers and its tools. It needs the AI judges to be set up.

- Within 30 seconds you get one sentence about the whole and up to eight suggestions, the most
  important first. Each one is **Important** or **Optional** and has a reason, the passage and the new
  text. A good prompt gets none.
- You can go on typing meanwhile, or choose **Cancel review**.
- If a text seems to contain a secret, nothing is sent, and the page names the text.
- **Apply** replaces exactly the passage in your draft with the new text, which you can change before.
  The card then says **Applied**, and **Undo** puts the old passage back. **Dismiss** removes the card.
  **Apply all** applies one after the other what is left and fits. Nothing is saved or published.
- A suggestion can't be applied if its passage has changed or is there more than once, if the text would
  get too long, or if it would seem to contain a secret. Undo needs the new text in the field exactly
  once. If a suggestion only removed a passage, Undo works until the field changes. The card says why.
- After applying, try the draft in Test Lab and check it in Quality.
- The review is gone when you leave the page, load the draft again or start another one. The
  [flow](architecture.md#evaluation-module) shows what happens in between.

The **Standard system** bar below the canvas shows what applies to every agent: the voice model with
the voice, and the sizes of the shared texts for text. Each part opens its section in Channels. If
the model can't be read, the bar says **model unknown**.

The [limits and the order](#voice-and-text-behavior-schema-220) are the same as on the legacy page.

### Tools tab (console v2)

This tab, too, exists only in the v2 shell. It lists the tools of the selected agent, each with
"read only", its connection if it has one, and its state. The first state that applies is shown:

| State | Meaning |
|---|---|
| **Blocked** | Calls are refused because of a security decision. One blocked action is enough; the open row names it. Publishing never adds or lifts a block, but publications before this rule stored blocks that remain |
| **Not reviewed** | The tool, its constraints or its destination don't pass the runtime's checks: for example, the tool no longer matches its review, or it belongs to a server from the console and [that setting](#mcp-servers-from-the-console) is off. Calls are refused |
| **Off** | The tool or its connection is turned off |
| **Not reachable**, **Changed** | Only for a tool of a server from the console, see [its states](#mcp-servers-from-the-console). A changed tool is refused; the open row says how to allow it again |
| **Reviewed** | None of these. Each call still checks its input against the constraints |

If the server can't read what is blocked, every tool shows **State unknown** and **Retry** reads it
again. You can still edit the tools.

- **Open a row** to choose the permitted actions and enter the input constraints. A tool keeps at
  least one action; to take away the last one, use **Remove from agent**. While the tool or its
  connection is off, no other action can be permitted. Constraints must be a valid JSON Schema;
  otherwise the earlier ones stay.
- **Add a reviewed tool** lists the reviewed tools that the agent doesn't have. If a connection is
  missing, the entry names it; add it first in the dialog. For a tool with several actions, choose
  the first one. Only reviewed actions that the configured connection lists are offered. A tool that
  isn't configured yet is turned on in the draft. A configured tool that is off stays off. An agent
  can have at most 128 tools and actions.
- **Manage tools and connections** opens the Tools section for all agents in a dialog. The button is
  in this tab and in the inspector when nothing is selected. In narrow windows, **Tools** in the
  studio bar opens it too.

Publishing decides what works from the next call on, also in conversations that started earlier. A
tool that is off, removed or no longer permitted is refused. Publish it again, and it works again. A
conversation makes only calls that both the revision it started with and the published one allow.

**Off** isn't a security measure: any editor can publish the tool again, and so can restoring an older
version. If a tool must stay refused for security reasons, a manager
[blocks it](runbooks/capabilities.md#security-blocks). No publication lifts a block; only a manager can.
[What decides about a tool call](runbooks/capabilities.md#what-decides-about-a-tool-call) shows all checks.

Pre-defined agents can't use tools.

## Settings Page

Open **Settings** (`/settings`); it needs the editor role. It groups the service settings by topic:

- **Voice**: the voice drop-down lists the runtime's voice catalog grouped by language, labeled
  like "Quartz — English (Australian), feminine", with the environment default marked. The idle
  timeout is an integer from 30 to 120 seconds, for voice calls. After this long without a word,
  Allegro asks whether the caller is still there. It ends the call after the same time again. If
  the caller asked for a moment, Allegro asks after 60 seconds at the earliest. The voice
  conversation instructions, voice platform rules, voice global prompt and the quiet update on
  delegation switch are described below.
- **Text**: the reply length limit is an integer from 1 to the runtime's limit; it applies to text
  replies and delegated work, not to spoken output. The text platform rules and text global
  prompt are described below.
- **Handovers**: the **Announce agent changes** checkbox, described in
  [Handovers](#handovers-schema-230).
- **Introduction**: your own words for the half sentence that says that Allegro is an AI, described
  in [Introduction as an AI](#introduction-as-an-ai).
- **Service (read-only)**: the Foundry service host, the text and voice model deployments and the
  voice region.

The Settings page has its own draft, separate from the graph draft. **Publish settings** writes a
new revision that is the loaded active revision with only `conversationSettings` replaced, so
unpublished graph edits are never published with it, and publishing the graph never publishes
unsaved settings. Only values that differ from the environment defaults are stored; an absent
value means the default. Published settings apply to conversations started afterwards; running
conversations keep theirs. If another revision was published meanwhile, the page keeps your values
and offers **Reload** to publish them on top of it. When the runtime cannot be reached, the voice
catalog and limits are unknown, so the settings are read-only with an explanation.

In the v2 console the same settings are on the **Channels** page (`/channels`), one section at a
time: **Voice**, **Text**, **Handovers**, **Introduction** and **Service**. **Telephony** is listed
too, but is planned and not available yet. **Service** has no settings: it shows whether the conversation service and
both models answer. A menu marks the sections with unpublished changes, the voices are cards, the
idle timeout is a slider, and **Publish settings** covers the changes of all sections. A refused
value opens its section. During a conversation service outage, Channels shows stored values for the
voice, idle timeout and reply length limit, or **unknown** if they were not stored. Unpublished edits
remain in the draft. Hidden edits to those settings do not trigger **Changed** badges on the fields
or their sections until the service recovers and the draft values are shown again.

The play button on a voice card plays a short sample of that voice, and **Stop** ends it. Playing a
sample doesn't choose the voice; press anywhere else on the card for that. "Sample unavailable"
means that the voice has no sample or that it can't be played. The voice can still be chosen and
published.

Management validation refuses a voice outside the runtime catalog (rule `conversation_voice`),
unless it is the published one, and values outside the limits (rule `conversation_limit`). Until the
runtime status has been read, only the published voice is accepted. The runtime refuses a revision
with values outside the limits, but not because of its voice: calls then use another one.

### Creating the voice samples

This is for maintainers with access to the Azure voice deployment. A script has every voice of the
catalog say one fixed greeting in its language and saves each clip in
`code/management/management_app/voice_samples/`. Each voice uses a short, billed voice session. The
script sends only the greeting, its own reading instruction and silence, never a prompt, caller text
or setting. Create the clips again when the voice model changes, and add the new ones when a voice
joins the catalog. A new language first needs a greeting in the script.

1. Prepare the runtime's environment as in [development setup](development-setup.md) and sign in
   with an Azure identity that has the **Cognitive Services OpenAI User** role on the account, for
   example with `az login`.
2. Set `CALLER_LIVE_ENDPOINT` to the `https` address of Allegro's Azure voice account, and set
   `CALLER_APPROVED_HOSTS` to the runtime's comma-separated list of approved hostnames. The script
   stops before sign-in if the endpoint's exact hostname is not on the list or the list is missing.
3. Run the script from the repository root. On Windows, use `code/backend/.venv/Scripts/python.exe`.
   Add `--voice marin` for a single voice and repeat the option for more.

   ```text
   code/backend/.venv/bin/python code/tools/scripts/create_voice_samples.py
   ```

4. If a clip fails, is silent or is longer than 8 seconds, the script names the voice, keeps its
   earlier clip and ends with an error. Run it again for those voices.
5. Listen to every clip. The voice model holds a conversation and may not read the greeting word for
   word. Delete a clip that says anything else or sounds wrong, and create that voice again. Have
   someone who speaks the language check the greeting.
6. Add the clips you listened to in a pull request. They ship with the next release of the
   management app.

An account with a private endpoint, such as the one of `int`, is reachable only from its own network.
There, run the script on a machine in that network, or with its owner's approval inside the runtime
container: copy the script to `/tmp`, run it with `/app/.venv/bin/python` and
`--output /tmp/voice_samples`, then copy the clips out before the container restarts.

### Voice and text behavior (schema 2.2.0)

The Voice and Text sections also hold the texts that shape each modality. Every text shows a byte
counter and **Restore default**; a text that is not stored shows the shipped default and a
**Default** marker.

| Field | Section | Limit | Used by |
|-------|---------|-------|---------|
| `voiceInstructions` | Voice | 1 byte to 12 KiB | The speaking model (GPT-Live) only |
| `voicePlatformRules` | Voice | 0 to 8 KiB | Every working agent in voice conversations |
| `voiceGlobalPrompt` | Voice | 0 to 8 KiB | Every working agent in voice conversations |
| `textPlatformRules` | Text | 0 to 8 KiB | Every working agent in text conversations |
| `textGlobalPrompt` | Text | 0 to 8 KiB | Every working agent in text conversations |
| `expectedLanguage` | Voice (list "Expected language") | a language of the voice catalog | The start of a voice conversation: its voice and, in shipped texts, the language of the greeting |
| `languageVoices` | Voice ("Voices for single languages") | one voice per language | The start of a voice conversation in that language |
| `quietHandover` | Voice (switch "Quiet update on delegation") | on or off | The quiet update the speaking model gets on each delegation |
| Agent `voiceAddition`, `textAddition` | Agent settings panel | 0 to 4 KiB each | That agent, in that modality only |

A working agent's instructions are composed per modality in this order, separated by a blank
line, with empty parts left out:

1. the modality's platform rules, always followed by the fixed line about being an AI (see
   [Introduction as an AI](#introduction-as-an-ai)), also when the rules are empty,
2. the modality's global prompt,
3. the agent's prompt,
4. the agent's addition for that modality.

Agents don't have the `report_progress` tool. When one of the four texts of a modality still asks for
it, one line that there are no progress reports follows the platform rules of that modality.

The composed text is at most 36 KiB in either modality, without the fixed line and, in text, without
the line about progress reports. The speaking model
never receives platform rules, global prompts, agent prompts or additions: it gets the voice
conversation instructions, its own fixed line about being an AI and the delegation scope, one
line per community it may delegate for, taken from the routing descriptions (see [Handovers](#handovers-schema-230)).

- **Absent means default.** **Restore default** removes the stored value, and an empty agent
  addition is not stored. A revision is written as schema `2.2.0` only when it carries at least one
  of these fields; otherwise it keeps `2.1.0`. The runtime receives every setting resolved.
- **Confirmation.** Publishing changed platform rules or voice instructions (including restoring
  them) opens "This can break voice or text behavior. Publish anyway?". The API refuses such a
  change without the confirmation with `platform_rules_unconfirmed`.
- **Limits.** A text over its limit, or a composed agent instruction over 36 KiB, is refused with
  `configuration_text_too_large` and the field's path.
- **Empty platform rules** are allowed; the Test page then shows "Platform rules for voice are
  empty" (or text).
- **Words for the voice model.** An own text for the voice conversation needs the words of the
  model that speaks in this environment:

  | Voice model | Hand work to the agents | Don't hand it over |
  |-------------|-------------------------|--------------------|
  | `gpt-live-1` | `Generate <\|SpawnThinking\|>` | `Do not generate <\|SpawnThinking\|>` |
  | `gpt-live-1.1`, `gpt-live-1.2` | `Delegate to the backend` | `Do not delegate` |

  The runtime puts in the right words only for a text that a release shipped, also an earlier
  one, and only while it is unchanged. After one changed character it is an own text, which is
  sent as it is: adapt it yourself when the environment changes its voice model. The fixed line
  about being an AI (see [Introduction as an AI](#introduction-as-an-ai)) follows after the text and
  isn't part of it, so it never turns a shipped text into an own one.
- **Quiet update on delegation** (stored key `quietHandover`) is on by default. Switched off, the
  speaking model gets no quiet note when it hands a request to the agents.
- **Language.** The shipped texts, voice and text alike, start in English and change the language
  only for a whole sentence in another language, when the user asks for it or, at the start of the
  conversation, for two or more clear words. A name, a number, an accent or a single word never
  changes it.

  When a voice call is expected in another language, such as German (feature 606), the runtime
  asks for the greeting in that language, and the shipped voice texts say "Start in German." for
  this call. Text conversations still start in English. As with the words for the voice model,
  only a text that a release shipped changes, and only while it is unchanged. In an own voice
  text, write the start language yourself: if it still says "Start in English.", the speaking
  model gets two different instructions.
- **Expected language and voices for single languages (schema 2.6.0, feature 606).** Choose both
  on Channels, Voice, in the card "Languages".
  `conversationSettings.expectedLanguage` is the English name of the language that calls start in;
  without it, that is English. `conversationSettings.languageVoices` has one voice for each language
  that needs its own, such as `{"German": "nuri"}`. `voice` stays the voice that is used otherwise.
  Publishing refuses a new language without a voice in the catalog, and a new voice that the catalog
  doesn't list for its language. What is already published stays valid: if the catalog no longer has
  the voice, calls use the one that is used otherwise. Channels then names the missing voice, its
  language and the voice used instead, until you choose another one. If the catalog no longer has the
  expected language, Channels says that too, and calls still greet in it. A revision is written as
  `2.6.0` only with one of the two fields, and users with only the tester role receive neither.
- **When the chosen voice is no longer offered (feature 642).** An update can remove `voice` from
  the catalog. Text conversations don't change, and calls that would use it start with the default
  voice of the environment. Channels names the missing voice and the voice used instead, until you
  choose another one. You can publish other changes with the missing voice unchanged; every other
  voice that the catalog doesn't have is refused. A draft with a missing voice, voice of a language
  or expected language that was never published still opens, and you can save other changes in it and
  test it, but not publish it.
- **Numbers.** The shipped voice texts ask for order, invoice and phone numbers digit by digit in
  small groups ("eight, one, five" for 815), and for amounts and dates as people say them. The
  agents write these numbers in digits, exactly as given. In every call, also with your own texts
  and in versions that are already published, the agents read a number that is said in full and
  then digit by digit as one number: "fifty, five zero" or "fünfzig, fünf null" is 50, not 550. If
  the two don't match, as in "fifty, five one", the agent first asks once which is meant. After a
  correction, only the corrected number counts.
- **Answers.** The shipped voice instructions ask the voice to react first to what the caller said,
  in one to four fresh words such as "Oh no, a leak." or "Of course.", never the same twice in a
  row, or to start with the answer when it has it. When the voice hands over a request, it says only
  this reaction and then stays silent until the application sends text. Until then, it never
  announces a check, a lookup or a booking, and never says that it needs a moment. This rule is
  about the voice's own words: the remarks that the application sends during a longer wait are still
  spoken. The answer follows in one or two short sentences. The voice never promises or guesses a
  result, such as a transfer, before the result is known. When something isn't possible, it says so
  once and offers the best next step. A version that stores the earlier shipped voice instructions
  keeps them. To use the new ones, choose *Restore default* and publish.
- **Listening.** The shipped voice instructions ask for moderate, short listening sounds such as
  "mm-hmm" while the caller explains something, never over an answer. When the caller interrupts,
  the voice stops at once, even in the middle of a word, listens to the end and answers only the
  newest request. After a greeting, a question or an answer, the caller has the next turn: the
  voice stays silent until the caller speaks or the application sends text. It adds no question,
  starts no topic and doesn't mention the silence.
- **No waiting sound.** The shipped voice instructions do not ask GPT-Live for a background sound
  during waits; between the spoken remarks of a wait the caller hears silence (see
  [waits](conversation-endpoints.md#waits)). Feature 008 tried such a sentence on int and removed
  it: GPT-Live made no audible sound, and a more specific version stopped it from hearing the
  caller. Editors who add a similar instruction to their own voice instructions should test that
  the caller is still heard.
- Users with only the tester role never receive these texts.
- New values apply to conversations started after publication; a running conversation keeps the
  revision it started with.

### Introduction as an AI

Every conversation says exactly once at the start that Allegro is an AI, for example "Hi, this is
Allegro, your digital assistant. How can I help?". It is half a sentence within the greeting, in
the language of the greeting.

- **Your own greeting.** If your Welcome prompt already says it, nothing is added. Otherwise the
  application adds the default words: "your digital assistant", or "Ihr digitaler Assistent" in a
  German greeting.
- **Your own words.** Enter them in **Channels**, **Introduction** (on the older page: **Settings**,
  **Introduction**). The section shows the default words and whether yours apply. **Restore default**
  goes back to the default words. The words are stored as `conversationSettings.aiIntroduction`
  (schema 2.4.0), for example "your virtual concierge assistant". It is one line of 1 to 120 characters for
  all languages; in a conversation in another language, Allegro is asked to say the same in that
  language. Without it, the default words apply. A new version applies to conversations that start
  after it is published.
- **Own words in the other language.** If the application has to add the words, and yours are
  English in a German greeting or the other way round, it adds the default words in the language of
  the greeting.
- **Words that don't say it.** Publishing refuses own words such as "your friendly helper" with
  `introduction_unclear` and names words that count. If such words reach a conversation anyway, it
  uses the default words.
- **Words that count.** Clear words for a machine: "AI", "bot", "chatbot", "robot", or a digital,
  virtual or automated assistant, also in German, French, Spanish, Italian, Dutch and Polish.
  "Assistant" alone doesn't count, because a person can be one, too. "AI" and words with "bot"
  don't count if they belong to another word, as in "your chatbot password"; "your chatbot for
  orders" counts. Passing somebody on to another AI doesn't count either, as in "I can connect you
  to an AI for billing" or "Ich verbinde Sie mit unserem digitalen Assistenten".
- **Language.** A greeting is in the expected language of the call, or in English if none is
  chosen, unless your Welcome prompt asks for another language. If the text is too short to show
  its language, a call that is expected in German gets the German words. In a call in a language
  other than English and German, Allegro is asked to say the same in that language; only if it
  leaves that out does the application add your own words, or otherwise the English default words.
- **Honest answers.** When somebody asks whether they talk to a person or a machine, Allegro says
  in the same answer, in one sentence, that it is an AI and goes on with the request, even if the
  greeting already said so. A fixed line in the instructions of the voice and of every agent asks
  for it, whatever your own texts say. In a call, the voice often answers this before the agent is
  ready. Every agent in a call is told that what the voice has said in reply to the current request
  counts as said, and the voice leaves it out when it passes on the answer, so the caller hears it
  once. If the voice only said that it will check, the agent gives the answer.
- **It can't be switched off.** In the EU, people have to be told that they talk to an AI (AI Act,
  Article 50, since August 2026), and the better a voice sounds, the less they notice it.
- **Not legal advice.** This rule covers only the introduction. Check with your own advisers which
  other notices you need, for example about recordings.
- **Version.** A revision is written as `2.4.0` only when it carries own words; otherwise it keeps
  the version it would have had. Users with only the tester role don't receive them. For the order
  of deployment and of going back, see the
  [runbook](runbooks/configuration.md#schema-240-deployment-and-rollback-order).

### Handovers (schema 2.3.0)

Agents hand a request over to each other as part of the same piece of work, and every agent sees
the whole conversation (feature 007). The published graph decides who may hand over to whom:

- an agent reaches its colleagues along its links in the same community;
- an agent can always return to the entry agent of its own community, also without a link. It uses
  this for a request that it can't handle and that fits no other handover;
- a **community connection** is a direct handover to the target community's entry agent;
- Routing reaches every enabled agent of the routable communities in one step, also without a link,
  and hands the request to the best-fitting one; if none fits better, the community's entry agent
  gets it;
- an agent reaches any other routable community through Routing, which hands the request to the
  best-fitting agent of that community. If the agent can't handle a request and isn't sure which
  community can, it says so, and Routing chooses among these communities;
- every working agent can end the conversation through Goodbye.

> **For editors:** Routing can hand a caller directly to every enabled agent of a community that it
> leads to, also to one that no link leads to. To keep an agent away from callers, disable it. In a
> very large configuration, an agent may be left out because the request to the model would be too
> long. It is then reached only over a link, and without one not at all.
>
> A missing link doesn't keep an agent from the entry agent of its community. Only disabling the entry
> agent does. In a very large request, this way back is left out first.

An entry agent or Routing that receives a request hands it on to the best-fitting agent and
speaks to the user only to resolve something unclear. Agents don't pass the same request back and
forth: an agent that gets a request from another one is told so, and after several handovers the
agent that has the request must answer. It then says what it can't do and what it can.

| Field | Where | Default | Used by |
|-------|-------|---------|---------|
| Agent `description` | Agent settings panel, "Description (used to choose handover destinations)" | none | Routing, the colleagues that may hand over to this agent and the agents of other communities that can reach its community; without a description they see its name |
| `announceAgentChanges` | Settings, Handovers, "Announce agent changes" | off | Every working agent, in both modalities |

- **Description.** At most 1 KiB of UTF-8; a longer one is refused with
  `configuration_text_too_large` at `agents[N].description`. Describe what the agent handles,
  not how. Routing's choice of an entry agent uses the community's routing description. When Routing
  chooses between agents, it also sees the name of each agent's community, so agents of two
  communities can have the same name.
- **What other communities read.** An agent is told about each community that it can reach directly
  or through Routing: at most the first 200 characters of the routing description, and the name and at
  most the first 100 characters of the description of each enabled agent. With many communities or
  agents it is less, down to the names of the communities. So put the topics at the beginning of both
  descriptions, for example "Invoices, payments, orders and deliveries".
- **Announce agent changes** is off by default, and handovers are quiet: "When off, agents hand
  over to each other without saying so." Agents still say who is helping when the user asks.
  When on, the line "After a handover, the receiving agent says briefly who is now helping."
  follows the platform rules of every agent. Switching it off removes the field.
- **It is not the quiet update.** "Quiet update on delegation" concerns the voice assistant: the
  silent note it gets when it hands a request to the agents. "Announce agent changes" concerns
  the agents: whether one says that it took over from another.
- **Needs and failures in text.** The shipped text platform rules ask an agent to say in its answer
  what it needs, to end with that question, and to say what failed. They don't ask for status lines:
  the application itself shows that an agent is working.
- **Handover rules in the platform rules.** The shipped voice and text platform rules end with a
  "Handover rules:" block that tells agents when to hand over. Custom platform rules published
  before feature 007 do not have it; the Test page then shows "Custom platform rules have no
  handover rules. Handovers may be less accurate." To restore the rules, use **Restore default**
  on the platform rules (this needs the platform rules confirmation), or copy the "Handover
  rules:" block of the shipped default into your custom rules.
- **Voice assistant scope.** The speaking model only decides whether to delegate. It gets one
  line per community it may delegate for (its routing description, which is required), cut to
  160 characters, either in its start instructions or, with
  `CALLER_VOICE_DELEGATION_UPDATES=true`, as updates when the reachable communities change. No
  agent prompt or user content is included.
- **Version.** A revision is written as `2.3.0` only when it carries a description or
  `announceAgentChanges`; otherwise it keeps the version it would have had. Users with only the
  tester role receive neither field.

### Text model of an agent (schema 2.5.0)

An environment can have a second, faster text model beside the strong one (feature 605). Each agent
then uses one of the two:

| In Agent Studio | Stored | The agent answers with |
|---|---|---|
| "Thorough" | no field | the strong model |
| "Fast" | `"model": "fast"` | the fast model; the strong one if the environment has no second |

- **Model** is below the name and community of an agent. The sentence below it suggests "Fast" for
  Welcome and Routing, and "Thorough" for every other agent. The suggestion changes nothing until an
  editor chooses it and publishes.
- The choice is hidden without a second model, and also while the runtime can't be reached. A stored
  choice stays as it is.
- The comparison of two versions shows "Model" with "Thorough" and "Fast".
- The choice counts for every step for which the agent is responsible, in voice and in text. The
  greeting follows the choice of Welcome, the goodbye that of Goodbye.
- The check before a voice call, shortening a long conversation, the judges and the words of
  simulated callers always use the strong model.
- If a request to the fast model fails, it ends as with the strong one. The strong one doesn't step
  in.
- Every other value is refused, also `null`.
- A revision is written as `2.5.0` only when an agent has the field, as `2.6.0` if it also has a
  language or voice for calls, or as `2.7.0` if it also has an MCP server from the console. Users with only the tester role don't receive it. A changed choice
  applies to conversations started after publication.
- Before you go back to an earlier release, follow the
  [rollback order](runbooks/configuration.md#schema-250-rollback-order).

**Pre-defined agents.** Their settings panel offers **Restore default**, which sets the draft
prompt to the current shipped Welcome, Routing or Goodbye default; the prompt stays editable.
The shipped defaults are applied to an existing configuration once, by the operator command in
the [configuration runbook](runbooks/configuration.md#slice-1-default-prompts).

US1 local checkpoint on 2026-10-30: all 534 management tests passed, including every compiled
editor/shell browser case, with no skipped/deselected required tests. The eight US1 browser
cases cover 360/768/1440 layouts, actual node dragging and keyboard/forms, directed publication,
stable links/history/shared dirty drafts, reload/discard, safe missing/anonymous links,
maximum-length names, protected-only emptiness and confirmed connection removal. Full Ruff,
strict typing and diagnostics passed; overview screenshots were inspected. All 33 maintained
documents and 31 pinned sandboxed Mermaid renders passed, along with publication/whitespace
guards. These are local Windows/synthetic-identity results, not native Linux/remote CI,
real Cosmos, Foundry, microphone/headset, alert delivery or the complete multimodal feature.

## Handover and Transfer Policy

The schema-2 runtime policy distinguishes three pure operations: an ordinary same-community
handover, initial Routing selection, and a later source-preserving community transfer. The
last uses the trusted ordinary source community, its explicit directed community edge,
Routing and the destination's eligible entry. Calling Routing with no ordinary source does
not turn a transfer into initial selection. These predicates reject schema 1 rather than
falling back to old lifecycle relationships. They neither allocate a model nor qualify an
actual text/speech transition; that remains the shared conversation executor's later work.

US2 local checkpoint on 2026-10-30: the complete backend and management suites passed 602
and 547 tests, with no skipped/deselected required cases. The three-agent compiled journey
passed at 360/768/1440, including entry, directed handover, foreign-view exclusion, layout-only
drag/reload and invalid-entry rejection without partial publication. Pure policy coverage
passed 27 cases; current model/draft coverage passed 207. Screenshots exposed a misleading
default edge crossing behind an unrelated node; only missing-position defaults were staggered,
then an actual SVG-path geometry assertion and all three browser widths passed. Mobile/desktop
screenshots were inspected. Full Ruff/mypy, diagnostics and publication/whitespace guards pass.

One initial broad backend run failed an unchanged legacy realtime timeout assertion (601
passed). That exact test and the unchanged complete rerun passed; no excluded integration,
assertion or timeout was altered. After final presentation-only layout changes, all three
agent browser journeys and 207 model/draft tests passed again. These results remain local
Windows/synthetic evidence, not native Linux/remote CI, live model handover, actual Cosmos,
headset/audio, endurance or alert delivery. No telephone/hosting scope was added or qualified.

## Communities and Protected Roles

Exactly one enabled Welcome, Routing and Goodbye exists, with no community membership.
They may receive name/prompt edits, but cannot be deleted, disabled, duplicated, repurposed or
assigned business tools. Ordinary agents belong to exactly one community. Prompt text cannot
change visibility, role or capability authorization.

Creating a community creates its ordinary entry, not implicit editable lifecycle edges. Add another ordinary
agent to a selected community with a name/prompt. Enable controls and entry choices obey the
validator; the client controls are not the security boundary. Replace an entry before deleting
that individual agent. Confirmed community deletion removes its ordinary members and related
paths, never protected roles. These operations remain draft changes until Save succeeds.

Welcome/Routing/Goodbye transitions are application lifecycle policy, never editable graph
relationships. All configured agent paths join distinct ordinary members of one community;
protected, self, dangling, duplicate and foreign direct edges reject, including forged PUTs.
Community transfers require their explicit directed community connection and Routing-mediated
destination entry. Initial Routing selection is not a community edge, and direction never
grants its inverse. Entry/enabled edits or dragging do not create or alter path permission.
Referenced nodes/connections must be repaired together before complete publication.

Context checkboxes select approved field names, not actual call text. Narrowing a field set
does not change edge direction. There is no control for raw history, audio or tool-result
transfer. The application-owned browser conversation executor and directed transfer use have
separate later-story verification. No phone research/integration or hosting work is authorized
by this change, and no existing deferred telephone/hosting qualification is reopened.

## Catalogs and Secret References

An administrator supplies immutable `ApprovedCapabilities` separately to the validator and
editor services. An empty registry denies every submitted tool/connection/action. Never build
approvals from the submitted or stored graph, model output or server-advertised annotations.
The registry is bounded to 256 tools, 128 connections and 512 KiB of review metadata.

Add reviewed connections before their linked tools. New entries begin disabled. Managers can
edit names/descriptions, enable states and approved credential-reference choices, not reviewed
schemas, effects, classification, destination or MCP association. A submitted MCP action set
may narrow the reviewed set but cannot expand or alter it. Direct tools need a separate exact
approved action list. Assignments appear only for ordinary agents and list only reviewed
actions. Input-constraint JSON is applied explicitly and is limited to a 4 KiB object in the
editor. Removing a tool cleans its assignments; remove linked tools before a connection.

Credentials are approved `secret://<alias>` references with alias pattern
`^[a-z][a-z0-9-]{2,62}$`, never credential values or arbitrary vault URLs. Versioned detection
policy scans all text/nested values before persistence. It recognizes PEM private keys, URI
userinfo, credential-bearing assignments, SAS-style signatures and bearer candidates, but
does not promise universal secret detection. Unrecognized literal credentials remain
prohibited. Errors contain field paths/codes/rule/policy IDs, not submitted secret candidates.

Existing stores with capabilities require independently reviewed approvals before exposure.
Missing/mismatched approval must fail closed, not auto-approve, delete or silently fall back.
Publishing stores no blocks: each call is also checked against the published revision, which refuses
disabled or removed capabilities and changed assignments. The permission record holds only blocks from
the security interface and those that earlier releases stored when publishing. Publishing keeps them,
so re-enabling a definition never clears a block.

## Publish, Conflict and Recovery

Text fields buffer typing locally and flush on blur, preventing server round trips from
dropping keystrokes. **Publish** first shows a confirmation with the new revision number and any
unreachable or invalid communities; confirming replaces any previous message with Saving and
publishes the complete graph with its original exact strong ETag. "Published revision N"
acknowledges only the current returned revision (with "audit pending" when the audit record is
still pending). A request failure returns to Unsaved and retains the draft, rather than leaving
an earlier success visible. Publication atomically creates a revision, advances `active` and
orders permission changes. It never writes a partial configuration.

```mermaid
sequenceDiagram
    participant Manager as Authorized manager
    participant Editor as Backend-only draft
    participant API as Management API
    participant Store as Management-owned configuration partition
    Manager->>Editor: Create or edit configuration
    Editor->>Editor: Capture logical draft ID, graph, ETag and generation
    Editor-->>Manager: Saving, previous acknowledgment cleared
    Editor->>API: PUT /v2/configuration with complete graph, session, CSRF and If-Match
    API->>Store: One deadline, full hash, conditional revision, pointer and policy batch
    alt Commit succeeds
        Store-->>Editor: Complete revision and new ETag
        alt Same logical draft and generation
            Editor-->>Manager: Published revision N for the acknowledged generation
        else Newer edits in the same logical draft
            Editor-->>Manager: Retain newer edits, advance base ETag and remain Unsaved
        else Explicitly replaced or reloaded draft
            Editor->>Editor: Ignore the old acknowledgement
        end
    else Invalid graph or stale ETag
        Store-->>Editor: Safe validation or conflict result
        Editor-->>Manager: Unsaved, original values retained
    else Request unavailable
        API-->>Editor: Safe unavailable outcome
        Editor-->>Manager: Unsaved, original values retained
    end
```

GET returns the complete revision and ETag. PUT requires one exact If-Match: missing is 428,
stale is 409, weak/wildcard/malformed is 422, oversized is 413, invalid is 422, unauthorized
is 401/403, unavailable dependencies are 503 and expired request budget is 504. Authentication,
validation, publication and bounded audit/denial work share the original ten-second deadline.
No query parameter may select another organization. Errors use safe `application/problem+json`
and correlation IDs; rejected values and unsafe property names are not echoed.

On 409, both managers' local edits remain distinct; no silent merge or overwrite occurs.
The page names the newer revision and keeps the draft; **Reload** is the explicit choice to
fetch the latest published revision. On 422, the message names the refused items; other draft
values remain intact. Never bypass validation by changing a prompt, raw role flag, ETag or
database item.

Successful publication returns 200 with `X-Audit-Status: recorded` or `pending`. Pending means
the graph is already committed: retain its returned revision ID and recover metadata audit,
not the graph write. See the [configuration runbook](runbooks/configuration.md).

### View and compare revisions (console v2)

**Releases** (`/releases`) exists only in the [console v2 shell](management-frontend.md#console-v2-candidate),
which is on only in `int`. It needs the same access as editing. It only
reads: nothing on the page publishes, restores or changes a revision.

- The list starts with the live revision, newest first, with its number, title, time and author.
  **Load more** adds older revisions.
- Select a revision to see what it changed since the previous one. Select a change to see its
  lines, marked as added or removed. The first revision has nothing to compare with.
- **Compare revisions** shows the changes between any two revisions in the list, from **From** to
  **To**. **Close** returns to the selected revision.

To go back to earlier values, enter them and publish a new revision. Where
[drafts](#draft-storage) are on, you can
[load an earlier revision](#personal-drafts-in-the-disposable-host) into your draft instead.

Where drafts are on, **Export** in the details of a revision downloads the complete published
revision as one JSON file, for example to keep it in Git. It has no callers, datasets, judges,
recordings or settings of Azure. If the file can't be made, the page says why. [File of an exported version](version-file.md) describes it, with the
commands that check and compare files.

A revision that was published from an imported file says where it came from, for example
"From INT, R28". It says "From INT, R28, changed" if its content differs from that revision, for
example because you edited the draft, the file was changed by hand or something isn't available in
this environment. Other addresses and sign-ins don't count as a difference.

## Personal drafts in the disposable host

The [synthetic Console v2 tests](../specs/129-per-user-drafts/quickstart.md) and a live
v2 console with [drafts](#draft-storage) on use this flow. Only `int` has drafts on:
everywhere else, editors publish each change directly as described above.

1. In Agent Studio or Channels, choose **Save draft**. The first accepted save
   pins the live base. Later saves replace only the edited section. Sign in as
   the same editor in the same environment to resume from either page. Unsaved typing does not follow you. Every editor of the
   environment can read your saved draft, including its prompts, but only you
   can change, discard, replace or publish it. Your sign-in name is stored with
   the draft, shown to those editors and deleted with the draft. When you publish,
   the revision keeps your name for good. Each change of
   the draft's content restarts its lifetime. Reading it, testing it or asking for
   approval doesn't. After its lifetime the draft is deleted.
2. Check the changed items. Editing a target again updates its entry; saving
   the original value removes it, not its audit history. Confirm **Discard**
   for one item or **Discard whole draft** to undo saved work without changing
   live. Cancel to keep it. If validation prevents a discard on **Releases**,
   the draft card names each affected item and says what to fix. Correct the
   dependent edits before trying again.
3. Save or reload local edits, then choose **Review and publish**. It opens your
   draft on **Releases**. [Ready to publish?](management-frontend.md#ready-to-publish)
   says what is fine, what to look at and what to fix. If live moved on, choose
   mine or live for each conflict and select **Update draft**. Confirm changed voice
   instructions or platform rules. Write a release note if you want one: say why
   you publish, in up to 1,000 characters. Its first line becomes the title in the
   revision list. Then select **Publish**. A note that is too long or contains a
   secret stops the publish and stays in the field. If another tab saved first,
   reload the saved version and reapply only the edits still needed. Do not retry
   an old confirmation.
4. To read the whole draft against live, open **Releases** and select **My
   draft** above the revisions. Select a change to see its lines. **Discard
   this change** and **Discard whole draft** ask first and never change live.
   After the whole draft is gone, the live revision is selected. An item that
   another editor's draft also changes says so.
   Other editors' drafts follow yours, read-only and with their author.
   See [Draft review](management-frontend.md#draft-review).
5. To go back to an earlier revision, select it on **Releases** and choose
   **Load into my draft**. If you already have a draft, confirm that it is
   replaced: it can't be brought back. Then review and publish the draft as
   usual. Loading never changes live. A revision that doesn't pass today's
   validation isn't loaded; the page says why and your draft stays as it is.

```mermaid
flowchart TD
    Save[Save one section] --> Review[Review the combined draft]
    Load[Load an earlier revision] --> Exists{Draft exists?}
    Exists -->|No| Valid{Passes today's validation?}
    Exists -->|Yes| Replace{Replace it?}
    Replace -->|Confirm| Valid
    Replace -->|Cancel| Kept[Nothing changes]
    Valid -->|Yes| Review
    Valid -->|No| Kept
    Review --> Stale{Live base changed?}
    Stale -->|Yes| Update[Choose mine or live for conflicts and update]
    Update -->|Changes remain| Review
    Update -->|No changes| Empty[No outstanding draft]
    Stale -->|No| Check{Ready to publish?}
    Check -->|Problems| Fix[Fix the named items]
    Fix --> Save
    Check -->|Passed or warnings only| Confirm[Confirm changed instructions or rules]
    Confirm --> Note[Write a release note if wanted]
    Note --> Publish[Server checks the draft and the note again]
    Publish -->|Committed| Live[New revision is live and selected]
    Publish -->|Note too long or with a secret| Note
    Publish -->|Draft refused, or draft or live changed| Review
    Publish -->|Result unknown| Recover[Read what is live, never publish again automatically]
```

#### Move a version to another environment

1. Where the version is published, open it on **Releases** and choose **Export**.
2. In the other environment, open **Releases**, choose **Import version** and select the
   file. Nothing is stored yet. The page says where the file is from and lists the changes
   compared with live. Then it lists what is missing or different in this environment, for
   example a voice that isn't offered or a tool that isn't approved here. Addresses and
   sign-ins of tools and the models always come from this environment.
3. Choose **Use as my draft**. If you already have a draft, confirm that it is replaced.
   Test, review and publish it like every draft. The note of the file is suggested as the
   release note.

The published revision then shows its origin, for example "From INT, R28", or "From INT, R28,
changed" if its content differs from that revision.

The page refuses a damaged file, one that is too large or from a newer console, and one
that a publish wouldn't accept here, and says why in one sentence. A file that was changed by
hand gets a warning. If nothing would change, there is nothing to load.

```mermaid
flowchart TD
    Version[Published version] --> Export[Export]
    Export --> Allowed{Editor, no secrets, audit record stored?}
    Allowed -->|No| NoFile[No file, the page says why]
    Allowed -->|Yes| File[File]
    File --> Choose[Import version in another environment]
    Choose --> Check{Valid here?}
    Check -->|Damaged, too large, newer or not publishable| Refused[One sentence says why]
    Check -->|Yes| Result[Changes compared with live, and what is missing or different here]
    Result -->|Nothing would change, or Cancel| Same[Nothing is stored]
    Result -->|Use as my draft| Exists{Draft exists?}
    Exists -->|Yes| Replace{Replace it?}
    Replace -->|Cancel| Result
    Replace -->|Confirm| Again{Same result when checked again?}
    Exists -->|No| Again
    Again -->|No| Retry[Nothing is stored, check again]
    Again -->|Yes| Draft[My draft, live is unchanged]
    Draft --> Publish[Test, review and publish as usual]
    Publish --> Origin[New revision shows its origin]
```

Before an environment other than `int` or other people use this, the points in
[#297](https://github.com/PerfectThymeTech/allegro/issues/297) must be done.

#### Approval of a draft

Where [approval is required](#approval-before-publishing), a second person approves the
draft between the check and the publish:

```mermaid
sequenceDiagram
    actor Owner
    participant Console as Management app
    participant Draft as Draft document
    actor Approver
    Owner->>Console: Request review
    Console->>Draft: Store the request for this version
    Console-->>Approver: Notification to every approver except the owner
    Approver->>Console: Open the draft and decide
    Console->>Console: Check both roles and that it isn't their own draft
    alt Request still open and draft unchanged
        Console->>Draft: Store approval or rejection, with an optional reason
        Console-->>Owner: Notification with the result
    else Someone else decided first, or the draft changed
        Console-->>Approver: Nothing stored, the card shows the current state
    end
    opt Draft changes, also with Update draft
        Console->>Draft: End the request or approval and keep why
    end
    Owner->>Console: Publish
    Console->>Draft: Is exactly this content approved?
    alt Approved
        Console-->>Owner: New revision is live
    else Not approved
        Console-->>Owner: Refused, live stays as it is
    end
```

Only a committed publish consumes the reviewed draft and assigns a revision.
Every editor can read a release note, and it can't be changed or removed later.
A console from before release notes can't read a live revision that has one:
[publish once without a note](runbooks/configuration-updates.md#going-back-to-a-console-without-release-notes)
before you go back. The same is true for a revision with an
[origin](runbooks/configuration-updates.md#going-back-to-a-console-without-origins). An audit delay is not a reason to publish again. Follow the
[recovery procedure](runbooks/configuration-updates.md#personal-draft-recovery).

**Temporarily unavailable. Reload to check saved changes, then try again.**
appears when a save or discard could not be accepted, for
example because the store is briefly unavailable or too many recent actions
still await their audit record. Nothing new was written by a refused action,
but an earlier attempt may have succeeded, so reload first and check the
changed items before you try again. After an update or publish with an unknown
result, the page reads what is live and says so. If your draft was published, it also
says as which revision.

## Published Browser Console

Open **Test** (`/test`) from the sidebar. Entry and reload create no ticket,
microphone or model connection and never resume an old test. The selected editor community and
unsaved draft are not routing authority: every new test refreshes the current publication,
starts its global Welcome/Routing flow and displays the runtime's pinned revision and agent.
Use Text or Speech explicitly. Text shares the configured backend without microphone or Live.

### Test Lab conversation (Console v2)

Today's console uses **Start published test** and **Stop test**. Stop clears
the thread. The following controls belong to the [Test Lab
page](management-frontend.md#test-lab-page) of Console v2, which is on in `int`
since 2026-12-28, for tests of the maintainer with made-up data, and off in every
other environment. The reviews in
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) are still open.
Until they are done, use only made-up content, in `int` or the local test host.
The server requires both editor and tester roles,
or tester alone when `TESTER_ONLY_TESTS` permits it.

- **Composer:** The round mic button comes first, then the message field and the send
  button. The keyboard hints are below. Voice and text messages have different
  tints: yours are on the right (**You**), the agent's on the left (**A**).
- **Text:** Type in the message field and press Enter. Shift+Enter adds a line; in the
  field, Space inserts a space. The first nonblank message (up to 4 KiB in UTF-8) starts
  Text and sends once the session is live. While you wait, a line at the end of the
  conversation shows what is going on: three dots, **Routing → Orders** when another agent
  takes over, and **Orders · Order lookup** while a tool runs. After 3 seconds the seconds
  follow. The line goes away when the answer begins and is not part of the conversation.
- **Voice:** Check **Audio devices** and the recording disclosure, if offered,
  before pressing the mic. The recording choice starts off each time. Permission
  denial leaves Text available. Outside interactive controls, Space invokes
  the available mic action. During Voice, the mic button and the small **Mute microphone**
  both turn your microphone off and on again. A screen reader calls the mic button
  **Mute the microphone** or **Unmute the microphone**, which is what a press does.
  **Mute replies** silences playback without hiding transcripts. The status next to the
  mic says what is going on: **Listening**, **Hearing you** while you speak, **Checking**
  while the agents work on your request, with the seconds after 3 seconds, **Speaking**
  while you hear the voice, and **Muted** while your microphone is off. When you start to
  speak while the voice does, it gets quieter at once. It then stops, or it gets louder again
  after a short sound such as "mm-hm".
- **Expected language:** **Expected language** in the header lists the languages of the
  voices. A voice session that you start with a language uses it like a call that is
  expected in this language: with [its own voice](#voice-and-text-behavior-schema-220) if it has one, and with a
  greeting in this language. **Published language** uses the setting of the revision that
  you test. The choice applies like that of the voice only to your own voice sessions, and
  a voice that you pick yourself counts before the voice of the language. During a voice
  session it can't be changed: end the session first.
- **Voice choice:** **Voice** in the header lists the voices of the catalog. A choice
  applies only to your own voice sessions, until you change it or leave or reload
  the page. It is never saved, and callers keep the published voice. Editors see
  which voice is published; other testers see **Published voice**. To go back, pick
  the published voice again. While the voices can't be read, the page says so and new
  tests use the published voice; your choice applies again when they can. If your voice
  is no longer in the list, the page drops the choice and says so. During a voice session, **Restart** ends the session;
  press the mic to start the next one with the new voice. **Cancel** keeps both.
  The button is disabled while a session starts or stops, and says why.
- **Revision choice:** **Revision**, left of **Voice**, starts on the live revision and
  lists earlier published revisions, newest first, 20 at a time. **Show more** adds the
  next 20. Testers see the number and the date; editors also see the title. Your choice
  applies to your own text and voice tests until you change it or leave or reload the
  page. Callers keep the live revision. An earlier revision must pass today's checks. Only its
  voices and its expected language may be gone from the catalog; the test then falls back as a
  call does. If it doesn't pass, or can't be read, no test starts and the
  page says so; the live revision never
  takes its place. A text test that is refused after its start ends; use **New session**
  to try again. While the list can't be read, the button is disabled and says why. Your
  choice stays, and **Retry** reads the list again. A test uses only tools that both the
  tested and the live revision allow and that aren't blocked. The page names a tool that
  live no longer allows before you start. During a session, **Restart** ends it and starts
  the next one on the new revision; a voice session needs a press of the mic. **Cancel**
  keeps both.
- **My draft:** In a host with drafts, editors who have one also see **My draft** with its
  number of changes; nobody sees another person's. A test uses the draft as last saved. It
  must pass the same checks as a publish. The page says when the draft is behind the live
  revision, when it changes the platform rules, and which tools can't run because only the
  draft allows them; publish the change to try such a tool. If you save the draft during a
  test, the test keeps its copy and the **Session** tab says that the draft has changed.
  See [Test of a draft](architecture.md#test-of-a-draft).
- **Save to dataset:** Editors can turn the session into a test case if
  [datasets](#read-and-change-datasets-console-v2) are set up. The button is off until you have
  said or typed something. The dialog shows your turns, one per line, as they were typed or
  understood. Correct or remove them, enter a name, the scenario and the expected outcome, and
  pick a dataset. **Test Lab saves** is created with the first save. Everyone who can read
  datasets will see the case, so confirm that it contains no real personal data. Only your turns
  and what you enter are saved. The session goes on meanwhile, and the page links to the dataset
  afterwards. If someone else changed the dataset, both changes are kept. If nothing was saved,
  the dialog says why and keeps your text.
  A conversation that went wrong can become a test case too: select it on **Conversations** and
  choose **Turn into test case**. The dialog shows its agents, tools and outcome. Its words weren't
  stored in the record, so write what the caller says yourself.
- **Judge this turn:** Editors can ask the judges about the turn in the **Trace** tab if
  [judges](management-frontend.md#judges) are set up. Those that can block a release and fit the
  turn answer with **Pass**, **Fail**, **Unsure** or a score from 1 to 5, and one sentence. They
  read the conversation up to this turn, but not the results of tools. A judge with an error counts
  as neither passed nor failed; choose **Retry** to ask it again. You can judge 20 turns in a
  session, and each click also counts toward the limit of **Try it**. The results are never stored
  and are gone after a new session or a reload.
- **Make simulated caller:** Editors can turn the session into a
  [simulated caller](management-frontend.md#simulated-callers) that repeats it. The button is off
  until the session has an answer. A model reads up to the last 50 turns and fills in the form for a
  new caller within 30 seconds. Opening the form ends the test; after an error the test goes on, and
  you can try again. Check the form before you choose **Save**, because real names, numbers and
  addresses must not stay in it. Until then nothing is stored. Each click also counts toward the
  limit of **Try it**.
- **New session:** Choose Text or Voice. During a live test, Cancel or Escape
  returns to the same conversation. **End and start new** waits for confirmed
  cleanup, then starts fresh. For Voice, review the choice and press the mic
  again. Typing and shortcuts never switch channels; only **Switch to text** does.
- **Switch to text:** During a call, the button next to the microphone ends the voice, and the same
  agent and version go on by text with everything that was said. The thread stays, with the line
  "Switched to text, same conversation". From the moment you choose it, the words of the call and
  the results of its tools are kept like those of a text conversation and then deleted
  automatically, even if the call then ends by itself. If the switch fails, the call goes on and
  the page says so. If text can't start yet, choose the button again: it goes on with the same
  conversation. If the draft was changed during the call, text can't go on, and the voice has
  already ended by then. After a reload, the conversation is gone from the page. There is no switch
  back to voice. After the first message, **Conversations** shows two entries. The timeline of the
  call ends with **Went on by text**, and the one of the text starts with **Began as a call**.
  **Open the other part** in these lines leads from one to the other, even if the list doesn't show
  it. If that part doesn't exist, because nobody wrote after the switch or its entry has expired,
  the page says that the conversation is no longer available.
- **End:** Capture and playback stop immediately. Only a confirmed normal end
  leaves the bounded thread and final time visible, read-only. Follow any
  failure notice. If cleanup is pending, reload before trying again; a timer
  or a closed socket does not prove the slot is free.

The bar shows elapsed time since admission and the current agent. Editors see the
agent's name there and above each reply; other testers see **Agent**. **Trace** shows
where the time of the last turn went, step by step, with the time and model steps it
used and their limits. For voice it also splits the time to first audio.
To see an earlier turn, choose **Show trace** below its message. The turn stays
selected while the test goes on, until you choose **Show last turn**.

Two buttons below the trace repeat the caller's turns, so you don't type them again. The page
then shows each turn once, with both answers next to each other.

- **Compare with…** replays the turns on another version that you may test, such as your draft.
- **Replay as text** appears after a voice session and replays it on the same version. It sends
  the words as they were understood. After a test of your draft it is off if the draft has
  changed or is gone since; **Compare with…** offers the draft as it is saved now.

Both are off during a voice session and while an answer is on its way. The question before the
start names the number of turns and the version. **Start replay** then runs one normal text
test: it needs your test slot and is stored like any other, visible only to you. This also
stores the caller's words of a voice session, which Test Lab otherwise doesn't keep.

A replay sends the first 20 turns, one after the other. A turn that fails or is longer than
4 KiB says so, and the next one follows. A turn with another agent or other tools is marked in
words; a different text isn't. If the steps of a turn are incomplete, only the answers are
compared. **Stop** ends the replay and keeps the finished turns. The runtime still finishes
the turn it was answering, so your test slot can stay busy for up to 30 seconds.

**Back to session** returns to the session as it was. An open text session goes on; if it has
ended meanwhile, it is read-only and says why. Until then **New session**, **Revision** and
**Voice** are off. The comparison is never saved: it is gone after a reload.

**Session** shows the revision, conversation, entry agent, voice,
idle timeout and retention of the test. Before a test starts, it shows what the
next one will use. Copy the revision and conversation ids for a bug report.
If copying is refused, select the id and copy it. The facts stay after the test
ends. A voice picked for the test is marked **test only**. Testers without the
editor role see “Agent”, “Published voice” and no idle timeout.
Starting fresh, leaving, hiding the page or losing access clears the local
view. This does not change owner-only Text history (1 day after the last turn,
set by `text_history_ttl` in Terraform) or session-only Voice transcripts. Waveforms use temporary levels, not
saved audio.

### Optional test recording

Test Lab in `int` offers recording since 2026-12-29, for one person and with made-up data. The first
recording is the [check of the rights](runbooks/recordings.md#before-enabling-capture).
All other environments are unbound. Speech works without a recording notice or switch.
[#267](https://github.com/PerfectThymeTech/allegro/issues/267)
tracks separate activation; it does not replace each tester's choice.

In **Speech**, when available, the line above Start and mute says:

> Turn on Record this session to keep this voice session for playback. Only you can play it.
> It is deleted 30 days after recording.

**Record this session** starts off. Choose before Start asks for the microphone. The switch
locks during startup and the call. “Recording is on” in Test Lab, or “This session is
recorded.” on the earlier Test page, means the backend accepted the request at start, not
that storage succeeded. Otherwise the line says “This session is not recorded.” Permission failure, stopping, disconnecting or changing modes clears the
choice. Reloads and other tabs never inherit it. If availability cannot be verified, the
control stays hidden and you can still make an unrecorded call. The Test Lab page
offers the same choice and activates nothing. Browser tests simulate it.

Voice calls of simulated callers have [their own choice](management-frontend.md#simulated-callers),
**Record the calls**. It also starts off each time, and it needs the same storage and activation.

After the call, open the **Session** tab in Test Lab to listen to the recording. The tab
shows a player, the length and the day of deletion, usually within seconds. If there is
nothing after a minute, it says that the recording couldn't be found and may still show up
after a reload. It also says if a recording is incomplete or couldn't be stored. Under
**Earlier recordings** are your last ten from this browser, also if recording has been
switched off since. Another browser or another tester doesn't see them. **Delete** removes
a recording for good after a question. If the server can't find the recording, the page says so
instead of confirming the deletion.

The central voice backend, not the browser, enforces availability for **all** authorized test
clients. Terraform's `app_environment.recordings` binds `account_name` and `enabled` (default
false). Only `int` may set `enabled: true`. The binding supplies `CALLER_RECORDING_ACCOUNT`
and `CALLER_RECORDING_ENVIRONMENT` to both apps and `CALLER_TEST_RECORDING_ENABLED` only to
the runtime. Absence disables recording. These are deployment settings, not editable agent
settings. Keep the binding with `enabled: false` to stop new capture without losing playback,
deletion or expiry. Never enable production, customer or telephony recording.

**Mute input** leaves silence in the caller track. **Mute output** does not remove sent
assistant audio. Playback is streamed through the [management API](conversation-endpoints.md#test-recordings-v1);
there is no file download. Simulated and quality runs have [different access rules](security.md#test-voice-recordings).
Saving to a dataset is separate work (#158): require playback authorization and destination
permission, and disclose the dataset's access and retention at save time. A copy cannot
change the original recording's permissions or 30-day deadline.

### Speech device and buffer behavior

Speech requests microphone access and resumes a native AudioContext only from Start. Permission
is acquired before the ticket POST; denied or unanswered permission creates no runtime session.
The browser requests and verifies 24 kHz, uses native browser conversion into mono PCM16LE and
does not record a container or run a custom resampler. Unsupported context rates or playback
fail visibly. Device controls use feature detection; absent output-selection support means
system-default routing, not a claim that the UI has selected physical headset hardware.

Input credits cover every reserved/unacknowledged frame within 250ms/12000 PCM bytes; playback
is at most 500ms/24000 PCM bytes, with acknowledgements only after worklet consumption. Frames
carry the actual generation and sequence. **Mute input** stops capture in the browser
immediately and sends no message to the runtime. Audio recorded before the press that is still
waiting to be sent leaves in order; audio recorded after it is never sent. If the waiting audio
has not left after 2 seconds, the test ends as unavailable. **Mute output** sets the playback volume
to zero in the browser only; the voice assistant keeps speaking and its transcript is still
shown. There is no Interrupt button: the caller interrupts the voice assistant by speaking. An
agent change updates the agent in the metadata and adds no conversation row. Stop clears local
audio, media tracks and volatile messages without waiting for a round trip. Navigation, hidden
documents, device loss and socket failure also fence locally. None proves an external action
succeeded or a provider closed.

Capture grants and worklet flush acknowledgements carry a bounded local capture identity.
Mute input and unmute invalidate older grants and capture not yet queued; fresh grants wait
for the matching flush acknowledgement. These local identifiers never replace the runtime's
wire generation or create credit. Socket callbacks are bound to their actual socket/epoch,
so a delayed close/error from a completed test cannot stop a later explicit start. The current
stopping socket can still deliver its confirmed cleanup outcome. Post-ready AudioContext
suspension, interruption or closure stops owned media and reports playback unavailable;
teardown detaches its listener so late old-context events cannot affect a later test.

The browser keeps permits and content out of URLs, browser storage and Reflex state. The
server-backed console holds a closed metadata DTO only; replies/transcript fragments remain
bounded volatile browser data. Input is at most 4 KiB, reply at most 64 KiB, JSON at most 8 KiB
and at most 64 controls may queue. Overflow terminates rather than accumulating a recording.
Reply limits are independent from the 256-KiB aggregate display context; speech transcript
content remains within 64 KiB. At most 128 rows and two active reply counters bound structural
overhead. Adjacent same-speaker fragments may share a display row but never become proof of
a completed ASR turn. Unfinished owned relay disposal also counts toward its five-resource cap.

### Explicit Test Composition

The existing authorized factory remains the entry point:

```python
from management_app.composition import ManagementRequest
from management_app.management_app import create_managed_app

request = ManagementRequest.model_validate(reviewed_request_document)
managed = await create_managed_app(
    settings,
    request=request,
    resources=existing_resources_factory,
    authority=independent_management_authority,
)
```

The operator supplies all named objects; this snippet discovers no resource or credential.
The reviewed request's optional `tests` object must bind `runtime_endpoint`, distinct workload
`runtime_audience`, fixed permit `issuer`/`permit_audience`, distinct `test_role`, permission/
signing/runtime review references, `capacity=5`, `retention_seconds=300` and a declared finite
clock-coherence tolerance from zero through one second. The resource factory must return the
matching `ManagementTestResources` with explicit RSA private key, bounded public-key allowlist,
key ID and asynchronous workload credential. A backward step of the system clock within that
tolerance neither refuses nor ends a test: both applications hold the time of their tests until
the clock has caught up. This makes no ticket, admission or other limit longer. The text relay
checks its 600-second elapsed-time limit before forwarding a turn or reply, even if UTC has not
caught up. A larger step, or any step back of the clock that measures elapsed time, is still
refused and logged as [`test.clock.refused`](runbooks/monitoring.md#diagnostic-events). Missing
or unexpected test ports reject before bootstrap; ordinary manager permission alone does not
grant test permission. Keep the private key in the approved credential boundary, never the
document or browser.

The runtime separately requires its already-initialized owned authority, reviewed Foundry text
and GPT-Live deployments/region/quota/retention, workload verifier and the corresponding public
permit keys. Management owns one signed ten-second POST-to-ready boundary; the 30-second permit
does not extend it. Cookie, exact Origin, CSRF, current manager/test roles and single-use permit
binding are checked independently of Reflex Socket.IO. The WSS relay owns no policy executor.

Only one test may occupy a verified tenant/actor across tabs, cookies, devices and modes; five
occupied slots include uncertain cleanup. A failed or pending cleanup is not permission to
restart. Complete restart requires resource-specific trusted settlement/disposal evidence and,
for attempted speech, the authenticated exact Live closure receipt. Do not clear the authority,
replay work, adopt an old socket or infer release from a lease, timeout, cancellation or TCP close.

Optional test alerts can bind an already reviewed observer through the runtime factory's
`create_app(..., test_alert_sink=...)` argument and the management resource factory's
`ManagementResources.test_alert_sink`. Both default to `None`, discover no endpoint or
credential and receive only detached allowlisted alert metadata. The synchronous callback
must be a bounded, nonblocking enqueue operation, never blocking I/O or an async callback.
Its provider owns the queue, delivery worker and cleanup; management resources already expose
their lifecycle `close` port. Queue-full/sink exceptions are contained without retries or raw
details, so local event emission is not a delivery acknowledgement. Existing actual-sink
approval, recipient acknowledgement and recovery evidence remain required under T113.

Actual Foundry/device/endurance acceptance remains separately authorized T062/T086/T087.
The local two-app synthetic fixture uses generated test trust and controlled providers, not
real inference, hardware routing, audible cutoff, residency or available subscription quota.

## Restart and Acceptance

The feature-001 profile/evidence references below are historical and remain unexecuted where
stated. They do not qualify feature 002, authorize a cloud call or waive its PR exclusions.
Feature-002 source-specific results are recorded in its
[implementation tasks](../specs/002-multimodal-agent-management/tasks.md); actual Foundry,
physical-browser/headset and full-duration endurance checks require separate authorization.

Feature-002 foundation checkpoint on 2026-10-30: the full runtime suite passed 590 tests;
management passed 478 non-browser tests, with 29 browser tests still pending their compiled
story gates. Both applications passed full Ruff and strict mypy (34 runtime/32 management
source modules). All 33 maintained documents validated and all 31 Mermaid diagrams actually
rendered with pinned CLI 12.0.0 and prepared sandboxed Chromium. The secret/public-origin and
whitespace guards passed. Runtime recovery's initial offline-build failures passed when rerun
through the existing prepared CI environment; no test assertions or budgets were weakened.
This checkpoint is local Windows evidence, not native Linux/remote CI, a graph/browser-console
journey, Cosmos durability, Foundry/device behavior, endurance or alert-delivery qualification.

The local repository is volatile. A reconstructed SDK-double repository proves adapter
behavior only, not actual process restart/Cosmos durability. Live composition requires a
management-owned `/organizationId` container, one `default` partition, Strong account
consistency, reviewed workload identity/private networking and separately authorized data
access. It is not created by startup, and outages cannot fall back to a local substitute.

The declared `us2-real-cosmos-v1` profile is opt-in, not executed: T099 environment evidence,
T112/T117 release prerequisites and T118 activation are mandatory. It requires dedicated empty
non-production targets and synthetic data; no automatic provisioning or cleanup is authorized.
It must prove management/runtime restart and zero activation of rejected/partial revisions
through the authenticated management API. Missing evidence means blocked, never passed.

The local evidence matrix distinguishes SC-006/SC-009/SC-018 from pending SC-012; SC-008's
participant study is deferred, not passed. Native Linux, remote CI, refreshed images, actual
Cosmos/live services, the pending tooling advisory and foundation/release gates remain open.
