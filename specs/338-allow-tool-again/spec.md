# Feature Specification: Allow a tool again after it was turned off, removed or changed

**Feature Branch**: `copilot/feature-allow-tool-again`

**Issue**: #338

**Created**: 2026-12-30

**Status**: Draft

**Input**: [Let editors allow a tool again after it was turned off, removed or changed](https://github.com/PerfectThymeTech/allegro/issues/338): publishing a tool again allows it again, and a block that was set for security reasons stays until a manager lifts it.

**Observed today**: publishing a revision in which a tool is off, removed or changed also stores a permanent block. Turning the tool on again and publishing doesn't remove that block, and there is no way to lift it. The agent's calls are refused without an explanation in the console.

**Expected**: what is published decides which tools an agent can use. Only a block set through the security interface outlasts publishing, and a manager can lift it with an audited action.

```sdd-scope
{
  "repair": false,
  "expected": "An editor allows a tool again by publishing it again, and a block set for security reasons stays until a manager lifts it",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors can use a tool again after publishing, and managers get an action that lifts a block"},
    "intentChanged": {"value": "yes", "fact": "The documentation says today that publishing blocks a tool for good; this feature ends that"},
    "interaction": {"value": "yes", "fact": "Two warnings in the Studio say that publishing blocks for good and would no longer be true"},
    "interface": {"value": "yes", "fact": "The security interface gets a read of the current blocks and an action that lifts a block"},
    "data": {"value": "yes", "fact": "Publishing adds nothing to the stored blocks any more, and the audit records get a new kind of entry for a lifted block"},
    "access": {"value": "yes", "fact": "Tools that stay refused today can be used again after publishing or after a block is lifted"},
    "security": {"value": "yes", "fact": "A rule that permanently refuses tool calls is replaced by the check against the published revision, and blocks can be lifted"},
    "privacy": {"value": "no", "fact": "Logs and audit records keep holding identifiers and outcomes only"},
    "breaking": {"value": "no", "fact": "Stored permission records stay readable, and setting a block works as before"},
    "destructive": {"value": "no", "fact": "Lifting a block deletes no content, and the block can be set again"},
    "irreversible": {"value": "no", "fact": "Every change can be undone by publishing or by setting the block again"}
  }
}
```

Acceptance scenarios: new cases for allowing again, changing, refusing at once, keeping blocks and lifting them, listed under the user stories below. They replace one acceptance criterion of the issue: a conversation that started before a tool was changed may still make calls that fit both the old and the new settings (Q1).

Visual decision: no page gets a new element or another structure. Two existing warning sentences go away (Q3).

Diagram decision: required. The documentation of tool permissions shows how publishing, a security block and lifting it decide about a call.

## Clarifications

### Session 2026-12-30

- Q: May a conversation that started before a tool's constraints or actions changed still make calls that both the old and the new settings allow? → A: Yes. Only calls that fit both work. This replaces the issue's criterion for changed tools. Tools that are off or removed are refused at once. (Q1, covers FR-004 and User Story 2; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063))
- Q: Should managers also get a way to read all current blocks together with their version? → A: Yes. One read in the security interface, for managers only. (Q2, covers FR-006; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063))
- Q: Should this issue remove the two Studio warnings that say publishing blocks a tool for good? → A: Yes. Only the two sentences go away. The display of blocks stays as it is. (Q3, covers SC-004; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063))
- Q: Who reviews the design for security? → A: An independent review agent that has no part in the design or the code, before the plan is approved. @marvinbuss starts that review and records the result on the pull request. It isn't a review by the owner. The review by people stays due before anybody else gets access, before tools are switched on for real data and before any other environment. (Q4, covers Assumptions; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063))
- Q: How long is the audit record of a lift kept? → A: As long as that of setting a block. The draft of this spec said "permanent", but audit records have a reviewed retention period. (agent decision Q5)
- Q: Does the audit record say which blocks were lifted? → A: Yes. It names the lifted tools, connections and assignments by their identifiers, in the same three lists as the request. This overturns the agent decision Q6 after the [independent security review](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216907976). (Q6, covers FR-007; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216930193))
- Q: What has to hold while an earlier version runs beside this one, or after going back to it? → A: Tests show that no call gets through because of it and that no block or record is lost. The runbook says what to do before going back. (Q10, covers FR-008, FR-011 and SC-005; [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216930193))

## User Scenarios & Testing *(mandatory)*

"Published revision" is the configuration that is live now. "Security block" is an entry set through the security interface, or any block stored before this change.

### User Story 1 - Allow a tool again (Priority: P1)

An editor turns a tool off, publishes, turns it on again later and publishes. The agent can use it.

**Why this priority**: this is the dead end that the issue describes.

**Independent Test**: publish with a tool off, publish with it on again, and let the agent call it.

**Acceptance Scenarios**:

1. **Given** a tool that was turned off by publishing, **When** an editor publishes a revision that assigns and enables it, **Then** the agent can use it as configured.
2. **Given** a tool that was removed from an agent or from the configuration by publishing, **When** an editor adds it again and publishes, **Then** the agent can use it as configured.
3. **Given** a connection that was turned off by publishing, **When** an editor turns it on again and publishes, **Then** the tools that use it work again.
4. **Given** a conversation that started while the tool was allowed, **When** the tool is turned off and later allowed again, **Then** that conversation can use it again too.
5. **Given** a conversation that started while the tool was off, **When** the tool is allowed later, **Then** that conversation still can't use it, as today.

---

### User Story 2 - Change what a tool may do (Priority: P1)

An editor changes the input constraints or the actions of a tool and publishes. The agent uses the tool with the new settings.

**Why this priority**: an ordinary correction blocks the tool for good today.

**Independent Test**: publish changed constraints, then make one call that fits them and one that doesn't.

**Acceptance Scenarios**:

1. **Given** only the constraints changed, **When** a conversation starts after publishing, **Then** calls that fit the new constraints work and others are refused.
2. **Given** an action was removed and another stayed, **When** this is published, **Then** the action that stayed works and the removed one is refused.
3. **Given** a conversation that started before the change, **When** it calls the changed tool, **Then** a call that fits both the old and the new settings works, and every other call is refused at once.

---

### User Story 3 - Keep a security block (Priority: P1)

A manager blocks a tool for security reasons. Publishing never undoes it, and a manager can lift it when the reason is gone.

**Why this priority**: allowing tools again must not weaken a security decision.

**Independent Test**: set a block, publish the tool again, see that calls are refused, lift the block and see that they work.

**Acceptance Scenarios**:

1. **Given** a security block on a tool, a connection or an action of an agent, **When** an editor publishes any revision, **Then** the block stays and every call that it covers is refused.
2. **Given** a security block, **When** a manager lifts it, **Then** the calls that the published revision allows work, and an audit record names who lifted which blocks, when and with which outcome.
3. **Given** a security block on a tool that is off in the published revision, **When** a manager lifts the block, **Then** the tool stays refused until it is published as on.
4. **Given** a block stored before this change, **When** it is read after the change, **Then** it counts as a security block and a manager can lift it.
5. **Given** a person who isn't a manager, or an outdated version of the blocks, **When** a block is to be lifted, **Then** nothing changes and the attempt is refused and audited, as for setting a block today.
6. **Given** blocks on tools, connections or actions, **When** a manager reads them, **Then** the answer holds their identifiers and the version that setting and lifting ask for. A person who isn't a manager gets no answer.

### Edge Cases

- A call is checked while a revision is published or a block changes: the call is checked again against the new state before it goes out, as today.
- The permission record is missing or can't be read: every call is refused.
- A tool points to another connection or destination than when the conversation started: calls from that conversation are refused, as today.
- A tool is no longer in the reviewed catalog: it stays refused, whatever is published or lifted.
- Two managers change blocks at the same time: the second one is refused and has to look at the current blocks first.
- A lift names something that isn't blocked: the whole request is refused and nothing changes, so that a typing error can't look like a success.
- A lift succeeds but its audit copy is late: the record is kept safely and delivered later, as for setting a block.
- Going back to the version before this change, or running it beside this one: stored blocks stay readable, and that version stores blocks again when somebody publishes. It can't read the audit record of a lift and leaves it as it is. More calls are refused then, never fewer.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 Publishing stores no blocks**: Publishing MUST leave the stored blocks exactly as they are. It MUST neither add nor remove one.
- **FR-002 Allowed again**: A tool that the published revision enables and assigns MUST be usable as configured, whatever earlier revisions said, unless a security block covers it.
- **FR-003 Refused at once**: Every call MUST be refused while the published revision has the tool off or removed, its connection off or removed, or the agent's assignment or the action removed. This MUST also hold for conversations that started before.
- **FR-004 Changed settings**: A conversation that starts after a change of constraints or actions MUST follow the new settings. A conversation that started before MUST be able to make only calls that fit both the settings at its start and the published ones.
- **FR-005 Security blocks stay**: Only the security interface MAY set a block that outlasts publishing.
- **FR-006 Lifting**: A manager MUST be able to lift chosen blocks on tools, connections and actions of agents with one separate action. It MUST ask for the same sign-in and the same proof of the current version as setting a block. No other action lifts a block. A manager, and nobody else, MUST be able to read all current blocks together with their version through the security interface. An editor still sees in the Studio what is blocked for an agent, as today.
- **FR-007 Audit**: Every lift MUST leave an audit record that nobody can change, that can be told apart from setting a block, that names the lifted tools, connections and assignments by their identifiers, and that is kept as long. The lift and its record MUST be stored together or not at all. Refused attempts MUST be audited too.
- **FR-008 Older blocks**: Blocks stored before this change MUST count as security blocks. No stored record is converted.
- **FR-009 Limits stay**: Only tools from the reviewed catalog can be allowed. A missing or unreadable permission record MUST refuse every call. Every decision stays on the server.
- **FR-010 Content of records**: Logs and audit records MUST hold identifiers and outcomes, never constraints, schemas or credential references.
- **FR-011 Documentation**: The configuration guide and the runbooks MUST describe the new rule, how to lift a block, and what to do before going back to an earlier version.

## Success Criteria *(mandatory)*

- **SC-001**: In tests, each of the ways that store a block today (tool off, tool removed, connection off, assignment removed, actions or constraints changed) can be undone by publishing once.
- **SC-002**: In tests, each case in FR-003 is refused with no stored block, both for a new conversation and for one that started before.
- **SC-003**: In tests, no publication changes a security block, and every lift has exactly one audit record.
- **SC-004**: The page texts and the documentation no longer say that publishing blocks a tool for good.
- **SC-005**: In tests, a permission record from before this change, a block that an earlier version stores next to a new one, and an audit record that a version doesn't know never let a refused call through, and none of them is lost.

## Assumptions

- "Manager" is the role that may set blocks today. It is the same role that edits and publishes in the console, because new roles are out of scope. An editor can therefore lift a block, but only on purpose, with the separate audited action and never by publishing.
- No environment runs tools yet: the deployed application starts with an empty reviewed catalog, so neither publishing nor lifting a block can allow a tool there. The security interface itself runs there, so a manager can reach the new read and the new action as soon as they are deployed.
- One person uses `int` today, with made-up data. The constitution allows a review agent to do the deferred reviews in this case (*One person in `int`*). The reviews by people stay due, as Q4 says.
- A trial of today's check against the published revision, without any stored block, refused all cases of FR-003. It allowed a call from an earlier conversation that fits both the old and the new constraints, which Q1 accepts.

## Non-Goals

- Changing how the Studio shows blocks, tools that write data (#170) and new roles.
- Telling old blocks from publishing apart from old security blocks.
- Switching tools on in any environment.
