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
duplicates, and a block survives removing and adding again. Limit: another spelling of the path, such as
a slash at the end, is another server with another identifier. A manager who wants to stop a server for
sure can also turn the setting off. Alternative: random identifiers (a block would be lost).

**4. Which addresses are public.** Decision: public IPv4 only, with Azure's platform address, multicast and
the old relay range refused. Rationale: Python's `is_global` is true for `168.63.129.16`, `224.0.0.1`,
`192.88.99.1`, `64:ff9b::a00:1`, `::10.0.0.1`, `fec0::1` and `ff0e::1` (checked with Python 3.15 on
2 January 2027). Alternative: allow IPv6 and unpack each hidden form (more rules, and each forgotten one
is a hole).

**5. Size of an answer.** Decision: 512 KiB for each answer of an MCP server, then cut to 16,000 characters
for the agent. Rationale: on 2 January 2027, a search on Microsoft Learn returned 46 to 89 KB and a page up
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

Pending.
