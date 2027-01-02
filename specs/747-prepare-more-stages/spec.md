# Feature Specification: Prepare more stages and share what can be shared

**Feature Branch**: `copilot/prepare-more-stages`

**Issue**: #747

**Created**: 2027-01-02

**Status**: Draft

**Input**: [Prepare more stages and share what can be shared](https://github.com/PerfectThymeTech/allegro/issues/747)

**Observed today**: there is one stage, `int`. Another one would need its own copy of everything, because the checks refuse a state account that two stages name, and a stage can only use name zones that it creates itself. No document says what stages may share, what each one costs or what fails together. The existing runbook describes how `int` was built, not who has to do what for a new stage and how long it takes.

**Expected**: a decision for each resource is written down with its reason, cost and effect of a failure. A stage can use a shared state account and shared name zones by filling in values, and `int` stays exactly as it is. One checklist leads through a new stage, and an example file for `tst` passes the checks. No stage is created.

```sdd-scope
{
  "repair": false,
  "expected": "A checked example stage names a shared state account and shared name zones through values, int plans no change, and one document and one checklist cover a new stage",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Maintainers get new values for the file of a stage, a document and a checklist"},
    "intentChanged": {"value": "yes", "fact": "The checks refuse a shared state account today and will accept it where it is allowed"},
    "interaction": {"value": "no", "fact": "No page, text or control of the applications changes"},
    "interface": {"value": "yes", "fact": "The file of a stage gets optional values for a shared state account and for shared name zones"},
    "data": {"value": "no", "fact": "No stored data, retention or format changes, and the state of int stays where it is"},
    "access": {"value": "yes", "fact": "A later stage that shares needs rights on resources of another stage; this feature describes and prepares them but grants none"},
    "security": {"value": "yes", "fact": "Shared name zones let the deployment of one stage change names that another stage uses, so the boundary between stages has to be decided"},
    "privacy": {"value": "no", "fact": "No personal data, conversation or recording is shared between stages"},
    "breaking": {"value": "no", "fact": "The file of int stays valid without the new values"},
    "destructive": {"value": "no", "fact": "No resource is deleted, replaced or moved"},
    "irreversible": {"value": "no", "fact": "Only documents, checks and optional values are added, and no stage uses them yet"}
  }
}
```

Acceptance scenarios: new cases for a stage with shared and with its own resources, the unchanged stage `int`, the example stage and the refused combinations, listed under the user stories below.

Visual decision: the document gets one picture that shows, from left to right, the stages and which resources they share or have alone. No page changes.

Diagram decision: required

## Clarifications

### Session 2027-01-02

Answers by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/765#issuecomment-8307830708) to the list M747A:

- Q: Which stages may keep their Terraform state in a shared account, and in whose? → A: Test stages such as `tst` share the account of `int`. Production gets its own (Q1, FR-007).
- Q: Which stages may share the private DNS zones of `int`? → A: Test stages such as `tst` share the zones of `int`. Production gets its own (Q2, FR-008).
- The three assumptions of the list are right. The two prices go into the document, because they decide what is worth sharing (FR-001).
- The limit is firm: at most 200 new lines of Terraform without its tests, and one document with one checklist. If more is needed, the values for the shared state account are left out first. The lines for each file are counted in a trial before the approval (SC-005).

Settled by the agent, for confirmation with the approval:

- Q: How does a stage name the shared zones? → A: With one value, the place where all of them are. So a stage can't name only some of them (agent decision Q3).
- Q: Who creates the storage areas and the rights for a stage that shares the state account? → A: The owner of the account, through values in its own file. The stage that shares then needs no right to manage the account of `int`, and nothing that exists in `int` gets a new place in the plan (agent decision Q4).
- Q: May the example name anything real? → A: Only the shared resources of `int`, because every test stage uses exactly these. So the checks can prove that they are right (agent decision Q5).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Know what stages share (Priority: P1)

A maintainer opens one document and sees for each resource whether the stages share it, and what follows from that.

**Why this priority**: the other parts follow from these decisions.

**Independent Test**: compare the list in the document with the resources that a stage consists of, and check that every row answers all four questions.

**Acceptance Scenarios**:

1. **Given** the document, **When** a maintainer looks up a resource of a stage, **Then** it says whether it is shared, why, what it costs for each stage in a month, and what happens to the other stages if it fails.
2. **Given** a cost in the document, **When** a maintainer reads it, **Then** the region, the date and what isn't included are stated.
3. **Given** the move of a version between stages (#721), **When** a maintainer reads the document, **Then** it says what moves, what stays in each stage and what a new stage needs before a version can move there.

---

### User Story 2 - Share through values (Priority: P1)

A maintainer describes a stage that uses an existing state account and existing name zones by filling in values, without changing code.

**Why this priority**: this is what makes a further stage quick and avoids paying twice.

**Independent Test**: plan an example stage with and without the values, and compare the plan of `int` before and after the change, all without access to Azure.

**Acceptance Scenarios**:

1. **Given** a stage that names a shared state account, **When** it is planned, **Then** it creates no state account and uses storage areas for its state and its plans that no other stage uses. The owner of the account creates these areas and the rights on them by naming the stage in its own file.
2. **Given** a stage that names shared name zones, **When** it is planned, **Then** it creates no zones, links its own network to the shared ones, and its private connections use them.
3. **Given** a stage without these values, **When** it is planned, **Then** it creates its own state account and zones as today.
4. **Given** the file of `int`, **When** it is planned after this change, **Then** nothing is added, changed, moved or deleted.
5. **Given** two stages that name the same storage area or the same place for a state, **When** the checks run, **Then** they refuse it and say why.
6. **Given** a stage that shares something that isn't allowed for it, **When** the checks run, **Then** they refuse it and say why.

---

### User Story 3 - Set up a stage without asking (Priority: P2)

A person who has never set up a stage follows one checklist from the first value to the finished check.

**Why this priority**: it makes a new stage a matter of hours.

**Independent Test**: a reader who didn't write the checklist goes through it with the example file and notes every point where something is missing.

**Acceptance Scenarios**:

1. **Given** the checklist, **When** a person follows it, **Then** every step says what to fill in or do, who does it, what it needs from earlier steps, how long it takes and how to see that it worked.
2. **Given** a duration that nobody has measured, **When** it is shown, **Then** it is marked as an estimate.
3. **Given** a feature that is allowed only in `int` today, **When** a person fills in the file of a new stage, **Then** the checklist says that it stays off there and what has to happen first.

---

### User Story 4 - A checked example (Priority: P2)

A maintainer starts a new stage from an example that is known to be valid.

**Why this priority**: an example that isn't checked gets out of date.

**Independent Test**: run the checks with the example, then with one wrong value in it, and try to select it for a deployment.

**Acceptance Scenarios**:

1. **Given** the example files for `tst`, **When** the checks run, **Then** they accept them.
2. **Given** a change that makes the example invalid, **When** the checks run on a pull request, **Then** they fail.
3. **Given** the example, **When** somebody selects `tst` for a deployment, **Then** it is refused before anything reaches Azure.

### Edge Cases

- The stage that owns a shared resource is taken down: the document says what has to happen for the others first.
- A stage that shares is taken down: only its own entries, link and storage areas are affected, never the shared resource.
- The shared state account can't be reached: running stages go on, but no stage that uses it can be deployed.
- Shared name zones fail or are changed wrongly: the document says which stages lose the connection to their data, secrets and models.
- A file can't name only some of the shared zones, because one value stands for all of them.
- A stage gets a private connection for its logs one day: these connections use the same names in every stage, so the last one would redirect the logs of all stages that share the zones. No stage has one today. The document says that such a stage needs its own zones first.
- Two stages use the same address range: this is allowed, because their networks are never connected.
- Two stages get the models from the same subscription: they could take quota from each other, so each stage keeps its own subscription.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A document MUST say for each resource of a stage whether it is shared, why, what it costs for each stage in a month, and what happens to the other stages if it fails. It MUST state the two prices that decide what is worth sharing: the name zones, and the storage for the state. It MUST check each proposal of the issue against the constitution, the costs and the security of each stage.
- **FR-002**: The file of a stage MUST accept a shared state account as optional values. The stage then MUST have its own storage areas for state and plans, and rights only on these. The file of the stage that owns the account MUST accept optional values that create these areas and rights for the other stage.
- **FR-003**: The file of a stage MUST accept a complete set of shared name zones as optional values. The stage then MUST create only the links to its own network.
- **FR-004**: Without these values, a stage MUST get its own state account and name zones as today.
- **FR-005**: The plan for `int` MUST show no change, and the file of `int` MUST stay valid as it is.
- **FR-006**: The checks MUST refuse two stages that use the same place for their state, shared resources that don't belong to the owner that the stage names, and sharing that the decisions don't allow for that stage. Shared zones MUST always be the complete set. All other rules about names that only one stage may use MUST stay.
- **FR-007**: Only test stages MAY share a state account, and only the one of `int`. Production MUST have its own.
- **FR-008**: Only test stages MAY share name zones, and only the ones of `int`. Production MUST have its own.
- **FR-009**: Network, models, database, storage, secrets, identities and logs MUST stay separate for each stage. Images MUST be the same for every stage.
- **FR-010**: One checklist MUST give, in order, every step for a new stage with the values, the person responsible, the duration and the proof that it worked. It MUST include the rights that sharing needs and who grants them.
- **FR-011**: Example files for a stage `tst` MUST pass the same checks as a real stage, on every pull request. They MUST hold no real identifier except those of the shared resources of `int`, and no deployment may be able to select them.
- **FR-012**: The document MUST say how stages fit together with moving a version (#721), including that features which are allowed only in `int` stay off elsewhere until their open reviews are done.

### Key Entities

- **Stage**: one environment with its own subscription, network, data, keys and identities, described by one set of files.
- **Shared state account**: the storage that holds the record of what was deployed for more than one stage, with separate areas and rights for each.
- **Shared name zones**: the set of private names through which a stage finds its data, secrets and models.

## Success Criteria *(mandatory)*

- **SC-001**: Every resource of a stage has one row in the document with all four answers.
- **SC-002**: For `int`, the comparison before merge finds no difference in the planned resources. After merge, a maintainer's plan shows 0 additions, 0 changes and 0 deletions.
- **SC-003**: The example stage is accepted, and each refused combination of FR-006 is refused with a reason.
- **SC-004**: An independent reader gets through the whole checklist with the example and has no open question.
- **SC-005**: At most 200 new lines of Terraform without its tests, and one new document that contains the one checklist.

## Out of Scope

- Creating a stage, granting a right or changing anything in Azure.
- Moving resources that exist, including the state of `int`.
- The workflow that moves a version (#721) and the file format for it (#720).
- Opening features to other stages that are allowed only in `int`.

## Assumptions

- Costs are list prices without usage, with region and date. They aren't measured costs of `int`.
- Each stage has its own subscription, as the checks require today. The quota of the models belongs to a subscription, so this is also what protects production from tests.
- The plan for `int` against Azure can run only from `main` and only when a maintainer starts it. Before merge, the proof is the comparison without access to Azure.
- Durations come from the setup of `int` where they are recorded. Otherwise they are estimates.
