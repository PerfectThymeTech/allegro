# Feature Specification: int · Let the console use the evaluation storage

**Feature Branch**: `copilot/feature-let-console-use-evaluation-storage`

**Issue**: #480

**Created**: 2026-12-28

**Status**: Draft

**Input**: [int · Let the console use the evaluation storage](https://github.com/PerfectThymeTech/allegro/issues/480): one value in the environment file switches Datasets, Judges, Simulated callers and Quality on, and removing it switches them off again.

**Observed behavior**: The four pages are finished, and `int` has empty storage for them. The console has neither access to that storage nor the setting that turns the pages on, and the checks refuse any attempt to add them. The pages say that they aren't set up.

**Expected behavior**: The owner of `int` sets one value and deploys. The four pages then work and keep their data in that storage. Without the value, everything is as today.

```sdd-scope
{
  "repair": false,
  "expected": "One value in the environment file of int gives the console the setting and the access that Datasets, Judges, Simulated callers and Quality need, and removing it takes both away without losing stored data",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Once the value is set, editors and testers can use four pages that say today that they aren't set up"},
    "intentChanged": {"value": "yes", "fact": "The storage was deliberately without access, setting and expiry; now an environment can choose all three"},
    "interaction": {"value": "no", "fact": "The pages exist and don't change; only whether they are set up does"},
    "interface": {"value": "yes", "fact": "The environment file accepts one new optional value, and the deployment can pass an existing setting to the console"},
    "data": {"value": "yes", "fact": "Runs, their conversations and results get an expiry of 30 days, and the stored run counter gets a mark that exempts it"},
    "access": {"value": "yes", "fact": "The console's identity can get read and write access to three document containers and one file container"},
    "security": {"value": "yes", "fact": "New data access for a workload identity, limited to single containers"},
    "privacy": {"value": "yes", "fact": "The pages store made-up conversations with the names of the editors who started or changed something"},
    "breaking": {"value": "no", "fact": "Without the value nothing changes, and no environment sets it with this change"},
    "destructive": {"value": "yes", "fact": "Once the value is set, stored runs and their audit records are deleted after 30 days"},
    "irreversible": {"value": "yes", "fact": "An expired run can't be restored; the setting and the access can be taken back at any time"}
  }
}
```

Acceptance scenarios: new cases for switching on, a missing value, `false`, switching off, switching on again, the runtime's access, the expiry with its exemption, and refused values, listed under the user stories below.

Visual decision: no page changes. The existing diagram "Empty evaluation storage" in the architecture document is updated and read from left to right: the selection of `int`, then the storage as today, then the console's access as a separate dashed part marked "only when switched on". At a glance, a reader sees that only the console gets access, and only through the switch.

Diagram decision: required

## Clarifications

### Session 2026-12-28

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/482#issuecomment-8144974552). They aren't personal decisions of the maintainer.

- Q: May the independent security and privacy reviews of this design wait until before the value is first set in `int`? → A: Yes. Both are deferred to #273 and stay due before the value is first set. Setting it is a separate change (Q1, FR-005, FR-008, FR-013)
- Q: May an expired audit record be written again when the same dataset, judge or caller is next changed? → A: Yes. Keep the behavior and document it (Q2, FR-008)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Switch the pages on (Priority: P1)

As the owner of `int`, I set one value and deploy. Then I can create a dataset, a judge and a simulated caller, run them and see the result on the Quality page.

**Why this priority**: Without it, no environment can use four finished pages.

**Independent Test**: Compare the planned deployment with and without the value. The live trial in `int` follows the maintainer's own change.

**Acceptance Scenarios**:

1. **Given** the value is `true`, **When** the deployment is planned, **Then** the console gets the address of the evaluation account and access to exactly the three document containers and the one file container.
2. **Given** the value is `true`, **When** the deployment is planned, **Then** the runtime gets no access to this storage and no new setting.
3. **Given** the value is `true`, **When** it is deployed, **Then** the new version of the console starts only after its access and the private connection exist.
4. **Given** an environment other than `int`, **When** its file selects this storage, with or without the value, **Then** it is refused before any deployment.
5. **Given** a value that isn't `true` or `false`, or any other extra key, **When** the file is checked, **Then** it is refused.

---

### User Story 2 - Nothing changes without the value (Priority: P1)

As the maintainer, I can merge this change without any effect on an environment.

**Why this priority**: The independent reviews in [#273](https://github.com/PerfectThymeTech/allegro/issues/273) are still open, so the pages must stay off.

**Independent Test**: Compare the planned deployment of every environment before and after this change.

**Acceptance Scenarios**:

1. **Given** the value is missing or `false`, **When** the deployment is planned, **Then** it is exactly the one of today: storage without access, setting or expiry.
2. **Given** the environment files in this repository, **When** they are checked, **Then** none of them sets the value.

---

### User Story 3 - Old runs disappear, the library stays (Priority: P1)

As the owner, I don't have to clean up old runs, and I never lose my datasets, judges and simulated callers.

**Why this priority**: The issue requires an expiry before runs are stored.

**Independent Test**: Check the expiry of each container in the planned deployment and the mark on the stored counter in a storage test.

**Acceptance Scenarios**:

1. **Given** the value is `true`, **When** a run was last changed 30 days ago, **Then** the run, its conversations and its results are deleted.
2. **Given** the value is `true`, **When** any time passes, **Then** datasets, judges, simulated callers and their versions and audio clips in use stay.
3. **Given** all runs have expired, **When** the next run starts, **Then** it gets the next number, not number 1.

---

### User Story 4 - Switch the pages off again (Priority: P2)

As the owner, I take the value out again. The pages say that they aren't set up, and nothing that I stored is lost.

**Why this priority**: The switch must be safe to undo, but it matters only after switching on.

**Independent Test**: Plan the deployment with the value, then without it, and compare.

**Acceptance Scenarios**:

1. **Given** the value was `true`, **When** it is removed or set to `false`, **Then** the setting, the access and the expiry go, and no storage is replaced or deleted.
2. **Given** the pages were switched off, **When** the value is set again, **Then** the stored library is back. Runs older than 30 days are deleted then.

### Edge Cases

- **Only the value is removed, not the whole storage selection.** Removing the whole selection proposes deleting the storage, as today. The documentation says so where it explains switching off.
- **While switched off, nothing expires.** Stored runs stay until the pages are switched on again.
- **A run near its 30th day.** Its conversations and results were stored before its last change, so they can disappear shortly before the run itself, by at most the time that the run took. The page then shows it as incomplete.
- **A run counter without the exemption.** It is still readable, and the next start adds the exemption.
- **An older version of the console.** It can't read a counter that has the exemption, so it can't start runs. The documentation names this limit.
- **Audio clips after switching off.** The console no longer deletes unused clips. The existing manual steps in the runbook apply.
- **An audit record that has expired.** The next change of the same dataset, judge or caller writes it again, with its old date and the editor's ID, and it stays for another 30 days. The documentation says so.

## Requirements *(mandatory)*

### Functional Requirements

**Switch**

- **FR-001 One value**: The storage selection of an environment holds the account name and, optionally, `enabled`, which is `true` or `false`. Any other key or value is refused.
- **FR-002 Off by default**: Without the value or with `false`, the planned deployment is exactly the one of today.
- **FR-003 Only int**: The selection is refused for every other environment, as today.

**When switched on**

- **FR-004 Setting**: The console gets `CALLER_EVALUATION_STORAGE` with the address of the evaluation account.
- **FR-005 Access**: The console's identity can read and write the three evaluation document containers and the one file container. Each grant covers one container. There is no account-wide role and no shared key.
- **FR-006 Runtime**: The runtime gets neither access nor the setting.
- **FR-007 Order**: The console's new version waits for the access and the private connection.
- **FR-008 Expiry**: Runs, tries of simulated callers, their conversations and results, and the audit records of evaluation are deleted 30 days after they were last written. An expired audit record may be written again when the same dataset, judge or caller is next changed.
- **FR-009 No expiry**: Datasets, judges, simulated callers, their versions and the run counter never expire.

**When switched off again**

- **FR-010 Undo**: The setting, the access and the expiry go. The storage and everything in it stay.

**Evidence and documentation**

- **FR-011 Proof**: Automatic checks prove that the plan without the value is unchanged, that the plan with it has exactly the expected additions, and that the counter keeps its exemption.
- **FR-012 Documentation**: The configuration guide, the evaluation runbook, the architecture document with its diagram, the security documents that say the storage has no access or expiry, and the check of the settings contract describe the switch, the expiry, how to switch off and the reviews that are due first.
- **FR-013 No activation**: No environment file sets the value with this change, and nothing is deployed from it.

### Key Entities

- **Storage selection**: The account name and the optional switch of one environment.
- **Library**: Datasets, judges and simulated callers with their versions. It stays.
- **Run records**: Runs, tries, conversations and results. They expire.
- **Run counter**: The last number given to a run. It stays, so that no number is used twice.
- **Audit record**: Who changed or started what and when, without content. It expires.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Changing one value in one file is enough to plan everything that the four pages need. The reviewed fingerprint is updated with it, as for every change of a setting.
- **SC-002**: The planned deployment of every environment in this repository is the same before and after this change.
- **SC-003**: With the value, the plan adds exactly four grants, all for the console's identity and each for one container, and one setting.
- **SC-004**: Taking the value out plans no deletion or replacement of any storage.
- **SC-005**: Every tested wrong value and every environment other than `int` is refused before a deployment.
- **SC-006**: In a test, the run counter keeps its exemption from the expiry after the first and every later start.

## Assumptions

- The maintainer sets the value in `int` and updates the fingerprint in a separate change, after the reviews recorded in [#273](https://github.com/PerfectThymeTech/allegro/issues/273). These include the security and the privacy review of this design.
- Only made-up data is stored. `int` stays a test environment.
- The run counter is the only record next to the runs that has to stay. All others there belong to one run or one try.
- The 30 days count from the last time a record was written.

### Out of scope

- The change of the environment file of `int` and its fingerprint.
- The quality gate, and the controls for real data from [#273](https://github.com/PerfectThymeTech/allegro/issues/273) and [#252](https://github.com/PerfectThymeTech/allegro/issues/252).
- Any change of the pages, and any deployment.
