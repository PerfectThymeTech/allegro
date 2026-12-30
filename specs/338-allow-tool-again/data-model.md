# Data Model: Allow a tool again after it was turned off, removed or changed

The permission record keeps its form. The audit record gets one optional field, and two of its fields get one more value each.

| Record | Field | Today | After |
| --- | --- | --- | --- |
| `security-authority` | `disabledToolIds`, `disabledConnectionIds`, `revokedAssignments` | publishing and the `PUT` add entries | the `PUT` adds entries, lifting removes them, publishing changes nothing |
| `security-authority` | `policyVersion` | rises when publishing changes the lists, and with each `PUT` | rises with each `PUT` and each lift |
| `security-authority` | `admissionSequence`, `updatedAt`, `updatedBy`, ETag | written at each publication | the same |
| Audit outbox and audit record | `action` | `security.revoke` for a block | also `security.lift` |
| Audit outbox and audit record | `reason_code` | `policy_revoked` for a block | also `block_lifted` |
| Audit outbox and audit record | `lifted_blocks` | not there | only on a successful `security.lift`: the lifted entries, in the three lists of the request |

`updatedBy` is the person who last published, set or lifted. The audit records say who did what, and for a lift with which entries.

Integrity: a lift removes exactly the named entries and leaves the others. It is stored in one batch with its audit record `audit-security-<policyVersion>`, or not at all. `policyVersion` never falls, so no audit ID is used twice. A successful `security.lift` record always has the reason `block_lifted` and `lifted_blocks`, and a successful `security.revoke` record always has `policy_revoked`. Anything else in the outbox is refused as invalid.

Transition: nothing is migrated. Every entry stored before counts as a security block, and a manager can lift it. A record that has blocks at version 1 gets version 2 with its first lift. An older image reads the permission record, but not the outbox record of a lift: it refuses that record and leaves it as it is, so this version can still deliver it. When an older image publishes, it adds blocks and raises `policyVersion` by one. This version keeps them, and a manager can lift them.

| State of a tool for a call | Published revision allows it | A block covers it | Result |
| --- | --- | --- | --- |
| Allowed | yes | no | works, if the conversation's own revision allows it too |
| Off, removed or changed | no | no | refused, until it is published again |
| Blocked | yes | yes | refused, until a manager lifts the block |
| Blocked and off | no | yes | refused, until both have happened, in any order |

A block on a connection covers all tools that use it. A block on an assignment covers one action of one tool
for one agent. The outbox record and the audit record of a lift are kept as long as those of a block (Q5).
