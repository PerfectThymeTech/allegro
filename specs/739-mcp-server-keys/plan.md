# Implementation Plan: MCP servers with a key or a sign-in

**Branch**: `copilot/add-key-or-sign-in-mcp-servers` | **Date**: 2027-01-02 | **Spec**: [#739](spec.md)

## Summary

A version says only **how** a server signs in. The key itself is in a second Key Vault, one secret for
each server and environment, together with the address it was entered for. The gateway reads it for each
call, compares the address, and adds it on the one way to a server that exists. Editors get three requests:
enter, delete and list. None of them returns a key.

Rationale: The gateway from #723 already makes every connection to a server, checks its address and refuses redirects. Adding the key there keeps it away from the agent, the runtime and the page without a second way out. Key Vault already protects the platform's secrets, so no new kind of store is needed. Reading the key for each call, without a cache, makes replacing and deleting work at once.

Checks: Each part starts with a failing test, named in quickstart.md. Marked keys are searched for in versions, files, logs, records, traces, pages and answers. Further tests cover other addresses, redirects, roles, a failing vault or audit, and Terraform with and without the setting. The quick check runs after each task, a browser test covers the dialog by keyboard, and Project checks passes at the end.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security, privacy, breaking, destructive", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Technical Context

Python 3.15 in `code/management` (Reflex and FastAPI) and `code/backend` (FastAPI), on Azure Container Apps.
Terraform 1.17.2 with azurerm 5.15.0. Tests with pytest, Playwright and `terraform test`; linters through
`ci.py check`. One new dependency: `azure-keyvault-secrets` 4.12.0, Azure's library for Key Vault. The
advisory database lists no vulnerability for it on 2 January 2027. `azure-identity` is there already.

The console runs as exactly one replica, so sign-ins that are kept in memory need no shared store.

## How a key is protected

**1. Entering.** The page sends the key once to the console's server. It isn't assigned to a field of the page's
state, and the field is emptied. The server checks the role, the kind, the header name and the form of the key,
writes the audit record, and stores the key. A problem is a fixed code that never repeats what was entered.
The request holds the key in a type that hides itself when it is printed.

**2. Storing.** The secret's name is calculated from the address and the kind: `mcp-<32 characters>-key` or
`-client`. Its value is a small JSON text with the **address of the server**, the header or the details of the
sign-in service, the key, the name of the server, who entered it and when. It has no tags, because people with the
Azure role *Reader* can probably see them (not tested). For a list, the gateway's application reads the value and passes on only the name
of the server, who and when.

**3. Using.** For each call, the existing checks run first: published version, blocks, tool, inputs. Only then the
gateway calculates the names of both kinds from the address it is about to call, reads both secrets at the same time,
and compares the address inside them. If it differs, there is no key. Only the kind that the version names is sent;
the other one is read for the check in step 5. The name in a version is never used for reading. It only has to be
equal to the calculated one. If the version of the conversation and the live version differ in `signIn`, the call is
refused.

**4. Sending.** The key goes into one header of the client that `PinnedTransport` limits to this one address. The
address is public and looked up again for each request, TLS checks the certificate, and no redirect is followed.
The connection to the sign-in service uses a second client of the same kind, limited to the sign-in address from
the same secret. The client secret goes only there, and only the short-lived access goes to the server.

**5. Coming back.** Before a result becomes one text and is cut, and before a list of tools is passed on, the gateway
looks through every decoded text and number in it: names, descriptions, the names and values of inputs, and nested
values. It looks again through the finished text right before the cut, because blanks replace control characters there.
It looks for the key, the client secret, the access, and the text that HTTP Basic makes of ID and secret. If it finds one,
it refuses the whole answer. This also counts for a server that is used without a sign-in now but has a key here.
Errors of a server are never passed on, as today.

**6. Replacing and deleting.** One lock makes sure that only one change of a key runs at a time. After a replacement,
every older version is disabled. For a deletion, every version is disabled and then the secret is deleted. Key Vault
keeps it for 30 days for an administrator. If a new key is entered in this time, the name is recovered, every version
in it is disabled again, and only then the new key is written. So no old key becomes active again, also if two releases
of the console overlap during a deployment. **Cancel** compares the version inside the lock.

**7. Logs.** The library behind the MCP client, `httpx2`, logs each answer together with the server's own words in the
status line. A server could write its key into the console's log that way. `httpx2` and `httpcore2` are limited to
warnings, like the other libraries. If the page framework fails to handle an event, it logs it with its values. A filter
for this one logger removes them. The limits and the filter start with the setting, so nothing changes while it is off.
No event handler passes the form on to another event.

**8. Who can read the vault.** Nobody gets a right to it except the identity of the console. But these can get at the
keys as well: code that runs in the console's process; whoever may deploy the console or run commands in it, which
includes the identity that runs Terraform; whoever inherits a right to Key Vault data from a higher level; and whoever
may assign roles there. Every read of a secret goes into the vault's log in the existing workspace, with the identity
and the name of the secret, never with its value. The console itself reads often, so the runbook has a query that shows
only reads by any other identity. Before the activation in `int` we check that nobody has an inherited
right, and that the identity of a preview place can't use the identity of the console.

**What this doesn't do.** A server that gets a key can do with it what it wants, for example return it in another
spelling. The check finds only the key as it was entered. After a key was deleted or replaced, the old one is
no longer compared. So it has to be made invalid in the customer's system as well.

## Design

**Version** ([contract](contracts/configuration.md), [data model](data-model.md)). A server from the console can
have `signIn` with `kind` and `keyName`. Only a version with such a server gets the schema version 2.8.0. The
runtime gets neither field.

**Setting.** `CALLER_TOOL_KEYS_URI` has the address of the vault. Without it there is no client for the vault, the
three requests answer "off", and a call that needs a key is refused. Servers without a sign-in don't notice it. The
setting needs the one from #723. With the setting, every call to a server from the console needs the vault, also
without a sign-in, because of the check in step 5.

**Header names.** `Authorization` is preset, and its value starts with the scheme `Bearer`. Another name has only
letters, digits and hyphens, at most 64 characters. Refused are Host, Cookie, Connection, Keep-Alive, TE, Trailer,
Upgrade, Expect, Transfer-Encoding, Range, Via, Forwarded, User-Agent, Origin, Referer, Last-Event-ID, and
everything that starts with `Content-`, `Accept`, `Proxy-`, `Sec-`, `If-`, `X-Forwarded-` or `Mcp-`.

**Form of a key.** 8 to 4,096 visible ASCII characters, blanks only inside. The shortest length is there because a
shorter key would be found by chance in ordinary answers (*Coming back*). A key that is also in the name, the address
or a detail of the sign-in is refused.

**No silent replacement.** If a server already has a key here, entering another one answers "exists". The page then
offers to use the existing key or to replace it. So nobody replaces a live key while adding a server again.

**Client credentials.** The gateway asks the sign-in service with the client ID and secret in the `Authorization`
header (HTTP Basic, which RFC 6749 requires services to support for client passwords), and with the scope if there
is one. ID and secret are encoded as section 2.3.1 says, so a colon in the client ID changes nothing. The scope is
encoded as a form field, so an `&` in it adds no other field. Only the type `Bearer` is
accepted, with at most 8,192 visible ASCII characters without blanks, and a whole number of seconds above zero as
its end, which counts for at most one hour. The access stays in memory, belongs to one version of the secret, and is renewed 60 seconds
before it ends. Without a stated end it is used for one call only. If the server refuses an access, it is thrown away.

**Time.** Reading the key, signing in and the call share the 10 seconds of a call. Reading gets at most two of them and no
second try. A change by an editor may take up to 30 seconds, because Key Vault needs time to recover a deleted name.
The requests that change a key therefore have their own limits: the request ends after 35 seconds instead of 15, and the
page waits 40 instead of 20. A change that has started goes on up to its 30 seconds even if the page is closed or stops waiting, so
that the older version is disabled and the second audit record is written. If the 30 seconds run out, the page reads the
list again and shows the real state, and the next change disables every older version that is still enabled.

**Audit.** A first record says who starts to enter, replace or delete the key of which server, and which details change,
such as `token_address`, never their values. If it can't be written, nothing changes. A second record has the result. If
that one fails, the change stays, and an event reports it. The first record already names the change.

**Publishing.** The check of the release card and the dialog **Publish changes?** name each server whose key is
missing here. A check box confirms it. This is a rule of the page: a version without a key is harmless, because
every call is refused. If the vault can't be asked, the page says so and asks for the same confirmation.

Diagram: a call with a sign-in. New steps are marked NEW.

```mermaid
sequenceDiagram
  participant R as Runtime
  participant G as Gateway in the console
  participant V as NEW: Key Vault for tools
  participant S as NEW: Sign-in service
  participant M as MCP server
  R->>G: Tool and inputs, no key
  G->>G: Version, blocks, tool, inputs, setting
  G->>V: NEW: both secrets of this address
  V-->>G: Address, kind, key
  G->>G: NEW: address is the same
  opt NEW: client credentials, access ended
    G->>S: Client ID and secret, pinned and without redirects
    S-->>G: Short-lived access
  end
  G->>M: Call with the key in one header, pinned and without redirects
  M-->>G: Result
  G->>G: NEW: key not in the result, then the existing checks
  G-->>R: Result, or "not available" without a reason
```

Diagram index: the two diagrams of a tool call in `docs/runbooks/capabilities.md` and the overview of the Azure resources in `docs/azure.md` change with the implementation. The docs check covers them.

## The page

Flow: The editor chooses **Add MCP server**, enters name and address, and chooses **Sign-in**: *None*, *Key in a header* or *Client ID and secret*. The fields of that kind appear. **Connect** stores the key and lists the tools. The steps after that are those of #723. **Cancel** deletes a key that was entered in these steps, unless the draft or the live version uses it. In the row of a saved server, **Replace key** opens the same fields, and **Delete key** names the agents of the live version that use it and asks.

Layout: One column in the dialog that exists. **Sign-in** is a group of three options below the address, and its fields follow directly. In the row of a server, "Key entered by … on …", **Replace key** and **Delete key** are below the state. "Keys without a server" is a section below the list, and it is there only if there are such keys. Its first sentence says that a draft of somebody else may need one of them. At 320 px everything stacks.

Reading order: Title, servers with state and key, keys without a server, **Add MCP server**, name, address, **Sign-in**, its fields, the advice to use a key that can only read, **Connect**, tools, save. In the dialogs: question, affected agents, **Cancel**, action.

Accessible use: The options are a labelled radio group, and each field has a visible label. The key has a password field without a stored value and with no suggestions of the browser. Problems are alerts linked to their field, and results are announced politely. After **Replace key** and **Delete key** the focus returns to the row, or to the list if the row is gone. States are words.

## Size: new lines of product code

Paths start at `code/management/management_app/`, unless the table says otherwise. Tests, documents, lock files and
the generated schema file aren't counted.

| File | New lines | For |
| --- | ---: | --- |
| **Rules, vault and calls** | **365** | |
| `models/capabilities.py` | 26 | `signIn` and its rule, the name of a key |
| `models/configuration.py` | 5 | version 2.8.0 |
| `services/tool_keys.py` (new) | 110 | form of a key and a header, enter, replace, delete, list, with the audit and the lock |
| `adapters/tool_keys.py` (new) | 55 | Key Vault: read, write, disable, delete, recover, list |
| `adapters/public_tools.py` | 67 | header of a call, sign-in with client credentials, access in memory |
| `adapters/mcp.py` | 34 | refused, missing and repeated keys |
| `services/capability_policy.py` | 9 | the kind of sign-in and the setting in the decision about a call |
| `services/capability_gateway.py` | 14 | the kind for list and **Try it**, new codes |
| `services/audit.py` | 13 | the new records |
| `observability.py` | 7 | limits for two libraries, filter for events of the page |
| `services/configuration_publication.py`, `services/configuration_validation.py` | 9 | write 2.8.0, leave it out for the runtime, the setting |
| `services/revision_changes.py`, `services/issue_wording.py` | 6 | words for a changed sign-in and its problems |
| `services/version_file.py` | 4 | kind and name in an exported file |
| `services/agent_tools.py` | 3 | **Key refused** and **Key missing** |
| `domain/configuration.py`, `domain/visibility.py` in `code/backend/src/caller_runtime/` | 3 | the runtime accepts 2.8.0 |
| **Console: requests and pages** | **217** | |
| `api/mcp_servers.py` | 48 | three requests, with a longer limit for changes |
| `state/mcp_servers.py` | 77 | choice, enter, replace, delete, unused keys |
| `pages/studio_inspector/mcp_servers.py` | 64 | fields, row, dialog, unused keys |
| `state/editor_draft.py` | 5 | save the kind into the draft |
| `state/release_card.py`, `components/release_card.py`, `pages/community_agent.py` | 23 | missing keys before publishing |
| **Setting and Azure** | **81** | |
| `settings.py`, `live.py`, `composition.py` | 20 | the setting and the wiring |
| `tool_keys.tf` (new) in `code/infra/terraform/app_environment/` | 46 | second vault, private connection, role, log of reads |
| `variables.tf`, `container_apps.tf`, `outputs.tf` there, and `modules/secret-store` | 15 | switch, setting, no exception for Azure services |
| **Together** | **663** | **13 above the limit of 650** |

Before the independent review it was 616. Its corrections and those of the first analysis add 47 lines. So the plan doesn't keep the limit, and it has
no reserve. The estimates are also uncertain: #723 was planned with 930 lines and ended with 1,850. Whether something is
left out is a question to the maintainer before the approval. The lines are counted after each task and written into the
ledger. If the count shows that the limit won't be enough, the work stops and we ask. This could be left out, in this order:

1. Other header names than `Authorization` (about 15 lines). Servers with a header such as `X-API-Key` wouldn't work.
2. "Keys without a server" (about 30 lines). An administrator would have to look for unused keys.
3. Client credentials as an own issue (about 125 lines). Only this one is large enough if the estimate is far off. They
   are the last user story in tasks.md, so nothing else depends on them.

The spec asks for each of them, so none is left out without a decision. The checks of the address, the repeated key,
the role, the logs and the audit aren't the place to save.

## Constitution Check

Checked before and after the design, without a violation.

- **I, IV, V, XVI**: Key Vault as today, in the existing console. No new service. Two new modules, because the rules
  and the vault's client are tested separately.
- **II, threats**: section *How a key is protected*. **Due before the approval**: the independent review of this design.
  Done, with what was changed in [research.md](research.md), *Independent review*. **Due before `int`**: the
  independent review of the built code (FR-022, #297).
- **III**: runbook, guide, Azure page and contracts change in the same pull request.
- **VI, failures and costs**: if the vault is down, every call to a server from the console is refused while the
  setting is on. If a sign-in service is down, only its servers are. One vault and one private connection cost extra in an environment that adds them, and nothing elsewhere. The amount
  wasn't looked up. **Targets**: a call keeps its limit of 10 seconds, and the vault has two seconds of it. Azure allows
  4,000 reads in 10 seconds for each vault
  ([service limits](https://learn.microsoft.com/en-us/azure/key-vault/general/service-limits)). With two reads for each
  call that is about 200 tool calls in a second. Above that, or if the vault is too slow, the call is refused and isn't
  repeated. There is no load test before real callers, because only `int` can switch it on.
- **VII**: new events have a code and the identifier of the server, without contents. Tests search the logs for
  marked keys.
- **VIII**: all resources come from Terraform. **Due before any apply**: the independent review of the plan, because a
  new role expands rights. This isn't a routine development run.
- **IX**: every part starts with a failing test, also for refusals and failures.
- **X, Enhanced**: threats, failures, costs and recovery are in this plan. No review is put off. Under *One person in
  `int`* a review agent without a part in the design or the code may do the review of the built code before the
  activation in `int`. The owners must still review before anybody else gets access, before real callers and before
  any other environment.
- **XI, XIII, XIV**: a person approves before any code, separate agents review, and a person merges.
- **XV**: one new pinned dependency, checked against the advisory database. Hostile answers of servers and sign-in
  services have tests.
- **XVII**: keyboard, focus, 320 px and announcements are tested in the browser.
- **XVIII**: agents get no new text. A refused call uses the sentence from #723.

## Impact and rollout

Impact: Editors can store keys of customer systems and delete one that live calls need. Agents can reach data behind a sign-in, also data about persons. Existing versions and environments without the setting don't change. With the setting, a call to a server from the console without a sign-in also needs the vault and is refused if it doesn't answer. That is an exception to FR-018 and to the end of FR-021, and the maintainer decides about it before the approval.

Rollout: Without the setting, the merge changes only that the runtime and the console can read 2.8.0. The runtime is deployed before the console, so that it accepts 2.8.0 before an editor can write it. In `int`, a separate pull request first adds the vault with the setting off: its plan shows only additions. Before that, an administrator checks that the identity that runs Terraform may create and grant the new role, as for recordings, and who can get at the vault (*Who can read the vault*). After the review of the built code, a second one sets the setting and the new reviewed fingerprint. Terraform refuses to switch it on in any other environment for now.

Success and failure checks: In `int`, an editor adds a test server with a key, an agent answers by text and by voice, the key is replaced and the next call uses the new one (SC-001, SC-003). It is a failure if a marked key appears anywhere outside the vault, if an address other than its own gets it, if somebody without the editor role changes one, or if an old version doesn't load.

Recovery: Turn the setting off, and every call with a key is refused at once while the versions still load. The vault and its keys stay, and until it is on again only an administrator can delete them, in Azure. For one server, a manager sets a block or an editor deletes the key. An older release of the console can't read 2.8.0, so before going back to it an editor publishes a version without `signIn` and removes it from drafts. A key that leaked is made invalid in the customer's system first. The limits for the logs end with the setting too, and a server that already received a key could then write it into the log when an editor lists or tries its tools without a sign-in. So if the setting stays off, every key that was in use is made invalid in the customer's system as well.

## Files of this feature

Documents: `research.md`, `data-model.md`, `contracts/configuration.md`, `contracts/tool-keys-api.md`,
`quickstart.md`. Code: the table above. Tests: `code/management/tests`, `code/backend/tests` and
`code/infra/terraform/app_environment/tests`.
