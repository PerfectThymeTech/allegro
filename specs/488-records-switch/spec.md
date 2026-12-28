# Feature Specification: int · Switch conversation records on, with a way back

**Feature Branch**: `copilot/feature-switch-conversation-records-on`

**Issue**: #488

**Created**: 2026-12-28

**Status**: Draft

**Input**: [int · Switch conversation records on, with a way back](https://github.com/PerfectThymeTech/allegro/issues/488): let the owner of `int` switch conversation records on, try the pages that need them, and switch them off again with one value.

```sdd-scope
{
  "repair": false,
  "expected": "The owner of an environment provisions the storage for conversation records with one value and starts or stops recording with a second one; stopping changes only the runtime and deletes nothing",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "The owner of an environment gets a new value, and the console shows recorded conversations once both values are on"},
    "intentChanged": {"value": "yes", "fact": "Today one value creates the storage and starts recording together, and taking it out gives a plan that fails"},
    "interaction": {"value": "no", "fact": "No page changes; the console already shows records or says that they aren't available"},
    "interface": {"value": "yes", "fact": "The environment file gets one new optional value, and the existing value now needs it"},
    "data": {"value": "yes", "fact": "The stored format and expiry stay the same, but stored records now stay in place while recording is off"},
    "access": {"value": "yes", "fact": "The runtime's existing role on the one container is now granted by the storage value, also while nothing is recorded"},
    "security": {"value": "yes", "fact": "The storage and its access can exist without recording; the role, its actions and its single-container scope stay the same"},
    "privacy": {"value": "yes", "fact": "It makes recording possible in int, with made-up data only; records hold no conversation content"},
    "breaking": {"value": "yes", "fact": "The existing value alone is refused; no checked-in environment sets it to true"},
    "destructive": {"value": "no", "fact": "Switching recording off deletes nothing, and the storage stays protected against deletion"},
    "irreversible": {"value": "yes", "fact": "Recording can be switched off, but the protected storage can't be removed with a value, and runtime images from before 193448c can't read all stored records"}
  }
}
```

Acceptance scenarios: new cases for the four combinations of the two values, switching off and on again after an apply, a value of the wrong kind, and environments other than `int`, listed under the user stories below.

Visual decision: no page changes. The runbook reads in the order switch on, check, switch off, go back, and starts with one table of the four combinations of the two values and what each does.

Diagram decision: not required

## Clarifications

### Session 2026-12-28

Q1 and Q2 were decided by Copilot, in the maintainer's local Allegro Project, under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), and [posted from the account of @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972). They aren't his personal decisions.

- Q: When must another person have done the independent privacy and security reviews of conversation records? → A: Before `int` is switched on, an independent review agent that had no part in the design does both reviews. The result is recorded in [#287](https://github.com/PerfectThymeTech/allegro/issues/287) against the exact revision. The reviews by another person are due before other people or real callers use an environment with records. (Q1, [source](https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972))
- Q: May an environment other than `int` have the storage for records while recording is off? → A: No. The check refuses both values outside `int`. (Q2, [source](https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972))
- Q: Does the agent's review come before the storage value or before the recording value? → A: Before the first of the two, because the storage value already grants access and can't be taken back. (agent decision Q3)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch records on (Priority: P1)

The owner of `int` sets two values, deploys, holds a conversation in Test Lab and sees it under Conversations and in the numbers of the Overview.

**Why this priority**: Both pages are finished, but nobody can try them.

**Independent Test**: Compare the planned changes for each combination of the two values with those of today.

**Acceptance Scenarios**:

1. **Given** both values are missing or `false`, **When** the owner plans a deployment, **Then** the plan is exactly the one of today.
2. **Given** only the storage value is `true`, **When** the owner plans, **Then** the plan adds the container with its index, the procedure that reads the order of text turns, the runtime's role with its assignment, and the alert on lost records. The runtime doesn't record.
3. **Given** both values are `true`, **When** the owner deploys, **Then** the runtime records, and it starts only after the storage and its access exist.
4. **Given** recording is `true` without the storage, **When** the owner plans, **Then** the plan is refused with a message that names both values.

### User Story 2 - Switch records off and on again (Priority: P1)

The owner stops recording with one value, and later continues.

**Why this priority**: Without a way back, nobody should switch records on.

**Independent Test**: Apply with both values on, take recording back, and compare the plan. Then switch it on again.

**Acceptance Scenarios**:

1. **Given** both values were applied, **When** recording goes back to `false`, **Then** the plan changes only the runtime app, and deletes nothing.
2. **Given** recording was switched off, **When** someone opens Conversations or the Overview, **Then** the page says that the data isn't available, as it does today.
3. **Given** recording was switched off, **When** the owner switches it on again, **Then** the earlier conversations that haven't expired are back.
4. **Given** the storage was applied, **When** the owner takes the storage value back, **Then** the plan is refused, because the storage is protected against deletion.

### User Story 3 - Keep the other environments off (Priority: P1)

Only `int` may have the storage or record.

**Why this priority**: Real callers need the latency comparison and the reviews by another person first. The storage can't be taken back, so nobody should create it by accident.

**Independent Test**: Run the check of the environment files with each value on, in `int` and in another environment.

**Acceptance Scenarios**:

1. **Given** an environment other than `int`, **When** its file sets either value to `true`, **Then** the check of the environment files fails and names the file.
2. **Given** `int`, **When** its file sets both values to `true`, **Then** the check passes.
3. **Given** a deployed environment, **When** the check after the deployment finds a value of the wrong kind, recording without storage, either value on outside `int`, or a runtime setting that differs from the file, **Then** it fails.

### Edge Cases

- Records expire while recording is off, by the same rule as today: 30 days for test conversations and 90 for others, counted from the last write. Switching off doesn't stop the expiry.
- Conversations held while recording is off are missing afterwards and aren't added later. The numbers of the Overview are lower for that time.
- A conversation that is open when the runtime restarts may lose its last records. The runtime counts these losses today.
- The storage exists, but the runtime doesn't record: the alert exists and stays quiet.
- A value is `null`: it counts as missing.
- Someone goes back to an image from before `193448c`: it can't read all records. The runbook names the oldest image to go back to.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: An environment MUST have an optional value for the storage of conversation records, off by default. It alone MUST control the container with its index, the procedure, the runtime's role with its assignment, and the alert.
- **FR-002**: The existing value for recording MUST only control whether the runtime records. It MUST NOT add, change or remove any storage, access or alert.
- **FR-003**: Recording without storage MUST be refused before anything changes, with a message that names both values.
- **FR-004**: When recording is on, the runtime MUST start only after the storage and its access exist.
- **FR-005**: Switching recording off MUST change only the runtime app and delete nothing. Switching it on again MUST show the stored records that haven't expired.
- **FR-006**: With both values missing or `false`, the plan MUST be the same as today.
- **FR-007**: The storage, its access and the alert MUST stay protected against deletion. The runtime's access MUST stay limited to the one container, with the same permitted actions.
- **FR-008**: The check of the environment files MUST allow both values in `int` and refuse each of them in every other environment.
- **FR-009**: The check after a deployment MUST fail for values of the wrong kind, for recording without storage, for either value on outside `int`, and for a runtime that doesn't match the file.
- **FR-010**: The runbook MUST say, in this order, how to switch on, check, switch off and go back. It MUST name the oldest runtime image to go back to, and keep the parts on errors and restoring. Every other document that says that no environment can have records on MUST be corrected.
- **FR-011**: The runbook MUST say that the latency comparison is due before real callers use an environment with records, and not before `int` with made-up data. See [Changed commitments](#changed-commitments).
- **FR-012**: The runbook MUST name both rounds of independent privacy and security reviews with their due dates, and say openly that an agent does the first one. The first round MUST be the first step of switching on, before either value is set.
- **FR-013**: This change MUST NOT switch anything on: no environment file sets either value, and nothing is deployed.

### Changed commitments

| Commitment | Today | With this feature | Owner and due date |
| --- | --- | --- | --- |
| Latency comparison on Windows and Linux and with two replicas (SC-003 of [118](../118-conversation-records/spec.md)) | Before records are first switched on anywhere | For `int` with made-up data and one person: not needed first. Everywhere else: unchanged | @marvinbuss, in [#287](https://github.com/PerfectThymeTech/allegro/issues/287), before real callers |
| Records are off in every checked-in environment (FR-036 of 118) | Includes `int` | `int` may have them on. Every other environment stays off | @marvinbuss switches `int` on in a separate change |
| Independent privacy and security reviews (SC-011 of 118, and the deferral in [350](../350-record-turn-latency/gates.md)) | Before records are first switched on anywhere | For `int` with made-up data and one person: an independent review agent that had no part in the design reviews privacy and security before either value is set. Everywhere else: another person, before other people or real callers use an environment with records | @marvinbuss, in [#287](https://github.com/PerfectThymeTech/allegro/issues/287). He records the agent's result against the exact revision, and names the other person |

### Key Entities

- **Storage value**: whether the environment has the storage for records, with its access and alert. Once applied, it stays on.
- **Recording value**: whether the runtime records. It can change at any time and needs the storage value.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner can switch recording off and on again by changing one value each time, with no deleted resource and no failed plan.
- **SC-002**: All four combinations of the two values, and switching off after an apply, give the expected result in automated tests.
- **SC-003**: With both values missing, the plan shows 0 differences from the one before this change.
- **SC-004**: 0 environments have records on after the merge.
- **SC-005**: Someone who hasn't used records before can switch them on, check them and switch them off with the runbook alone.

## Out of scope

- Any change of the runtime, the console, or the stored records.
- The values in the file of `int`. The maintainer sets them in a separate change.
- The independent reviews themselves, the latency comparison and its enforcement ([#287](https://github.com/PerfectThymeTech/allegro/issues/287)).
- Any deployment.
- Removing the storage again.

## Assumptions

- No environment has records today: the issue says that the plan of `int` on 2026-12-28 had none to delete. So nothing has to be moved.
- `int` holds only made-up data, and one person uses it.
- `193448c` is the first commit whose runtime reads all records of today, because it added the waiting times that older runtimes refuse. The plan checks this against the later changes.
- The storage costs money only for what is stored and read.
