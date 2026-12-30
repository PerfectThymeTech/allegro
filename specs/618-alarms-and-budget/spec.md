# Feature Specification: Alarms that can fire, and a warning before the cost limit

**Feature Branch**: `copilot/fix-alarm-dependency-failures`

**Issue**: #618

**Created**: 2026-12-30

**Status**: Draft

**Input**: [Two alarms can never fire, and the agreed cost limit has none](https://github.com/PerfectThymeTech/allegro/issues/618)

**Observed today**: two alarms look for text that the applications never write, so they stay silent whatever happens. Nobody is told when the cost of the models gets near the agreed 50 EUR a month. The automated tests check only that the alarms exist.

**Expected**: repeated failures of a dependency raise an alarm. The latency alarm, which has no agreed target, is gone. An environment that sets a cost limit for its models informs its operators at 80 % and at 100 %.

```sdd-scope
{
  "repair": false,
  "expected": "Repeated dependency failures of either application raise the alarm, the latency alarm no longer exists, and an environment with a cost limit for its models sends an e-mail at 80 % and 100 % of it",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators receive alarm and cost e-mails that never arrived before"},
    "intentChanged": {"value": "yes", "fact": "The latency alarm is removed, the dependency alarm reads another event, and a cost warning is new"},
    "interaction": {"value": "no", "fact": "No page, text or control of the applications changes"},
    "interface": {"value": "yes", "fact": "The environment file accepts a new optional cost limit, and the monitoring settings lose the latency threshold"},
    "data": {"value": "yes", "fact": "The definition of the latency alarm is deleted from the environment and its recorded state; no application data and no log line changes"},
    "access": {"value": "no", "fact": "No identity gets a new right"},
    "security": {"value": "no", "fact": "No sign-in, secret, network or trust boundary changes"},
    "privacy": {"value": "no", "fact": "The event has no content of calls, and the warnings go to the receivers who already get every alarm"},
    "breaking": {"value": "no", "fact": "The environment file of today stays valid and plans no cost warning"},
    "destructive": {"value": "yes", "fact": "The next deployment deletes the latency alarm of the environment, which the protected delivery blocks today and allows after this change"},
    "irreversible": {"value": "no", "fact": "An alarm holds no data and can be created again from the configuration"}
  }
}
```

Acceptance scenarios: new cases for the dependency alarm of each application, events that must not raise it, the removed latency alarm, and the cost warning with and without a limit, listed under the user stories below.

Visual decision: the existing diagram of the environment alerts in the monitoring runbook gets the cost warning as a further source that leads to the same receivers. It is read from left to right. No new diagram and no change on a page.

Diagram decision: not required

## Clarifications

### Session 2026-12-30

All answers and decisions are from
[this comment](https://github.com/PerfectThymeTech/allegro/pull/628#issuecomment-8218975194).

- Q1: Which of the three reasons of the event `test.alert` should raise the alarm? → A: Only
  repeated dependency failures (`dependency_failures`).
- Q2: Should the alarm fire at the first such event within 15 minutes? → A: Yes.
- Q3: May this pull request also let the protected deployment delete the latency alarm and a
  budget that is switched off? → A: Yes, for exactly these two objects, with tests.
- Decision 1: The budget counts only the account with the models, not the whole resource group.
  This replaces what the issue said first. The runbook says that other costs aren't watched.
- Decision 2: The amount belongs to the environment file and has no default. Without it, no
  budget is planned.
- Decision 3: The exception for the deletions stays separate from the one of pull request #594.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A failing dependency raises an alarm (Priority: P1)

An operator gets an e-mail when an application repeatedly can't reach something it depends on.

**Why this priority**: today such a failure goes unnoticed until a person reports it.

**Independent Test**: let each application write its real log line for repeated failures and apply the pattern of the alarm to it.

**Acceptance Scenarios**:

1. **Given** the line that the conversation runtime writes after three dependency failures in a row, **When** the pattern of the alarm is applied, **Then** it matches.
2. **Given** the same line of the management application, **When** the pattern is applied, **Then** it matches.
3. **Given** a successful event, a single failure, another event, or a `test.alert` for a late cleanup or slow answers, **When** the pattern is applied, **Then** it doesn't match.
4. **Given** one such line within 15 minutes, **When** the alarm is evaluated, **Then** it fires.
5. **Given** the deployed change, **When** a test alarm is sent, **Then** it reaches the receivers.

---

### User Story 2 - A warning before the cost limit (Priority: P2)

An operator gets an e-mail when the cost of the models in a month reaches 80 % and again when it reaches 100 % of the limit.

**Why this priority**: the limit is agreed, but today it depends on someone looking.

**Independent Test**: compare the planned infrastructure of an environment with a limit and of one without.

**Acceptance Scenarios**:

1. **Given** an environment file with a limit of 50, **When** the deployment is planned, **Then** it has one monthly budget of 50 that counts only the account with the models, with messages at 80 % and 100 % to the receivers of the existing alarms.
2. **Given** an environment file without a limit, **When** the deployment is planned, **Then** it has no budget.
3. **Given** a limit of zero or less, **When** the deployment is planned, **Then** it is refused with an explanation.
4. **Given** an environment with a budget, **When** its limit is taken out of the environment file, **Then** the protected deployment deletes the budget and nothing else.

---

### User Story 3 - No alarm without an agreed target (Priority: P3)

An operator no longer sees a latency alarm that can't fire.

**Why this priority**: an alarm that can't fire suggests a protection that isn't there.

**Independent Test**: list the planned alarms.

**Acceptance Scenarios**:

1. **Given** any environment, **When** the deployment is planned, **Then** it has no latency alarm and every alarm except the dependency alarm is unchanged.
2. **Given** an environment that has the latency alarm, **When** the protected deployment runs, **Then** it deletes that alarm. A plan that deletes any other alarm stays blocked.

### Edge Cases

- Both applications fail at the same time: one alarm covers both.
- A dependency stays away for a long time: an application writes the event at most once a minute for each kind of test.
- The month changes: the cost counts from zero again.
- The cost passes 100 %: everything keeps running.
- Other services of the environment get expensive: no e-mail comes, because the budget counts only the models.
- A later month begins: the budget goes on unchanged, and the plan has no change because of the date.
- An application changes the format of its event: a test fails before the change is merged.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The dependency alarm MUST react to the event `test.alert`, which both applications write, only with the reason `dependency_failures`, and MUST fire at the first such event within 15 minutes.
- **FR-002**: The latency alarm and its threshold MUST be removed. Every other alarm MUST stay as it is. The protected delivery MUST accept the deletion of this alarm and of a budget that is switched off, and of nothing else that it blocks today.
- **FR-003**: An environment file MUST be able to set a monthly cost limit for the account with the models. It has no default. Without it, no budget is planned.
- **FR-004**: With a limit, the receivers of the existing alarms MUST get an e-mail when the actual cost of the month reaches 80 % and 100 % of it.
- **FR-005**: The budget MUST only inform. It MUST NOT stop or limit anything.
- **FR-006**: An automated test MUST apply the pattern of the dependency alarm to a real log line of each application. It MUST fail with the pattern of today.
- **FR-007**: The runbooks MUST describe the changed alarm, the removed alarm and the cost warning, including how to switch it on and off, and that it doesn't watch any other cost.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The real line of each of the 2 applications matches the pattern of the dependency alarm; with the pattern of today, neither does.
- **SC-002**: With the environment file of today, the plan creates no budget, removes only the latency alarm and changes only the dependency alarm.
- **SC-003**: With a limit of 50, the plan has exactly one budget, for exactly one resource, with exactly two messages, at 80 % and 100 %.
- **SC-004**: After the deployment, one test alarm reaches the receivers.

## Scope and non-goals

- Out of scope: setting the limit in `int.tfvars.json`, which is a separate change, and the deployment, which the maintainer does.
- Out of scope: new events or log lines of the applications, a latency target, and anything that stops services because of cost.

## Assumptions

- The test alarm after the deployment is the existing test notification of the environment check. It proves that messages arrive; the automated test of FR-006 proves the pattern.
- "Reaches" means the actual cost so far, not a forecast.
- The limit is a number in the currency in which Azure bills the subscription. Whether that is EUR has to be checked before the limit is switched on.
- The account with the models is the one that the calls, the simulated callers and the judges use. The separate accounts of the private evaluation services, which `int` doesn't have, and the storage of evaluation aren't counted.
- Azure compares cost with the budget once a day, and its cost figures are 8 to 24 hours old. So an e-mail can come up to about two days after the limit was reached.
- Pull request #594 changes other infrastructure modules at the same time. Whichever is merged second adapts.
