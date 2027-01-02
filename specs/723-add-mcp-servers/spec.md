# Feature Specification: Add MCP servers and their tools in the console

**Issue**: [#723](https://github.com/PerfectThymeTech/allegro/issues/723), step 1 of the plan for agent tools ([#719](https://github.com/PerfectThymeTech/allegro/issues/719))

**Observed behavior**: The **Tools** tab and **Manage tools and connections** offer only what a
list inside the program contains. In every live environment this list is empty. So no editor can
add a tool, and no agent in `int` has one.

**Expected behavior**: An editor adds an MCP server by its address, sees its tools, tries one,
allows the tools that only read and gives them to agents. Everything stays a draft until it is
published. Each call is still checked against the published version and the security blocks.

```sdd-scope
{
  "repair": false,
  "expected": "An editor adds a public MCP server without a sign-in in the console, tries and allows its read-only tools, gives them to agents and publishes them; agents then use them by text and by voice, and a tool that changed on the server is refused until an editor allows it again.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get a new page part, and callers get answers that come from a tool."},
    "intentChanged": {"value": "yes", "fact": "Until now a tool could only come from a reviewed list in the program; editors may now add public read-only servers themselves."},
    "interaction": {"value": "yes", "fact": "The existing dialog gets a button, three steps, a try-out and a list of servers with states."},
    "interface": {"value": "yes", "fact": "The stored configuration that the console and the runtime share must carry the address, the allowed description and inputs, and a server without a credential."},
    "data": {"value": "yes", "fact": "A version stores servers, allowed tools, and who allowed them and when."},
    "access": {"value": "yes", "fact": "The editor role may now decide which outside tools agents may call."},
    "security": {"value": "yes", "fact": "The rule that only tools from a list in the program can be called changes for public read-only servers."},
    "privacy": {"value": "yes", "fact": "Inputs of a tool can contain what a caller said, and they go to a server outside the system."},
    "breaking": {"value": "no", "fact": "Published versions and drafts without such a server stay valid and behave as before."},
    "destructive": {"value": "no", "fact": "No stored version or record is changed or deleted."},
    "irreversible": {"value": "no", "fact": "An editor can take a tool away and publish, a manager can block it, and the setting can be turned off."}
  }
}
```

**Feature Branch**: `copilot/feature-console-v2-add-mcp-servers`

**Created**: 2027-01-02

**Status**: Draft

**Input**: "[Feature]: Console v2 · Add MCP servers and their tools in the console"

Acceptance scenarios: add a server (User Story 1), try a tool (User Story 2), allow and publish (User Story 3), an answer from a tool (User Story 4), a tool that changed (User Story 5).

Visual decision: no mockup; the existing dialog gets the button, the three steps and the list as the issue describes them, with the controls and colours of the console. Reading order: list of servers, Add MCP server, then Address, Tools and Save from top to bottom on one page.

Diagram decision: required. The runbook's diagram of what decides about a tool call changes, because a tool no longer has to come from the list in the program.

## User Scenarios & Testing

### User Story 1 - Add a server and see its tools (Priority: P1)

As an editor, I add an MCP server with a name and an address and see which tools it offers.

**Why this priority**: Without it, no agent can get a tool.

**Independent Test**: Enter a name and the address of a test server, and compare the list with
what the server offers.

**Acceptance Scenarios**:

1. **Given** **Manage tools and connections**, **When** I choose **Add MCP server** and enter a
   name and an address, **Then** the console connects and lists each tool with its name,
   description and inputs, and whether the server says that it only reads.
2. **Given** a server that can't be reached, needs a sign-in, isn't an MCP server or offers too
   many tools, **When** the console connects, **Then** one plain sentence says which of these it
   is, and nothing is saved.
3. **Given** an address that isn't HTTPS, isn't public, or has a user name, a password or a key in
   it, **When** I enter it, **Then** it is refused with the reason, and no connection is made.
4. **Given** an environment that doesn't allow servers from the console, **When** I open the
   dialog, **Then** the button isn't there, and a direct request is refused too.
5. **Given** a user without the editor role, **When** they ask for data about servers or send a
   change, **Then** they get no data, and nothing changes.

---

### User Story 2 - Try a tool before an agent uses it (Priority: P1)

As an editor, I try a tool with my own input and read the result.

**Why this priority**: An editor can only judge a tool by its real results.

**Independent Test**: Try a tool of a test server once before and once after saving.

**Acceptance Scenarios**:

1. **Given** a tool in the list, **When** I choose **Try it** and fill in the inputs, **Then** I see
   the result as an agent would get it, and how long it took.
2. **Given** a saved tool, **When** I try it, **Then** it works the same way.
3. **Given** a tool that the server marks as changing or deleting data, **When** I open its row,
   **Then** it can't be tried either, and the page says why.
4. **Given** a try that fails or takes longer than 10 seconds, **When** it ends, **Then** one plain
   sentence says so, and my inputs are still there.

---

### User Story 3 - Allow tools and give them to agents (Priority: P1)

As an editor, I allow the tools I want and give them to agents in the **Tools** tab.

**Why this priority**: It is the decision that makes a tool usable.

**Independent Test**: Allow a tool, give it to an agent, and compare the draft, the list of changes
and the live version before and after publishing.

**Acceptance Scenarios**:

1. **Given** the list of tools, **When** I choose some and confirm that they only read, **Then** I can
   save them. Without the confirmation I can't.
2. **Given** a tool that the server marks as changing or deleting data, **When** I see the list,
   **Then** I can't choose it, and the page says why.
3. **Given** I save, **When** I look at the list of changes, **Then** the server and its tools are
   there, and the live version hasn't changed.
4. **Given** an allowed tool, **When** I open the **Tools** tab of an agent of our own, **Then** I can
   give it to this agent like any other tool.
5. **Given** I publish, **When** I look at an earlier version, **Then** it has the servers and tools
   that it had before.

---

### User Story 4 - An answer that comes from a tool (Priority: P1)

As a caller, I get an answer that comes from the tool, by voice and by text.

**Why this priority**: This is the purpose of the whole feature.

**Independent Test**: Publish an agent with a tool of a test server, ask by text and by voice, and
read the trace.

**Acceptance Scenarios**:

1. **Given** an agent with a published tool, **When** a caller asks something that needs it, **Then** the
   answer uses the result, and the trace shows the call.
2. **Given** a result as JSON, nested JSON or plain text, **When** the agent gets it, **Then** it can use
   it.
3. **Given** a result that is longer than the fixed size, **When** the agent gets it, **Then** it is cut,
   and the agent is told that a part is missing.
4. **Given** a result, a name or a description with text that looks like an instruction, **When** it
   reaches an agent, **Then** it is marked as data from outside and never becomes part of the agent's
   instructions.

---

### User Story 5 - A tool that changed on the server (Priority: P1)

As an editor, I see when a server offers something else than I allowed, and I decide again.

**Why this priority**: The owner of the server can change a tool at any time, also with bad intent.

**Independent Test**: Publish a tool of a test server, change its description there, call it, and
allow it again.

**Acceptance Scenarios**:

1. **Given** a published tool whose description or inputs changed on the server, **When** an agent
   calls it, **Then** the call is refused, and the agent can say that it can't look this up.
2. **Given** such a tool, **When** I open the **Tools** tab, **Then** it says **Changed**, and I can
   compare what I allowed with what the server offers now.
3. **Given** such a tool, **When** I allow it again and publish, **Then** its calls work again.
4. **Given** a changed tool, **When** another tool of the same server didn't change, **Then** the other
   one still works.

### Edge Cases

- The server no longer offers an allowed tool, or now marks it as changing data: this counts as
  **Changed**. A tool that now changes data can't be allowed again.
- The server adds a tool: nothing changes for the allowed ones. The new one is offered, not allowed.
- The server sends no description of a result: the tool works like the others.
- The server offers no tool at all: one sentence says so, and nothing is saved.
- The address leads to another address, or its name now points to a private one: the call is refused.
- The same address is already in the draft: the page says so and names the existing server.
- A result contains something that looks like a secret: it is refused, as today.
- Somebody else changed the draft in the meantime: the same message as for every other change.
- The server answers with an error of the tool: the agent and **Try it** learn that it failed, not
  that the result is empty.

## Requirements

### Functional Requirements

**Add a server**

- **FR-001 Add**: An editor MUST be able to add an MCP server by a name and an address in **Manage
  tools and connections**, in three steps on one page: *Address*, *Tools* and *Save*.
- **FR-002 List**: The console MUST list the tools of the server with name, description and inputs,
  and say for each whether the server marks it as only reading, as changing or deleting data, or not at
  all.
- **FR-003 Problems**: If the server can't be reached, needs a sign-in, isn't an MCP server, or offers
  no tool or more than 128, one plain sentence MUST say which, and nothing MUST be saved.
- **FR-004 Addresses**: Only public HTTPS addresses MUST be accepted. An address with a user name, a
  password, a key or any other query part MUST be refused before a connection is made.
- **FR-005 Connection**: For every connection, also from **Try it**, the address MUST be checked and
  fixed right before it, redirects MUST be refused, and the whole attempt MUST end after at most 10
  seconds.

**Try and allow**

- **FR-006 Try it**: An editor MUST be able to try a tool with own inputs before and after saving, and
  see the result as an agent would get it, and the time it took.
- **FR-007 Allow**: An editor MUST choose each tool and confirm that the chosen ones only read before
  they can be saved.
- **FR-008 Changing tools**: A tool that the server marks as changing or deleting data MUST NOT be
  chosen, tried or called, and the page MUST say why.
- **FR-009 Record**: Who allowed a tool, and when, MUST be recorded and stay with the version.
- **FR-010 Draft**: Servers and tools MUST be part of the draft and of the list of changes. Only
  publishing MUST make them live, and earlier versions MUST keep what they had.

**Calls**

- **FR-011 Checks**: Every call MUST still be checked against the published version and the security
  blocks. A tool MUST NOT need to be in the list in the program if an editor allowed it from a public
  server.
- **FR-012 Changed**: Before each call, the tool on the server MUST be compared with what was
  allowed: its description, its inputs and its marks. If one differs or the tool is gone, the call MUST be
  refused until an editor allows the tool again and publishes. Other tools MUST NOT be affected.
- **FR-013 Results**: Results as JSON, nested JSON and plain text MUST reach the agent up to a fixed
  size. A longer one MUST be cut, and the agent MUST be told so.
- **FR-014 Data, not instructions**: All text from a server MUST be treated as data. The server's own
  instructions MUST NOT reach an agent.

**States, setting and protection**

- **FR-015 States**: The list of servers MUST show name, host, number of allowed tools and one state:
  **OK**, **Changed**, **Not reachable** or **Off**. The **Tools** tab MUST show **Changed** and offer the
  comparison.
- **FR-016 Setting**: An environment setting MUST decide whether servers can be added in the console.
  It MUST be off by default and on in `int`. While it is off, the button MUST be missing, and every
  request to add, list, try or allow MUST be refused.
- **FR-017 Roles**: Without the editor role, no data about servers MUST be returned, and no change MUST
  be accepted.
- **FR-018 No contents in records**: Inputs and results of a tool MUST NOT get into logs or the audit,
  also not from **Try it**.
- **FR-019 Use without a mouse**: Every step MUST work by keyboard, and results and problems MUST be
  announced to screen readers.
- **FR-020 Existing versions**: Versions and drafts without such a server MUST stay valid and behave as
  before.
- **FR-021 Review**: An independent agent MUST review the changed security rule before it is on in
  `int`.

### Key Entities

- **MCP server**: A name, an address, whether it is on, and no credential.
- **Allowed tool**: The tool of a server as the editor saw it (name, description, inputs, marks), who
  allowed it and when.
- **Agent's tool**: The existing link between an agent and an allowed tool.

## Success Criteria

- **SC-001**: An editor adds the Microsoft Learn server in `int`, allows one tool and gives it to an
  agent within three minutes, without a deployment.
- **SC-002**: In `int`, an agent answers a question with `microsoft_docs_search` once by text and once
  by voice, and the trace in Test Lab shows both calls.
- **SC-003**: In tests, every call of a tool that changed, is gone, is blocked or isn't published is
  refused.
- **SC-004**: In tests, every address that is private, isn't HTTPS, leads elsewhere or contains
  a credential is refused.
- **SC-005**: In tests with a marked input and result, neither appears in a log or an audit record.
- **SC-006**: A version from before this feature loads, publishes and answers as before.

## Assumptions

- "Too many tools" means more than 128, the most that one agent can have today.
- The states are checked when an editor opens the dialog or the **Tools** tab, and with each call.
  Nothing checks the servers in the background.
- The address of a saved server can't be changed. An editor adds the new one and removes the old one,
  so that each tool is allowed for the address it comes from.
- Only agents of our own get tools, as today.
- The setting is turned on in `int` by the separate change that brings the new version there, as
  every time, and only after the review of FR-021. SC-001 and SC-002 are checked afterwards.
- The trace shows which tool was called, its state and its duration, as today.
- The *Save* step says in one sentence that the inputs, which can contain what a caller said, go to
  this server.

## Out of Scope

- Servers with a key or a sign-in, private addresses, tools that change data
  ([#170](https://github.com/PerfectThymeTech/allegro/issues/170)), tools without MCP, and fixed answers
  for tests. They are later steps of #719.
