# Decisions: Allow a tool again after it was turned off, removed or changed

| # | Decision | Why | Not chosen |
| --- | --- | --- | --- |
| 1 | Publishing carries the lists over and compares nothing | The check against the published revision refuses the same cases. The lists then hold only security blocks | An origin for each entry: a new stored form and a conversion, without a benefit. Removing entries when a tool is allowed again: it could undo a security block |
| 2 | Publishing still writes the permission record | Its new ETag orders publications and calls. See *Publishing* in the [plan](plan.md) | Leaving it out: one write less, but a call could be admitted under the earlier revision |
| 3 | `policyVersion` rises only when a block is set or lifted | It then counts security decisions, and each has one audit ID | Raising it at each publication: audit IDs would have gaps, without a benefit |
| 4 | Lifting is `POST …/revocations/lift` with the body of the `PUT` | One model, one handler, one set of rules | `DELETE` with a body: proxies may drop the body. `PUT` with the complete new list: the `PUT` adds today, and changing its meaning would break callers |
| 5 | An entry that isn't blocked refuses the whole request (422) | A typing error would otherwise look like a success (edge case in the spec) | Ignoring it. Naming it in the answer: the problem format has fixed texts only |
| 6 | The audit record of a lift has a new action and reason, and names the lifted entries in one optional field (Q6, overturned by the owner after the security review) | Later changes would otherwise make it impossible to tell what was lifted. Records of other actions keep their form | Only who, when and the outcome. The same field for setting a block: not asked for, and those entries stay readable in the permission record until they are lifted |
| 7 | Old blocks aren't changed | They can't be told apart from security blocks. A manager reads and lifts them once | Clearing them at the update: it could remove a security block |
| 8 | No switch for the read and the lift | Without a reviewed catalog they can't allow a call. Setting a block has no switch either | A setting that is off by default: one more state to test and to explain |

## What the code does today

- `authorize` in `services/capability_policy.py` refuses each case of FR-003 without a stored block. A trial
  with empty lists showed this during the specification. The tests of the first task make it permanent.
- `services/capability_gateway.py` reads the permission record, then the published revision, then the one of
  the conversation, and admits under the ETag of the permission record. After a conflict it starts again, up
  to three times.
- `publish` in `adapters/configuration_repository.py` replaces the permission record in the batch with the
  revision and the pointer, conditional on its ETag, and tries again when only this record changed.
- The deployed application has an empty reviewed catalog (`live.py`), so every call is refused there.
