# Data Model: Console v2 · Quality: calls of voice callers in a run

A call is stored as a conversation of a simulated caller in a run: the same container, IDs, states,
endings and rules. Only these optional values are new.

| Record | Field | Meaning |
| --- | --- | --- |
| Item of a simulated caller in a run | `CallerItem.channel` | `voice` for a call. Missing for text |
| Message of a run | `Message.startedAt`, `Message.stoppedAt` | as for a call of a try (#363): both or neither, in UTC. Missing for text |
| Result of a judge | `Finding.cause` | new value `no_trace`: the judge reads the trace, which a call doesn't have. Only with the outcome `not_applicable` |

The call that is going on is also kept in memory, so that a cancel in the same instance reaches it, together
with the lock that a cancel holds until it is stored or has failed. Neither is stored or holds words.

The callers of the run (`Run.callers`) hold voice callers like text callers, with their version and
judges at the start.

| State of a call | Next |
| --- | --- |
| waiting | running, once every text conversation has begun and two places are free. Cancelled with the run |
| running | finished, failed or cancelled. Waiting again only if nobody has spoken yet |
| finished, failed, cancelled | none |

Integrity: calls are behind all text items, at most 20 in a run, and at most one of a run is running. Positions stay without gaps. Before each part is stored, the call checks that its item is still running. Only a part that is written in the same moment as the end can follow it, and judges never read it. A run on a draft names the copy in both permits. Judging and the summary use one function for whether a judge fits, so a result and its count can't disagree.

Transition: nothing is migrated. Stored runs stay valid and unchanged, because a missing `channel` means text. An older image can't read a run with a call or a result with `no_trace`, as described under *Recovery* in the [plan](plan.md). Everything else stays readable.

## Kept and deleted

The transcript, its times and the results expire with the run, after 30 days with evaluation switched
on through Terraform (#482). Sound is never stored. Audit records hold what they hold for runs today:
who, when, the version and counts, and no words of a call.
