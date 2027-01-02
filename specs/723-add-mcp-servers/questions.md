---
feature: 723-add-mcp-servers
gate: analyze
round: 2
status: answered
---

# Approval: analyze round 2

The second analysis pass found nothing. The design to approve is `78eab45`:
[spec](https://github.com/PerfectThymeTech/allegro/blob/78eab459231cacf8b1d1f1b67a298e42a64af1c0/specs/723-add-mcp-servers/spec.md), [plan](https://github.com/PerfectThymeTech/allegro/blob/78eab459231cacf8b1d1f1b67a298e42a64af1c0/specs/723-add-mcp-servers/plan.md) and
[tasks](https://github.com/PerfectThymeTech/allegro/blob/78eab459231cacf8b1d1f1b67a298e42a64af1c0/specs/723-add-mcp-servers/tasks.md). It has 11 tasks. No product code is written yet.

### Analysis scan

```json
{"revision": "commit:78eab459231cacf8b1d1f1b67a298e42a64af1c0", "pass": 2, "finding_ids": []}
```

## Independent review of the address protection

An agent that didn't write the plan reviewed the section
[*How we make sure that an address is public*](https://github.com/PerfectThymeTech/allegro/blob/78eab459231cacf8b1d1f1b67a298e42a64af1c0/specs/723-add-mcp-servers/plan.md#how-we-make-sure-that-an-address-is-public) twice.
The [full result](https://github.com/PerfectThymeTech/allegro/blob/78eab459231cacf8b1d1f1b67a298e42a64af1c0/specs/723-add-mcp-servers/research.md#independent-review-of-the-address-protection) is in the research file.

- **First check: sound with required changes.** It found no way to reach an inner address. It named one
  medium and three low findings: a server could have an address and a stored key, the call could report
  success after a refused background request, one host had several spellings, and some special ranges
  counted as public.
- **Second check, of the corrected section: closed.** It named nine more corrections, and all are included.
  Two of them would have stopped Microsoft Learn from working. Nobody checked these last corrections again.
  T011 reviews the built code before the setting is on in `int`.

## Q10: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation? Approving also confirms these agent decisions: Visual: no mockup (the issue describes the steps, and the dialog exists); Q5: with the setting off, a version whose servers are unchanged can still be published (otherwise every other change would wait); Q6: a block also stops **Try it** (the strict reading of the rule); Q7: only names with a public IPv4 address, in one spelling, and no numeric addresses (closes the hidden forms and keeps blocks reliable); Q8: at most 4,096 characters of description and 16 KiB of inputs for a tool, and 512 KiB for an answer, 32 requests and 1 MiB for a call (enough for Microsoft Learn); Q9: three small additions to the tasks (each push then has its check and document).

Why it matters: implementation starts automatically once you approve.

**Recommended:** Option A: the address protection was reviewed twice, every requirement has a task and a test, and the setting stays off until the built code is reviewed too.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

To approve, comment `@copilot approve` on the pull request. Approval doesn't authorize a merge.

Worth knowing before you decide:

- **The plan has 930 new lines instead of about 900.** The corrections of the review add 34. If you want
  to stay below 900, leave out the comparison side by side (about 35 lines). **Changed** would then show
  only what the server offers now. Comment `@copilot Q10: B, leave out the comparison`.
- **A block covers one exact address.** Another path or name of the same server counts as another server.
  Turning the setting off stops all of them.
- **An agent can't use a tool of an unpublished draft in Test Lab**, as today. **Try it** covers this.
- **A running conversation stays refused** after a tool is allowed again, until it ends.
- **There is no outbound firewall behind the address check.** The inputs of a tool go to the outside
  server and can contain what a caller said. The *Save* step says so.

## Settled

- Q1 to Q4, the three readings and the limits for the plan
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8302775520)). The list as it
  was asked is in the [earlier questions](https://github.com/PerfectThymeTech/allegro/blob/bafc2e8eec0eacb83be6263b7c7286dd2a6cca87/specs/723-add-mcp-servers/questions.md).
- Q10: approved, with the comparison side by side
  ([@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8303137617)). Two conditions: stop
  and ask if the product code grows clearly beyond 930 new lines, for example to more than 1,050; and T011 looks at
  exactly the last nine corrections in the built code, by an agent that didn't write it.
