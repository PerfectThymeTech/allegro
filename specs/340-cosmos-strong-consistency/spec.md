# Feature Specification: The data store account supports the strong reads the applications ask for

**Feature Branch**: `copilot/fix-cosmos-consistency-issue`

**Issue**: #340

**Created**: 2026-12-26

**Status**: Draft

**Restores**: [Atomicity and Recovery](../../docs/acceptance/us2.md#atomicity-and-recovery):
"the Azure account must actually support Strong consistency. No weaker-consistency
fallback is provided."

```sdd-scope
{
  "repair": true,
  "expected": "The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.",
  "source": {
    "kind": "manual",
    "revision": "8208f6172be6e40ff9fbfa895a327491f0b08aa2",
    "reference": "docs/acceptance/us2.md#L91-L92",
    "authority": "Maintained acceptance document for the configuration store, followed by the decision on issue #340, which Copilot made under a standing instruction."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the account's default read level and the level two internal readers request change."},
    "intentChanged": {"value": "no", "fact": "The approved design already requires a Strong account."},
    "interaction": {"value": "no", "fact": "No screen, call flow or message changes."},
    "interface": {"value": "no", "fact": "No API, module input or module output changes."},
    "data": {"value": "no", "fact": "No stored item, schema, partition key or retention changes."},
    "access": {"value": "no", "fact": "No role, identity or grant changes."},
    "security": {"value": "no", "fact": "Identity-only access, private networking and encryption stay as they are."},
    "privacy": {"value": "no", "fact": "No personal data is newly read, stored or exposed."},
    "breaking": {"value": "no", "fact": "A Strong account accepts every read the applications send, before and after this change."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or replaced on purpose; a plan that replaces the account must not be applied."},
    "irreversible": {"value": "no", "fact": "The default consistency level can be changed back at any time."}
  }
}
```

## Clarifications

### Session 2026-12-26

- Q: Raise the account to Strong, or relax the readers to Session? → A:
  [Set the account to Strong](https://github.com/PerfectThymeTech/allegro/issues/340#issuecomment-8081960359).
  The documentation that requires Strong stays as it is, a Terraform test
  guards the level, and the higher read cost is documented. Copilot decided this
  under @marvinbuss's [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685).
- Q: On a Strong account, should the recording-audit reader request Strong too,
  or keep requesting Session without its read-your-own-writes guarantee? (Q1)
  → A: [Request Strong](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083331948)
  (from Copilot under the same instruction, not from @marvinbuss personally).
  This replaces "the adapters stay as they are" in the first decision for every
  management reader that requests Session. Covers FR-004. Asked again as Q7;
  the [ledger](gates.md) records @marvinbuss's own answer.
- Q: Are the evaluation reads that #335 added part of this fix? → A:
  [Yes, include #352 here](https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8086192593)
  (requested by Copilot under the same instruction). The earlier exception for
  #335 is gone. Covers FR-004. @marvinbuss decides it with the approval (Q8).

## User Scenarios & Testing

### User Story 1 - The active configuration can be loaded (Priority: P1)

An operator brings up an environment. The management application reads the
active configuration, checks a duplicate audit record, and the call runtime
reads its test authority. All three ask for a strong read. Today the account
offers only session consistency. A request can relax the account's level but
not raise it, so these reads are expected to be refused and reported as an
unavailable store.

**Why this priority**: Without it, the `int` rollout (#297) probably can't load
its configuration.

**Independent Test**: The infrastructure tests, with no Azure access, fail
while the account is weaker than strong and pass once it is strong.

**Acceptance Scenarios**:

1. **Given** the data store definition with default inputs, **When** it is
   planned, **Then** the account's consistency level is strong.
2. **Given** a later change that weakens the account, **When** the
   infrastructure tests run, **Then** they fail and name the readers' need.

### User Story 2 - Operators know what the level costs (Priority: P2)

An operator reads the data store's documentation and learns which level the
account uses, why, what it does to the cost of reads, and what to do after
changing the level of an existing account.

**Independent Test**: Read the module's documentation and the recordings
runbook; neither describes the account as using session consistency.

### User Story 3 - A repeated run deletion sees its own progress (Priority: P2)

An owner repeats a run deletion that stopped part-way. The application reads
the audit record it wrote last, not an older copy, and continues from there.

**Independent Test**: The recording-audit tests, whose stand-in store accepts
only strong reads, pass.

**Acceptance Scenarios**:

1. **Given** a saved deletion checkpoint, **When** the owner repeats the
   request, **Then** the application asks the store for a strong read of it.

### User Story 4 - Evaluation storage sees its own last save (Priority: P3)

A tester saves an evaluation item and opens it again, or repeats a save whose
audit record already exists. The application reads what it wrote last, not an
older copy. Evaluation storage is switched off today, so nobody is affected yet.

**Independent Test**: The evaluation tests, whose stand-in store accepts only
strong reads, pass.

**Acceptance Scenarios**:

1. **Given** a saved evaluation item, **When** it is opened again, **Then** the
   application asks the store for a strong read of it.
2. **Given** an evaluation audit record that already exists, **When** the same
   record is written again, **Then** the application compares it with a strong
   read of the stored one.

### Edge Cases

- **Reads that name no level** (such as text history, the stalled-deletion check
  and the configuration and evaluation lists)
  follow the account and become strong. They stay correct and cost more.
- **A reader that keeps asking for session consistency** stays accepted, but no
  longer sees its own last write for certain. FR-004 removes such readers.
- **The application is updated before an existing account.** Its strong reads are
  expected to be refused until the account changes, so the account goes first.
- **No environment turns evaluation storage on**, so changing its reads affects
  nobody and needs no migration.
- **An account that already exists** keeps its data. Applications must restart
  after the change, because they read the account's level at startup.

## Requirements

### Functional Requirements

- **FR-001**: The data store account MUST be created with strong consistency,
  for every environment, with no input that weakens it.
- **FR-002**: An automated infrastructure test MUST fail when the account is
  weaker than the strongest level the applications request.
- **FR-003**: The data store's documentation MUST state the level, the reason,
  the higher read cost, and the restart after changing an existing account.
  No documentation may describe the account as using session consistency.
- **FR-004**: Every reader in the management application that asks for session
  consistency MUST ask for strong consistency instead. These are the
  recording-audit reader and both evaluation-storage reads (#352): the saved
  item, and the audit record compared after a duplicate write.

## Success Criteria

- **SC-001**: The new infrastructure test fails on the original definition and
  passes after the fix; all other infrastructure checks still pass.
- **SC-002**: No maintained document describes the account as session-consistent.
- **SC-003**: No reader in the management application on this branch asks for
  session consistency, and the changed recording-audit tests fail on the
  original reader.

## Scope and rollback

Out of scope: Azure access, a plan against a real environment, any apply, and
the readers of configuration, configuration audit and test authority. A real
read is checked during the `int` rollout (#297), after this fix. Switching on
evaluation storage is out of scope too. The research of
[#119](../119-evaluation-foundation/research.md) records why that feature chose
session reads. It is a dated decision record, not a maintained document, and stays as it is.

To roll back, revert the change as a whole, applications first. The level returns
to session, and the strong reads are expected to fail again. No data needs recovery.

## Assumptions

- The expected refusal comes from the code and Microsoft's documentation. It
  has not been observed on Azure.
- The account stays serverless with a single region, so strong consistency adds
  no cross-region write delay.
