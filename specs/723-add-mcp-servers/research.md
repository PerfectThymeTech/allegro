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
