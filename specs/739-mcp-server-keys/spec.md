# Feature Specification: MCP servers with a key or a sign-in

**Issue**: [#739](https://github.com/PerfectThymeTech/allegro/issues/739), step 2 of the plan for agent tools ([#719](https://github.com/PerfectThymeTech/allegro/issues/719)). Builds on [#723](https://github.com/PerfectThymeTech/allegro/issues/723)

**Observed behavior**: An editor can only add MCP servers that need no sign-in. If a server asks for
one, the console says "The server needs a sign-in. Only servers without one can be added." Knowledge
bases, CRM and order systems of a customer can't be used.

**Expected behavior**: An editor chooses how a server signs in and enters the key once. It is
kept in a Key Vault that is only for tools, and nobody can read it in the console again. The gateway
adds it to each call. Versions, drafts, files, logs and prompts only have its name.

```sdd-scope
{
  "repair": false,
  "expected": "An editor adds an MCP server that needs a key in a header, enters the key once, and agents use its tools; the key is only in the Key Vault for tools, can be replaced or deleted, and never appears in a version, draft, file, log or prompt, except as FR-011 says.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors get new fields and states, and callers get answers from systems that need a sign-in."},
    "intentChanged": {"value": "yes", "fact": "Until now a server added in the console must not have a sign-in; now it may have a key."},
    "interaction": {"value": "yes", "fact": "The steps of Add MCP server get a choice of the sign-in, and a saved server gets Replace key and Delete key and a new state."},
    "interface": {"value": "yes", "fact": "The stored configuration gets the kind of sign-in and the name of the key, and the console gets requests to enter, replace and delete a key."},
    "data": {"value": "yes", "fact": "Each environment newly stores keys of customer systems and who entered or replaced them and when."},
    "access": {"value": "yes", "fact": "The editor role may newly enter, replace and delete keys, and the console's identity needs write access to a second Key Vault."},
    "security": {"value": "yes", "fact": "The gateway sends secrets to servers that an editor entered."},
    "privacy": {"value": "yes", "fact": "Tools behind a sign-in can return personal data of customers, and names of editors are stored with each key."},
    "breaking": {"value": "yes", "fact": "An older release of the console refuses a version with a field it doesn't know, so going back after such a version was published needs a plan."},
    "destructive": {"value": "yes", "fact": "An editor can delete or replace a key that the live version uses."},
    "irreversible": {"value": "no", "fact": "A key can be entered again, and the environment setting can be turned off."}
  }
}
```

**Feature Branch**: `copilot/add-key-or-sign-in-mcp-servers`

**Created**: 2027-01-02

**Status**: Draft

**Input**: "[Feature]: Console v2 · MCP servers with a key or a sign-in"

Acceptance scenarios: add a server with a key (User Story 1), replace and delete a key (User Story 2), a call with a key (User Story 3), a key that is refused (User Story 4), another environment (User Story 5).

Visual decision: no mockup; the step *Address* of the existing dialog gets the choice **Sign-in** with *None* and *Key in a header*, and below it the fields for a key. The row of a server that has a key shows "Key entered by … on …", **Replace key** and **Delete key**. Controls, colours and states are those of the console.

Diagram decision: required. The runbook's diagrams of a tool call change, because the gateway reads a key before it calls the server.

## Clarifications

### Session 2027-01-02

The answers Q1 to Q7 and the instructions are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8312393663).

- Q1: What should happen when an editor deletes a key that the live version uses? → A: The page names the
  agents that use it and asks. Then the key is deleted, and the calls are refused at once (FR-004).
- Q2: May a version be published while the key of one of its servers is missing in this environment? → A: Yes,
  after the page has named each server without a key and the editor has confirmed it (FR-017).
- Q3: Which headers may an editor choose for a key? → A: `Authorization: Bearer` is preset, and another header
  name can be entered. Names that control the connection, such as Host or Cookie, are refused (FR-001).
- Q4: Should the client ID, the address of the sign-in service and the scope belong to the environment or to the
  version? → A: To the environment, entered with the secret. They can change without a new version, and the
  audit names each change. The sign-in address passes the same check as the address of a server, when it is
  entered and before each use. The secret goes only there, and a redirect is never followed. This now belongs to
  the issue for client credentials (Q9).
- Q5: Should a server also be able to have another address in each environment? → A: Not in this feature: same
  address, own key. The own address is [#778](https://github.com/PerfectThymeTech/allegro/issues/778) (FR-016).
- Q6: What should happen to a key when no server uses it? → A: If the editor cancels while adding, it is deleted.
  All others stay in the list "Keys without a server", which has only the name of the server, who entered the
  key and when, and **Delete** (FR-005).
- Q7: Should the audit also record each call that uses a key? → A: No. It records each time a key is entered,
  replaced or deleted, with person, time and server. The page shows the last change next to the server (FR-019).
- Instruction for the plan: at most 650 new lines of product code, counted file by file, with what could be left
  out if it gets larger.
- Instruction for the review: before the approval, an agent that wrote nothing of the design reads it for
  security and answers the named questions. Its findings and what was done about them are in `research.md` (FR-022).
- Instruction for the setting: everything stays behind a setting that is off in every environment. Without it, the
  plan of Terraform has no change (FR-021).
- The independent review found that the console recognises only some forms of a key in a name or an address. What should
  happen to a key there? → The key that is being entered is refused if it is also in the name, the address or the header name.
  Other forms can't be recognised, and the spec says so now (edge cases) (agent decision Q8).
- Q: Do the new limits for the log also apply while the setting is off? → A: No. Everything stays behind the setting, as
  the maintainer asked (agent decision Q11).
- Q: How many calls does the vault allow? → A: About 400 tool calls with a key in a second, with one read for each since
  Q10. More are refused (plan, Constitution Check) (agent decision Q12).
- Q: Does the page show who deleted a key? → A: No, only who entered or replaced it. The deletion is in the audit
  (FR-019) (agent decision Q13).
- Q: Does the server also refuse to publish without the confirmation? → A: No, the page asks. Without a key every call is
  refused anyway (FR-017) (agent decision Q14).
- Q: What if somebody else's draft uses a key from "Keys without a server"? → A: The list says that this can be the case
  (FR-005) (agent decision Q15).
- Q: Does Cancel also delete a key that the editor's draft or the live version already uses? → A: No, it stays. Otherwise
  cancelling could stop live calls (FR-005) (agent decision Q17).
- Q: Where does an editor find a key whose server is in the live version but no longer in the draft? → A: In "Keys without a
  server" too, and **Delete** names the agents that use it. Otherwise no list would show this key (FR-005) (agent decision Q21).

The answers Q9 and Q10 and the instructions below are from [this comment](https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8313014262).

- Q9: The plan needs more lines than the limit. What should happen? → A: Client credentials become an issue of their
  own. The limit stays at 650 new lines of product code (Out of Scope).
- Q10: Should calls to servers without a sign-in also be refused while the Key Vault for tools doesn't answer? → B, and a
  little more: a call to such a server doesn't read the Key Vault at all. These servers work exactly as before, with the
  setting on and off. FR-011 gets the exception. Where the sign-in of a server is changed to none, the page offers
  **Delete key** next to it, as for every server that has one (FR-004, FR-011, FR-018, FR-021).
- Instruction for the version: 2.8.0 is taken by [#750](https://github.com/PerfectThymeTech/allegro/pull/750). This
  feature uses the next free number when #750 is in `main` (plan, *Version*).

## User Scenarios & Testing

### User Story 1 - Add a server with a key (Priority: P1)

As an editor, I add an MCP server that needs a key, and see and allow its tools as for any other server.

**Why this priority**: Without it, no agent can use a system of the customer.

**Independent Test**: Add a test server that refuses every request without the right key, then search
the draft, the exported file, the logs and the audit for the key.

**Acceptance Scenarios**:

1. **Given** **Add MCP server**, **When** I enter the address, **Then** I can choose how the server signs
   in: nothing or a key in a header.
2. **Given** I enter the right key, **When** the console connects, **Then** I see the tools, and can try,
   allow and save them as today.
3. **Given** I entered a key, **When** I open the server again, **Then** I see that there is a key, who
   entered it and when, but no part of the key.
4. **Given** a wrong key, **When** the console connects, **Then** one plain sentence says that the server
   refuses the key.
5. **Given** a user without the editor role, **When** they open the page or send a request directly,
   **Then** they can't enter, replace or delete a key, and get no data about keys.

---

### User Story 2 - Replace or delete a key (Priority: P1)

As an editor, I replace a key that expires or got into wrong hands, or delete it, without a new version.

**Why this priority**: A key that can't be replaced quickly is a risk for the customer's system.

**Independent Test**: Publish a version with a key, replace the key, then delete it, and make a call
after each step.

**Acceptance Scenarios**:

1. **Given** a saved server, **When** I choose **Replace key** and enter a new one, **Then** the next call
   uses it, also in the live version, and no new version is needed.
2. **Given** a key that the live version uses, **When** I replace or delete it, **Then** the page says
   before I confirm that this affects live calls at once.
3. **Given** I deleted a key, **When** an agent calls a tool of this server, **Then** the call is refused.
4. **Given** I deleted a key, **When** I enter a new one for the same server, **Then** it works right away.
5. **Given** a key was entered, replaced or deleted, **When** somebody reads the audit, **Then** it says
   who did it, when and for which server, without the key.
6. **Given** a key that agents of the live version use, **When** I choose **Delete key**, **Then** the page names these
   agents and asks before it deletes the key.
7. **Given** I cancel while adding a server, **When** I had already entered its key, **Then** the key is deleted,
   unless my draft or the live version uses it.
8. **Given** a key whose server isn't in the draft, **When** I open the list of servers, **Then** "Keys without a server"
   shows the name of the server, who entered the key and when, and **Delete**.
9. **Given** a server that has a key, **When** I change its sign-in to none, **Then** the page still shows who entered the
   key and when, and offers **Delete key** next to the server.

---

### User Story 3 - An agent uses a tool behind a key (Priority: P1)

As a caller, I get an answer from a system of the customer.

**Why this priority**: It is the purpose of the feature.

**Independent Test**: Ask an agent a question that needs the tool, by text and by voice, and check what
the runtime and the model received.

**Acceptance Scenarios**:

1. **Given** a published version with such a tool, **When** an agent calls it, **Then** the gateway adds the
   key itself, and neither the agent nor the runtime gets it.
2. **Given** a server that is called with a key and repeats it in its answer, **When** the call ends, **Then** the key
   doesn't reach the agent, the trace or **Try it**.
3. **Given** a key that was entered for one address, **When** a version or a request names another address,
   **Then** the key isn't sent there.

---

### User Story 4 - A key that is refused (Priority: P1)

As an editor, I see that a key is wrong or has expired, and callers get an honest answer.

**Why this priority**: Keys expire. Without a clear state nobody knows why the tools fail.

**Independent Test**: Let the test server refuse a key that worked before.

**Acceptance Scenarios**:

1. **Given** a server that refuses its key, **When** I open the **Tools** tab or the list of servers, **Then**
   it says **Key refused** and what to do.
2. **Given** the same server, **When** an agent calls its tool, **Then** the agent says that it can't look this
   up right now. It doesn't name the key or the reason.
3. **Given** I replace the key with a right one, **When** I open the tab again, **Then** it says **OK**.

---

### User Story 5 - The same version in another environment (Priority: P2)

As an editor of another environment, I use the same version with the key of my environment.

**Why this priority**: A test environment must never need the key of production.

**Independent Test**: Bring one version to a second environment without a key, then enter one there.

**Acceptance Scenarios**:

1. **Given** the same version in two environments, **When** agents call the tool, **Then** each environment uses
   its own key.
2. **Given** a server whose key is missing here, **When** I review the draft before publishing, **Then** the page
   names the server and the missing key, and I can publish only after I confirmed it.
3. **Given** the file of an exported version, **When** I read it, **Then** it has the kind of sign-in and the name
   of the key, but no key, no secret and no name of who entered it.

### Edge Cases

- The Key Vault can't be reached: the page says that the key can't be stored or read right now. Nothing
  changes, and calls are refused.
- The audit can't be written: no key is entered, replaced or deleted.
- Two editors replace the same key: the last one counts, and the page shows who it was.
- Two drafts use the same address: both use the one key of this server in this environment.
- The key has line breaks, blanks at its ends or is too long: it is refused before it is stored.
- An editor types a key into the name, the address or the header name: it is refused if it is the key that is
  being entered or has one of the forms that the console recognises today. Another form can't be recognised there.
- An editor enters a header name that controls the connection, such as Host or Cookie: it is refused, and nothing
  is stored.
- The page is closed while adding: the key stays and is in "Keys without a server".
- The name of the server leads to an inner address after the key was stored: the key isn't sent.
- A server that is saved without a sign-in now needs one, or the other way round: an editor changes the
  kind in the draft, and it counts from the next publishing. Its key stays until an editor deletes it. A server that then
  repeats this key isn't noticed, because no key is read for it. The runbook says to make the key invalid at the customer.
- An older version that is published again uses the key that the environment has now.
- The setting is turned off while agents use such tools: every call is refused, and the list says **Off**.
- A manager blocks the server: no key is read and no call is made, and the key stays.

## Requirements

### Functional Requirements

**Enter a key**

- **FR-001 Kinds**: For each MCP server an editor MUST be able to choose one sign-in: none or a key in a header.
  For a key, `Authorization: Bearer` MUST be preset, and another header name MUST be
  possible. Names that control the connection or the protocol, such as Host or Cookie, MUST be refused.
- **FR-002 Stored at once**: A key MUST go straight into a Key Vault that holds only keys of tools.
  It MUST NOT be kept in the draft, the stored state of the page or the browser.
- **FR-003 Never shown**: No page and no request MUST return a key, also not a part of it or its length. The console
  MUST show only whether there is one, who entered or replaced it, and when.
- **FR-004 Replace and delete**: An editor MUST be able to replace and delete a key of each server that has
  one, also if its sign-in was changed to none. This MUST work from the next
  call on, without a new version, and the page MUST say so before the editor confirms. Before it deletes a key, the
  page MUST name the agents of the live version that use it. After that, every call that needs it MUST be refused at once.
- **FR-005 Unused keys**: No key MUST stay without an editor being able to find and delete it. If an editor cancels
  while adding a server, a key entered in these steps MUST be deleted, unless the editor's draft or the live version uses it. Every other key whose server isn't in the editor's
  draft MUST be in the list "Keys without a server", with only the name of the server, who entered
  it and when, and **Delete**. One sentence above the list MUST say that a draft of somebody else may need a key. No such key is deleted by itself.
- **FR-006 Roles**: Only editors MUST be able to enter, replace or delete a key. The server MUST check the role for
  each request, and a refused attempt MUST be recorded.

**Use a key**

- **FR-007 Gateway only**: Only the gateway MUST add the key. The agent, the runtime, the model and the trace MUST
  NOT get it.
- **FR-008 Bound to the address**: A key MUST be sent only to the exact address it was entered for. If the address
  changes, the editor MUST enter the key again.
- **FR-009 Protected connection**: A server with a key MUST follow the same rules as any other server: public HTTPS
  addresses, checked right before each connection, no redirects, and limits for time and size. Reading the key and the
  call together MUST end within the 10 seconds that a call has today.
- **FR-010 Client credentials**: Moved to an issue of its own (Q9). The number isn't used again.
- **FR-011 Repeated keys**: If an answer, a description or an error of a server that is called with a key contains this
  key, it MUST NOT reach an agent, a page, a version or a log. Exception: if a server is used without a sign-in, no key is
  read, so a key that it got earlier isn't recognised in its answer.
- **FR-012 Existing checks**: All checks of a call stay: published version, security blocks, a changed tool, and
  tools that only read.

**States**

- **FR-013 Key refused**: If a server refuses the key, the list of servers and the **Tools**
  tab MUST say **Key refused** and what to do. If there is no key, they MUST say **Key missing**.
- **FR-014 Agent**: If a key is refused or missing, the agent MUST say that it can't look this up right now, and MUST
  NOT name the reason.

**Versions and environments**

- **FR-015 Only the name**: A version, a draft, an exported file, a log, an audit record and a prompt MUST have at most
  the kind of sign-in and the name of the key. The exception in FR-011 applies here too.
- **FR-016 Own key**: Each environment MUST use its own key for the same version. The address
  of the server is the same in each environment.
- **FR-017 Named before publishing**: Before publishing, the page MUST name each server whose key is missing in this
  environment. The page MUST offer publishing only after the editor confirmed it.
- **FR-018 Existing versions**: Versions and drafts without a sign-in MUST stay valid and behave as before. A call to a
  server without a sign-in MUST NOT read the Key Vault, so a failure of it stops only tools that need a key.

**Audit and protection**

- **FR-019 Audit**: Entering, replacing and deleting a key MUST be recorded with the person, the time, the server and
  the result, never with the key. A change of the header name MUST be recorded as well. Without the record, nothing MUST change. The page MUST show next to the server who last
  entered or replaced the key, and when. The record
  of a call stays as it is today.
- **FR-020 Second Key Vault**: The Key Vault for tools MUST be separate from the one of the platform and reachable only
  by a private connection. Only the gateway's application MUST be able to read or write its keys. When it
  is switched on, the plan for `int` MUST show only additions.
- **FR-021 Setting**: An environment setting of its own MUST decide whether servers may have a sign-in. It MUST be
  off in every environment. Without it, the plan of Terraform MUST show no change. While it is off, no key can be entered and every call that needs one is refused. Servers
  without a sign-in work as before, with the setting on and off.
- **FR-022 Review**: An independent agent MUST review the security of the design before it is approved, and of the
  built code before it is switched on in `int`. It MUST answer: whether anybody can read a key again, in the console, a log,
  an error, a trace or the plan of Terraform; whether a key can reach another address than its own, also after a
  redirect or a change of the address; whether a tester, a caller, the text of an agent or an answer of a server can
  cause any of this; and who can read the new Key Vault. The findings and what was done about them go into
  `research.md`, the pull request and #297.
- **FR-023 Use without a mouse**: Every step MUST work by keyboard and at 320 px. Results and problems MUST be
  announced to screen readers, and no state MUST be shown by colour alone.

### Key Entities

- **Sign-in of a server**: The kind and the name of the key. It is part of the version.
- **Key of an environment**: The secret value, for one server in one environment. It is only in the Key Vault
  for tools.
- **Details of a key**: For which address it was entered, by whom and when. They have no part of the key.

## Success Criteria

### Measurable Outcomes

- **SC-001**: An editor adds a server with a key, allows one tool and gives it to an agent within four minutes,
  without a deployment.
- **SC-002**: In tests with a marked key, it doesn't appear in a version, a draft, a file, a log, an
  audit record, a prompt, a trace, a page or an answer to the runtime. The exception in FR-011 isn't part of these tests.
- **SC-003**: After a key was replaced, the next call uses the new one in every test.
- **SC-004**: In tests, every attempt to send a key to another address, or to enter, replace or delete one without
  the editor role, is refused.
- **SC-005**: In tests, a refused and a missing key each show their state, and the agent says by text and by voice that it
  can't look this up right now.
- **SC-006**: Without the setting, the plan of Terraform has no change in any environment. With it, the plan for `int` adds
  resources, adds the setting to the console, and deletes or replaces nothing.
- **SC-007**: A version from before this feature loads, publishes and answers as before.

## Assumptions

- One server has one key in each environment, as decided in #719.
- Every editor may enter keys for now. Approval by a second person comes before production (#719, #355).
- Replacing works at once, as decided in #719. It is the one change of a server that needs no publishing.
- An editor can't check in the console that a key only allows reading. The page advises to use a key that can
  only read. Tools that change data stay refused (#723).
- A deleted key can be restored by an administrator of Azure for 30 days, as in the existing Key Vault. The page advises
  to make a leaked key invalid at the customer's system too.
- States are checked when an editor opens the dialog or the **Tools** tab, as in #723. Nothing warns before a key
  expires.
- [#771](https://github.com/PerfectThymeTech/allegro/issues/771) brings servers with their address into the exported file.
  This feature adds only the kind of sign-in and the name of the key. User Story 5 needs #771 to be merged.
- The setting is turned on in `int` by a later change, after the second review.
- This feature has at most 650 new lines of product code.

## Out of Scope

- OAuth with a client ID and a secret (client credentials). By decision of the maintainer (Q9) it becomes an issue of its
  own, which builds on this feature.
- Servers inside a private network, a sign-in as the caller, and tools that change data
  ([#170](https://github.com/PerfectThymeTech/allegro/issues/170)).
- Client certificates, signed assertions, more than one key for a server, and a reminder before a key expires.
- An own address of a server for each environment
  ([#778](https://github.com/PerfectThymeTech/allegro/issues/778)).
- A record of each call that says whose key it used.
- Checking who the caller is ([#731](https://github.com/PerfectThymeTech/allegro/issues/731), #761).
