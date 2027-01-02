# Research: MCP servers with a key or a sign-in

## Decisions

**Where a key is stored.** Decision: one secret for each server in a second Key Vault. Rationale: the issue
asks for it, and a mistake with one vault doesn't open the other. Alternatives: the vault of the platform (mixes
rights), an encrypted field in Cosmos DB (own key management, and a backup would contain it).

**How a key is bound to an address.** Decision: the name is calculated from the address, and the value repeats the
address. Rationale: a wrong name or a changed version finds no key. Alternatives: the name from the version (an edited
version could point to another key), a table of names (a second thing that can be wrong).

**When a key is read.** Decision: for each call, without a cache. Rationale: FR-004 asks for an effect from the next
call. Alternative: a cache of a minute (a deleted key would still work).

**Library.** Decision: `azure-keyvault-secrets` 4.12.0. Rationale: it checks the sign-in of the vault and saves code.
Its loggers belong to `azure`, which the console already limits to warnings. Alternative: own HTTP calls.

**Role.** Decision: a role of our own with exactly these data actions below `Microsoft.KeyVault/vaults/secrets/`:
`getSecret/action`, `setSecret/action`, `readMetadata/action`, `update/action`, `recover/action` and `delete`.
Rationale: backup, restore and purge aren't needed. The names were checked against
[Microsoft's list](https://github.com/MicrosoftDocs/azure-docs/blob/main/articles/role-based-access-control/permissions/security.md)
on 2 January 2027. Alternative: a built-in role that may do everything with secrets.

**Network of the vault.** Decision: no public access and no exception for Azure services (`bypass = "None"`).
Rationale: FR-020 allows only the private connection. The module sets the exception for the existing vault, so it
becomes an input with the present value as default.

**Terraform switch.** Decision: an optional object `tool_keys` with the name of the vault and `enabled`, off by
default, as for recordings. Absent: nothing is planned. With `enabled = false`: the vault exists, and the console
doesn't know it.

**What exists and stays.** `PinnedTransport`, the blocks, the comparison of tools, the check of results, the editor
role and the refusal of events that the page framework would log with their values.

## Independent review

On 2 January 2027, a review agent that wrote nothing of this feature read the design and parts of the code it builds
on. Its verdict: **not ready to approve**, with one finding of high, six of medium and four of low severity. The design
was corrected, and the same agent looked at it a second time: nine findings were closed in the design and two partly, and
there were five new ones, two of medium and three of low severity. It looked a third time at the corrected design
(commit `315c03f8`). Its verdict then: **ready to approve from a security view, no finding blocks it**. F4, F5, N1, N2, N4
and N5 are closed. N3 waited for the decision of the maintainer. There were two new ones of low severity, N6 and N7.

After the answers to Q9 and Q10 it looked a fourth time (commit `9ddb0416`). Its verdict: **nothing is above low, and the
design is ready to approve from a security view**. N3, N6 and N7 are closed, N7 as a documented limit. It names five points
of low severity, L1 to L5. They were corrected as it proposed, and it hasn't looked at these last corrections, because the
maintainer asked for one look. Nothing is built yet, so the tests named here prove it later.

### Answers to the four questions

| Question | Answer of the review | After the correction |
| --- | --- | --- |
| Can anybody read a key again? | Yes, in a log (F1), and replaced keys stayed readable for the console's identity (F2). No path found in the console, an error, a trace or the plan of Terraform | Closed in the design (plan, steps 6 and 7) while the setting is on, except for a server that is now used without a sign-in and returns a key it kept (Q10, L1). If it is turned off later, a server could still bring a key it already has into the log (N7) |
| Can a key reach another address? | No path found, also not after a redirect or a changed address | Unchanged |
| Can a tester, a caller, the text of an agent or an answer of a server cause it? | An answer of a server can (F1, F4). No other path found | Closed in the design for calls with a key. A server whose sign-in was changed to none (Q10) or that returns its key in another spelling stays a limit (plan, *What this doesn't do*) |
| Who can read the new Key Vault? | More people than the plan said (F6) | The plan names all that the review named, and each read is logged. Nobody checked real role assignments |

### Findings and what was done

| ID | Severity | Finding | Done in the design |
| --- | --- | --- | --- |
| F1 | High | `httpx2` logs each answer with the server's own words. Shown by running `httpx2` with the console's log setup and a marked text, without the gateway or the MCP client | `httpx2` and `httpcore2` limited to warnings as soon as the setting is on; test with a marked key (T002) |
| F2 | Medium | An older key stays usable after a replacement, and deleting can collide with replacing or **Cancel** | One lock, and at most one version stays enabled (T005) |
| F3 | Medium | The audit names the changed details only after the change | They are in the first record (T005) |
| F4 | Medium | A repeated key isn't found if it is escaped in JSON or if the server is now used with another kind | The search runs on decoded texts, for a server that is called with a key (T006, T009); completed by N1. For a server without a sign-in, the maintainer decided that no key is read (Q10), so there a repeated key isn't found |
| F5 | Medium | No limits for the answer of a sign-in service, and a colon in the client ID is ambiguous | Rules for the access, its end and the details; encoding of ID, secret and scope. Since Q9 this belongs to the issue for client credentials |
| F6 | Medium | The plan names too few people who can get at the vault, and reads aren't logged | Longer list, a log of reads, and a check before `int` (T004, T014) |
| F7 | Medium | The spec said that a key in a name is refused as today, but only some forms are recognised | The key that is being entered is refused there; the spec names the limit (T005) |
| F8 | Low | A changed kind of sign-in isn't compared before a call | The call is refused (T009) |
| F9 | Low | The page framework logs an event with its values if its queue fails. The review found no way to cause that | A filter, and no handler passes on the form (T002, T007) |
| F10 | Low | "Nothing was changed" can be wrong after a deletion that failed halfway | The page reads the list again; a disabled key counts as missing (T005, T008) |
| F11 | Low | Names of editors in tags are probably visible to everybody with the Azure role *Reader* (known, not tested) | They are in the value of the secret, which has no tags (T005) |
| N1 | Medium | The search misses a key of digits that comes back as a number, and one that appears only when control characters become blanks | Numbers and the finished text are searched too (T006) |
| N2 | Medium | The plan offered to leave out the changed details in the audit, which would reopen F3 | No longer offered |
| N3 | Low | With the setting, servers without a sign-in depend on the vault, but *Impact*, FR-018 and FR-021 say that nothing changes for them | Solved by Q10: these servers never read the vault, so nothing changes for them |
| N4 | Low | The console's many reads hide a read by a person | A query for reads by any other identity (T008) |
| N5 | Low | A replaced key that a server repeats isn't found | Named as a limit |
| N6 | Low | The existing request stops after 15 seconds and the page after 20, but a change may take 30. A change that is cut off can leave the old key enabled and the second audit record missing | Own limits, and a started change goes on without the page (plan, *Time*; T005) |
| N7 | Low | Turning the setting off also ends the limits for the logs, and a server may still have a key | *Recovery* says to make the keys invalid at the customer (T008) |
| L1 | Low | A server whose sign-in was changed to none can return its old key. It may reach an agent, the trace, **Try it** or a version. The rest of F4, decided by the maintainer with Q10 | **Delete key** stays next to the server, and the page says to make the key invalid at the customer (T008) |
| L2 | Low | Some lines of the spec promised more than the exception in FR-011 allows | They name the exception |
| L3 | Low | Two tests became unclear when client credentials left: changed details in the first record, and a changed sign-in between two versions | Both are named again (T005, T009) |
| L4 | Low | The rules that closed F5 could be forgotten in the new issue | They are in the text of that issue |
| L5 | Low | No list showed a key whose server is only in the live version | "Keys without a server" shows it, and **Delete** names the agents (Q21, T008) |

Apart from F1, all findings come from reading, not from running code. In the third and the fourth look the agent only read
documents and code, and ran no product code and no tests.

### What the review didn't check

The code of `azure-keyvault-secrets` and how long recovering a deleted name takes, a real Key Vault and its role
assignments, the browser side of Reflex, all details of `live.py`, of the role check and of the pages, the estimated
lines, and whether the listed tests are complete. T005, T007 and T014 cover a part of it. No test uses a real Key Vault,
so recovery and role assignments need a check in `int` (T014). **Before the activation in `int`** an administrator also
checks whether the role *Managed Identity Operator* of a preview place covers the identity of the console. If it does, a
preview could read the keys.
