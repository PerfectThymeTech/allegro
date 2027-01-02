# Research: Add MCP servers and their tools in the console

## Decisions

**1. Where the editor's decision is stored.** Decision: in the version, on the server and the tool.
Rationale: draft, list of changes, publishing and rollback then work without new code. Alternatives: a
separate store for servers (own rights, history and rollback); a longer list in the program (needs a
release for each server).

**2. How a changed tool is found.** Decision: compare the texts, the inputs and the marks with the stored
ones in each call. Rationale: the gateway already asks for the list of tools before it calls one, so no
extra request is needed. Alternatives: a regular check in the background (a gap between two checks, and a
new job); only a hash (the page couldn't show the difference).

**3. Identifiers.** Decision: calculated from the address and the tool's name. Rationale: finds
duplicates, and a block survives removing and adding again. The host has one spelling. Limit: another
path, such as a slash at the end, is another server with another identifier. To stop every address of a
host for sure, a maintainer turns the setting off. Alternative: random identifiers (a block would be lost).

**4. Which addresses are public.** Decision: public IPv4 only, with Azure's platform address, multicast and
five special ranges refused. Rationale: Python's `is_global` is true for `168.63.129.16`, `224.0.0.1`,
`192.88.99.1`, `64:ff9b::a00:1`, `::10.0.0.1`, `fec0::1` and `ff0e::1` (checked with Python 3.15 on
2 January 2027). Alternative: allow IPv6 and unpack each hidden form (more rules, and each forgotten one
is a hole).

**5. Size of an answer.** Decision: 512 KiB for each answer of an MCP server, then cut to 16,000 characters
for the agent; 1 MiB and 32 requests for each call. Rationale: on 2 January 2027, a search on Microsoft Learn returned 46 to 89 KB and a page up
to 252 KB. Alternative: keep 64 KiB (most searches would fail).

**6. Shape of a result.** Decision: one text and one note. Rationale: the check of results, the check for
secrets and the runtime accept it as it is, and `microsoft_docs_fetch` doesn't describe its result.
Alternative: keep the fields of each result (each tool would need its own list of fields).

**7. A refused call in the runtime.** Decision: the agent is told, for tools from the console only.
Rationale: a changed tool is a normal event here, and a caller shouldn't lose the turn. A timeout stays as
today, because nobody knows whether the tool ran. Alternative: leave it (the whole turn fails).

**8. Setting off** (Q5, agent decision). Unchanged servers may stay in a draft. Otherwise nobody could
publish anything else until all servers are removed.

**9. Try it and blocks** (Q6, agent decision). A block also stops **Try it**. Otherwise a blocked server
could still be contacted.

## Facts checked

- Microsoft Learn answers without a sign-in, offers three tools, marks all three as only reading, and
  doesn't compress if asked not to. Descriptions have 716 to 1,065 characters, inputs 148 to 581 bytes.
- Its descriptions contain sentences that sound like instructions to an agent. So the marking as text
  from outside matters already for the first server.
- The runtime opens connections only to the console's gateway for tools. Terraform has no rule for
  outbound traffic.
- In Test Lab, a tool that is only in a draft can't be called by an agent, as today. **Try it** covers this.

## Independent review of the address protection

On 2 January 2027, an agent that didn't write the plan reviewed the section of the plan at `003403e7`, the
code it builds on and the MCP library. It changed no file. It used a simulated network and a local server
with a certificate.

**Verdict: sound with required changes.** It found no way to reach an inner address. It switched the name
to an inner address at each lookup from 1 to 7 (a normal call has 6), and only the checked public address was ever
contacted.

| # | Severity | Finding | Correction in the plan |
| --- | --- | --- | --- |
| 1 | Medium | A server could have an address and a stored key. The key could then go to an editor's own server. Live environments have no such keys today. | Both together are refused when saving, publishing and calling. |
| 2 | Low | The library ignores errors of its background requests. Such a request is refused, but the call still reports success. | The first refusal ends the call. |
| 3 | Low | One server can have several spellings (capital letters, port, final dot, numbers), so a blocked server could be added again. | Only one spelling is accepted. |
| 4 | Low | `is_global` allows some special ranges. Terraform accepts a public range for our own network. | The ranges are refused. Terraform refuses a public range. |

It also corrected statements: what is new and what exists is now marked, a call has a limit for all its
requests together (the reviewer's server caused 10,170 requests in 2 seconds, on a simulated network without delay), compressed answers are
refused before unpacking (29 KB grew to 30 MB), and the lookup of a name can outlive the 10 seconds.

**Confirmed**, by experiment unless noted:

- Each request looks up the name again and connects only to the checked address. One inner address among
  several stops the request.
- A wrong certificate is refused.
- Each call has its own connections (by reading). This must stay so, because a shared pool reused a
  connection for another name on the same address.
- Every redirect is refused before the library sees it, and another path, host or scheme too. A redirect
  inside a page or a header caused no request.
- Proxy variables and cookies are ignored.
- The runtime calls only its gateway (by reading).
- Azure's metadata service and private endpoints in our network (by reading) are refused.

**Not verified**: how long the page needs to answer for an inner address and for an unknown name (both get
the same code, but the times may differ slightly), and what the product's own public names resolve to inside
Azure. An editor can enter those names like every other public one; no key is sent there.

**Second check of the corrected section, by the same agent: closed.** All four findings are closed as a
design, and it found no new way to an inner address. It named nine more corrections, two of medium and seven
of low severity, and the plan includes all of them:

- Two would have stopped Microsoft Learn: it sends `Content-Encoding: identity` and answers two background
  requests with 405. Both are normal now.
- The others make statements exact: what is new, which names are refused, that a block doesn't cover another
  path or name, and which spelling the lookup and the certificate check use.

It also ran a real session with Microsoft Learn: 9 requests, about 267 KB, 1.8 seconds, and 212 KB for the
largest answer. A server that sends a very large page twice in one answer could pass 512 KiB, and the call
then fails.

These last corrections weren't checked a third time. T011 reviews all of it in the built code, before the
setting is on in `int`.

## Independent review of the built rule

On 2 January 2027, an agent that didn't write the code reviewed the built code at `cf1c862d` (T001 to T009).
It changed no file of the product and used a simulated network.

**Verdict: sound with required changes.** The address check, the comparison, the roles and the setting work
as designed. But a description of inputs could make the program open an address without our check. The findings
below are corrected, each with a test. The same agent then checked the corrections, see *Second check*.

### The last nine corrections of the design

| # | Correction | Result |
| --- | --- | --- |
| 1 | List, try and call use the same checked connection | The connection does. References in a description of inputs didn't: finding 1 |
| 2 | Names that aren't public are refused without a connection, also for each call | As designed |
| 3 | The address is also checked when saving and publishing, and one spelling is used for lookup and certificate | As designed, by reading. No real certificate was tested |
| 4 | `?`, `#`, `.` and `..` are refused, also if nothing follows | As designed. Encoded forms such as `%3f` are accepted and sent unchanged |
| 5 | Another path or name is another server, which a block doesn't cover | As designed |
| 6 | An error status such as 405 is no refusal | As designed |
| 7 | Only IPv4, and special ranges are refused | As designed: first, middle and last address of 19 ranges |
| 8 | The limits fit a real session | As designed: 9 requests with about 262 KB work |
| 9 | `identity` or no `Content-Encoding` counts as uncompressed | As designed |

### Findings

| # | Severity | Finding | Correction |
| --- | --- | --- | --- |
| 1 | High | A description of inputs can contain a reference to an address. The library that checks inputs opened it without our address check, in a try and in the call of an agent. The server couldn't read the answer. | The library gets no way to open an address, in the console and in the runtime. |
| 2 | Medium | A description of inputs with a costly pattern or references that multiply could keep the whole program busy for seconds or longer, and no time limit ends that. The same was true for the server's description of its results, which no editor sees. | Such a tool can't be chosen, saved or published. The server's description of its results is no longer checked. |
| 3 | Low | An application with only the tester role got the servers and who allowed their tools with the published version. | It gets nothing about these servers. |

The reviewer also saw that a result with more than about 10,900 control characters was refused instead of cut.
They are now replaced by spaces.

### Second check

The same agent checked the corrections at `2099c210`. **Findings 1 and 3 are closed**: 54,000 descriptions of
inputs opened no address. **Finding 2 wasn't**: it found four more ways to keep the program busy. They are
corrected with tests too, and nobody has reviewed these last corrections.

| # | Severity | Finding | Correction |
| --- | --- | --- | --- |
| 4 | Medium | Some characters in a reference are decoded by the library, but not by our check, so a harmless entry could hide a costly one. | Such a reference is refused. |
| 5 | Medium | The check of the form was slow for a long list of mixed entries. Listing the tools was enough: six tools took 7 seconds. | Our check comes first and refuses such a list. 30 such tools are now listed in less than 2 seconds instead of more than 36. |
| 6 | Medium | Many rules that say that entries must be unique took from seconds to minutes. | At most four are accepted. |
| 7 | Low | An older kind of reference that refers to itself wasn't seen. | It is refused. |

### What stays open

- A server can still make one check slow, but not endless. The slowest case we found took 4 seconds: 4,000
  entries in the input and rules in several levels. It needs an allowed tool with such rules and an agent or
  editor that sends such a list. We count this as low. Only a process of its own could end such a check.
- A tool whose inputs use `pattern`, refer to themselves or have more than about 1,000 parts can't be allowed.
  The tools of Microsoft Learn have to be tried in `int`.
- Cookies of a server weren't sent back in the experiment. The reviewer thinks that this follows from
  connecting to the checked address, and no rule of ours ensures it.
- Not verified: real names and certificates, a real server, the pages in the browser and Terraform. The
  runtime was checked by reading.

### Size compared with the plan

New lines of product code, before T010 (the states and **Allow again**):

| File | Plan | Built |
| --- | ---: | ---: |
| `models/capabilities.py` | 70 | 184 |
| `models/configuration.py` | 10 | 9 |
| `services/capability_policy.py` | 55 | 65 |
| `services/capability_gateway.py` | 40 | 88 |
| `adapters/public_tools.py` | 35 | 62 |
| `adapters/mcp.py` | 85 | 227 |
| `services/configuration_validation.py` | 30 | 73 |
| `services/configuration_publication.py` | 12 | 14 |
| `services/drafts.py` and `api/configuration.py` | 25 | 18 |
| `api/mcp_servers.py` | 75 | 100 |
| `state/mcp_servers.py` | 165 | 258 |
| `pages/studio_inspector/mcp_servers.py` | 170 | 280 |
| `pages/studio_inspector/manage_tools.py` and `pages/tools.py` | 12 | 3 |
| `state/agent_tools.py`, `state/editor_draft.py` and `state/configuration_editor.py` | 45 | 67 |
| `services/agent_tools.py` | 25 | 0 |
| `services/issue_wording.py` and `services/revision_changes.py` | 12 | 4 |
| `settings.py`, `live.py` and `composition.py` | 20 | 24 |
| `container_apps.tf` and `variables.tf` | 5 | 4 |
| `bootstrap/variables.tf` | 4 | 5 |
| Runtime: `domain/` | 5 | 5 |
| Runtime: `services/conversation.py` and `adapters/capability_client.py` | 30 | 58 |
| `reflex_security.py` | 0 | 2 |
| **Together** | **930** | **1,550** |

The reasons are in [questions.md](questions.md), Q11 and Q12.
