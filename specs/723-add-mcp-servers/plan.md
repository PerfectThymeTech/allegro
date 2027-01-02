# Implementation Plan: Add MCP servers and their tools in the console

**Branch**: `copilot/feature-console-v2-add-mcp-servers` | **Date**: 2027-01-02 | **Spec**: [#723](spec.md)

## Summary

An editor's decision becomes a second source of permission, next to the list in the program. It is
stored in the version itself: the address of the server and, for each allowed tool, what the editor saw.
Everything that decides about a call today stays and reads this second source too. The gateway that
exists makes every connection, also for the list of tools and for **Try it**.

Rationale: The gateway, the blocks, the draft, publishing and the Tools tab already work on servers and tools in the version. So the smallest safe change is to let the version carry what the program's list carried, and to compare it with the server before each call. A separate store for servers would need its own rights, history and rollback. A direct connection from the runtime would be a second way to call a tool.

Checks: Each part starts with a failing test, listed in quickstart.md. The tests cover the address rules, each kind of problem, changed tools, blocks, the setting, roles, who allowed a tool, cut results and old versions. The quick check runs after each task, the browser test covers the dialog by keyboard, and Project checks passes at the end.

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, access, security, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python 3.15 in `code/management` (Reflex and FastAPI) and `code/backend` (FastAPI), on Azure Container
Apps, with the MCP SDK that the console already uses. pytest, Playwright and the linters of
`ci.py check`. No new dependency, service, store, container or permission in Azure.

## How we make sure that an address is public

Only the console's server connects to MCP servers, and only through one class, `PinnedTransport`. The
calls of agents use it today. **(new)** The list of tools and **Try it** use it too. The runtime never
connects to an MCP server. It asks the console's gateway, at one fixed address.

Some of this works today, and some is new in this plan. New parts are marked **(new)**.

**1. When an editor enters an address.** It must start with `https://` and use the normal port. An
address with a user name, a password, or anything after `?` or `#` is refused. So is a name without a dot,
or one that ends in `.localhost`, `.local` or `.internal`. No connection is made for a refused address.
The same check runs for each call.

**(new)** The check also runs when the draft is saved and when it is published. The host must be a name in
small letters without accents, without a port and without a dot at the end. A number instead of a name is
refused, in every notation. The lookup and the certificate check use exactly this spelling (`raw_host`). So
each host has only one spelling. `?`, `#` and the path parts `.` and `..` are refused, even if nothing
follows. Another path or another name counts as another server, and a block doesn't cover it.

**2. At the moment of each connection.** One call consists of several web requests. For **each** of them
the console does this, in this order:

1. It looks up the name again.
2. It checks **all** numeric addresses it gets. If one of them isn't public, it stops.
3. It connects to the first of exactly these checked addresses, not to the name. So the answer can't
   change between the check and the connection.
4. The server must still prove with its certificate that it has the name the editor entered.

**3. Redirects.** The console follows none. Each request must also go to exactly the address that the
editor allowed, so a server can't send the console to another path either.

**4. A name that later points to an inner address.** An earlier check never counts. The next request
looks the name up again and is refused, also in the middle of a call. Connections aren't kept between
calls.

**5. One refusal ends the call (new).** The MCP library also sends requests in the background and ignores
their errors. Today such a request is refused, but the call can still report success. With this plan,
`PinnedTransport` remembers the first refusal, blocks every later request of this call, and the call
fails. A refusal is our own: a wrong address, an address that isn't public, a redirect, a compressed answer
or a broken limit, also while an answer is read. An error status of the server isn't one. Microsoft Learn,
for example, answers two background requests with the normal status 405.

**What counts as public.** Today the code relies on one test of Python, `is_global`. That test lets a few
inner or special addresses through. One new function, `public_address`, replaces it in both places:

| Address | Today | With this plan |
| --- | --- | --- |
| Private and local ones, and the metadata service `169.254.169.254` | refused | refused |
| `168.63.129.16`, an inner address of the Azure platform | **allowed** | refused |
| Addresses for groups (multicast), such as `224.0.0.1` | **allowed** | refused |
| Special ranges without normal servers: `192.0.0.0/24`, `192.31.196.0/24`, `192.52.193.0/24`, `192.88.99.0/24`, `192.175.48.0/24` | **allowed**, the first in part | refused |
| IPv6 forms that hide an IPv4 address, such as `64:ff9b::a00:1` for `10.0.0.1` | **some allowed** | refused |
| All other public IPv6 addresses | allowed | refused |
| Public IPv4 addresses | allowed | allowed |

**(new)** The console looks up and uses only IPv4. This closes all hidden forms at once instead of one by one. A
server that has only an IPv6 address can't be added. Nobody loses a server by this, because the list in
the program is empty in every live environment.

Our own network must not use a public range, because the check would take its addresses for public ones.
`int` uses `10.60.0.0/22`. **(new)** Terraform refuses a public range for a network that it creates, and
`docs/azure.md` says the same for a network that exists already.

**What else limits a connection.**

- It carries no cookie and uses no proxy. **(new)** A server with an address can't have a stored key:
  this is refused when saving, when publishing and for each call.
- It ends after 10 seconds, all its requests together. Only the lookup of a name can go on a little longer
  in the background. Its result is then thrown away.
- **(new)** One answer may have at most 512 KiB. Today the limit is 64 KiB, but one page of Microsoft Learn
  has 252 KB. One call may have at most 32 requests and 1 MiB together. A real session with Microsoft Learn
  (list, one search, two pages) needed 9 requests and 267 KB.
- **(new)** The console asks for uncompressed answers and refuses compressed ones before it unpacks them,
  so that a small answer can't grow. Without the header `Content-Encoding`, or with `identity`, an answer
  counts as uncompressed.
- **(new)** At most four lists or tries run at the same time.

**What this doesn't do.** An editor can make the console contact any public address. The owner of that
server sees the console's public address and the inputs. Nobody can know what a public server does
behind its own address. A key inside the path of an address can't be recognized for sure, so the page asks
for an address without one. There is no outbound firewall behind this check.

An independent agent reviewed this section twice on 2 January 2027. Its corrections are included. The
results are in [research.md](research.md), *Independent review of the address protection*.

## Design

**What is stored** ([contract](contracts/configuration.md), [data model](data-model.md)). A server from
the console has an `address` and no credential. Each allowed tool has `allowed`: description, marks, who
and when. Its inputs are already stored as `inputSchema`. The identifiers of server and tool are
calculated from the address and the tool's name. So the same address can't be added twice, and a block
still works if an editor removes a server and adds it again.

**Who decides about a call.** `ApprovedCapabilities.including(graph)` returns the program's list plus the
console's servers of a version. The functions that ask this list today stay the same: the decision about a
call, the check of a draft, and the Tools tab.

Diagram: what decides about a tool call, with the new parts marked as NEW.

```mermaid
flowchart TD
  Call[Agent calls a tool] --> Blocked{Blocked?}
  Blocked -->|Yes| Refused[Call refused]
  Blocked -->|No| Versions{Allowed by the version of the conversation and by the published one?}
  Versions -->|No| Refused
  Versions -->|Yes| Source{Where does the permission come from?}
  Source -->|List in the program| Input{Input valid?}
  Source -->|NEW: an editor allowed it| Setting{NEW: setting on?}
  Setting -->|No| Refused
  Setting -->|Yes| Input
  Input -->|No| Refused
  Input -->|Yes| Address{Address public at this connection?}
  Address -->|No| Refused
  Address -->|Yes| Same{NEW: tool on the server still as allowed?}
  Same -->|No: Changed| Refused
  Same -->|Yes| Runs[Tool runs, result is checked and cut]
```

Diagram index: two diagrams in `docs/runbooks/capabilities.md` (what decides about a call, and the sequence of a call) and the one for published configuration in `docs/architecture.md` change with the implementation. The docs check covers them.

**List and Try it.** `CapabilityGateway` gets two more methods next to `execute`. Both use the same
transport, time limit and check of a result. What differs is who allows the call: the editor's role and
the setting, not a published version. **Try it** also reads the blocks. Agents can't reach these methods.
Two requests in the console's API lead to them, for editors only ([contract](contracts/mcp-servers-api.md)).

**A call.** After connecting, the gateway already asks the server for its list of tools. It now compares
the description, the inputs and the marks with what the editor allowed. If something differs, the tool is
gone, or the server marks it as changing data, the call is refused before it reaches the tool.

**A result.** The result of such a tool becomes one text: JSON stays JSON text, and several texts are
joined. It is cut at 16,000 characters, or at 48 KiB for scripts that need more bytes, and a note says so.
An error that the tool reports gets a note too. The check for secrets stays as it is.

**In the runtime.** An agent gets the tool's name, its allowed description and its inputs. Today it gets
only a code and no inputs. The description and each result start with a fixed sentence: this is text from
outside and never an instruction. If such a call is refused, the agent is told and can say that it can't
look this up. Today the whole turn fails. The server's own instructions are never read.

**Who allowed a tool, and when.** The console's server writes both when the draft is saved. It keeps them
for tools that are the same in the draft or its base, and never takes them from the browser.

**Setting off.** The button is missing, and lists, tries and calls are refused. A draft may keep servers
and tools that are the same in its base or its saved state, so that other changes can still be published
(Q5).

**Limits for one tool.** The description has at most 4,096 characters. The inputs are a valid JSON schema
of at most 16 KiB. A tool beyond that is listed but can't be chosen, and the page says why.

## The dialog

Flow: The editor opens **Manage tools and connections**, chooses **Add MCP server**, enters name and address, and chooses **Connect**. The tools appear below. The editor opens rows, tries tools, selects them, confirms that they only read, and saves. The server is then in the list, and its tools can be given to agents in the Tools tab. For **Changed**, the editor opens the row, sees what was allowed and what the server offers now, and chooses **Allow again**.

Layout: One column in the dialog that exists. At the top is the list of servers with name, host, number of allowed tools and state, then the button. The three steps open below it as sections with headings, each one visible when the one before is complete. The row of a tool has a check box, its name, its mark, and a button that opens description, inputs and **Try it**. At 320 px the parts of a row stack.

Reading order: Title, list of servers, **Add MCP server**, *Address*, *Tools*, *Save*. Inside a row: check box, name, mark, details, inputs, **Try it**, result with its duration. The sentence about where inputs go comes before the **Save** button.

Accessible use: Every control is one that the console already has, with a visible label and focus. A new step moves the focus to its heading. Progress and results are announced politely, and problems as alerts next to the field or button they belong to. A tool that can't be chosen has a disabled check box that is linked to its reason. States are words, not only colours.

## Size: new lines of product code

Paths without a folder in front start at `code/management/management_app/`, those of the runtime at
`code/backend/src/caller_runtime/`, and the Terraform files are in `code/infra/terraform/`, without a folder
named in `app_environment/`. Tests, documents and the generated schema file aren't counted.

| File | New lines | For |
| --- | ---: | --- |
| **Console: rules and calls** | **362** | |
| `models/capabilities.py` | 70 | the allowed tool, the address, and what a server from the console permits |
| `models/configuration.py` | 10 | version 2.7.0 of the contract |
| `services/capability_policy.py` | 55 | what a public address is, one spelling; server and allowed tool in the decision about a call |
| `services/capability_gateway.py` | 40 | list and **Try it** in the gateway that exists |
| `adapters/public_tools.py` | 35 | the address check at each connection, no compression, limits for a call, one refusal ends the call |
| `adapters/mcp.py` | 85 | list, comparison, one text as result, a reason for each problem |
| `services/configuration_validation.py` | 30 | the same rules for a draft and a version |
| `services/configuration_publication.py` | 12 | write 2.7.0; what the runtime gets |
| `services/drafts.py` and `api/configuration.py` | 25 | who allowed a tool, and when |
| **Console: pages** | **504** | |
| `api/mcp_servers.py` (new) | 75 | two requests: list the tools, try a tool |
| `state/mcp_servers.py` (new) | 165 | the three steps, the list of servers, the comparison |
| `pages/studio_inspector/mcp_servers.py` (new) | 170 | the part of the page |
| `pages/studio_inspector/manage_tools.py` and `pages/tools.py` | 12 | button and list in the dialog |
| `state/agent_tools.py` and `state/editor_draft.py` | 45 | **Changed** in the Tools tab; save into the draft |
| `services/agent_tools.py` | 25 | the states |
| `services/issue_wording.py` and `services/revision_changes.py` | 12 | words for problems and changes |
| **Setting and network** | **29** | |
| `settings.py`, `live.py` and `composition.py` | 20 | the setting and the wiring |
| `container_apps.tf` and `variables.tf` | 5 | the setting, off by default |
| `bootstrap/variables.tf` | 4 | no public range for our own network |
| **Runtime** | **35** | |
| `domain/configuration.py` and `domain/visibility.py` | 5 | accept 2.7.0 and the description |
| `services/conversation.py` | 30 | description and inputs of the tool, marked results, a refused call |
| **Together** | **930** | |

These are estimates. Without the independent review it would be 896 lines. Its corrections add 34, and they
aren't the place to save. To stay below 900, one of these parts could be left out, in this order:

1. The comparison side by side (about 35 lines). **Changed** would show only what the server offers now.
2. **Not reachable** in the list of servers (about 20 lines). The reason would appear only when a tool is
   opened.
3. **Try it** for saved tools (about 15 lines). Before saving, it would stay.

The issue asks for each of them, so we would ask before leaving one out.

## Constitution Check

Checked before and after the design, without a violation.

- **I, IV, VIII**: no new service or resource. The setting comes from Terraform.
- **II, threats**: a private address behind a public name (section above). A tool that changes later
  (comparison before each call). Instructions hidden in texts (marked as data, and these tools only
  read). A tool that wrongly says it only reads (the editor confirms, and the console can't prove it).
  Words of a caller that go to an outside server (only as inputs, a sentence on the page, no contents in
  logs). A forged record of who allowed a tool (written by the server). **Due before the approval**: the
  independent review of the address protection (done, its corrections are in this plan). **Due before `int`**: the independent review of the built
  rule (FR-021).
- **III**: runbook, guide, architecture and contract change in the same pull request.
- **V, XVI**: models, gateway and dialog that exist; one new part of a page, one state, one small API.
- **VI, failures and costs**: each attempt ends after 10 seconds, and the calls of agents aren't repeated.
  If a server is down, a turn that needs its tool fails as today, and other turns aren't affected. No new
  resource costs money. Each result adds at most about 4,000 tokens to a request.
- **VII**: the trace, metrics and error codes that exist cover the new calls, without contents.
- **IX**: every part starts with a failing test.
- **X, XI, XIII, XIV**: a person approves before any code, separate agents review, and a person merges.
- **XV**: no new dependency or credential.
- **XVII**: keyboard, focus and announcements are tested in the browser.
- **XVIII**: agents get new descriptions and results. A recorded check in Test Lab of `int` (SC-002) is
  due before a release beyond `int`.

## Impact and rollout

Impact: Editors get more power, because they decide which public servers an agent may ask. Callers get answers from outside sources, and their words can reach these sources as inputs. Versions without such a server don't change. A running conversation keeps its version: if a tool is allowed again meanwhile, its calls of this tool are refused until it ends.

Rollout: The merge turns nothing on. Runtime and console are deployed first, with the setting off, so the runtime accepts 2.7.0 before an editor can write it. A separate pull request turns the setting on in `int`, only after the independent review of the built rule and with the new reviewed fingerprint. Other environments stay off.

Success and failure checks: In `int`, an editor adds the Microsoft Learn server and allows `microsoft_docs_search`, and an agent answers by text and by voice with the call in the trace (SC-001, SC-002). It is a failure if a call reaches a tool that is changed, blocked or unpublished, if an inner address is contacted, if contents appear in a log, or if an old version doesn't load.

Recovery: Turn the setting off, and every call and every list stops while versions stay usable. For one server or tool, a manager sets a block, which works at once. Or an editor publishes an earlier version. An older release of the runtime can't read 2.7.0, so before a rollback of the software an editor publishes a version without such servers. Nothing is deleted.

## Project Structure

```text
specs/723-add-mcp-servers/     # spec, plan, research, data-model, quickstart, contracts, tasks, gates
code/contracts/                # configuration.schema.json (generated), README.md
code/management/               # the files of the table, tests/unit, tests/contract, tests/browser
code/backend/                  # the files of the table, tests/unit, tests/contract
code/infra/terraform/          # app_environment: the setting; bootstrap: no public range
docs/                          # runbooks/capabilities.md, configuration-guide.md, architecture.md,
                               # conversation-endpoints.md, azure.md
```

**Structure Decision**: the layout that exists, with three new files, all in `code/management`.
