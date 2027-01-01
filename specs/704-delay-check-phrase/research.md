# Research: The wait before the automatic acknowledgement

## What the references say

- OpenAI's [reference](https://developers.openai.com/api/reference/resources/live/primary-websocket):
  `delegation.acknowledgement_delay_ms` takes 0 to 800, and the default is 0. Any thinking or
  commentary text cancels a pending acknowledgement. `session.started` contains the resolved
  configuration, so it should repeat the value.
- OpenAI's [guide](https://developers.openai.com/api/docs/guides/live-delegation#suppress-automatic-acknowledgments-while-tools-run):
  recommends 800 ms together with a quiet note, which the runtime already sends.
- Microsoft's [reference](https://learn.microsoft.com/en-us/azure/foundry/openai/gpt-live-reference):
  doesn't list the setting and says that unknown ones are refused. An error has `type`, `code`,
  `message` and `param`. It doesn't say which code an unknown setting gets.

The account is only reachable from the private network, so nobody has tried the setting on Azure.

## Trial

The design was tried in a copy outside the repository, with a stand-in for the voice service.
It isn't part of this branch. All 14 cases behaved as planned:

| Answer of the service | Attempts | The next call asks for it | Log code |
| --- | --- | --- | --- |
| Confirms 800 | 1 | yes | none |
| Leaves it out, or confirms 0 or null | 1 | yes | `unconfirmed` |
| Names it in `param` or `message`, also with the code `forbidden` | 2, the second without it | no | `refused` |
| Calls the request invalid and names no part | 2, the second without it | no | `refused` |
| Names another part, a model that isn't deployed, or an unknown code, before the first acceptance | 2, the second without it | yes | none |
| The same after the first acceptance | 2, both with it | yes | none |

No text from the service reached the log. The trial compared codes exactly as written. Ignoring
capitals and underscores was added to the plan afterwards and hasn't been tried.

The existing voice tests were run against the trial too. Only the two tests that the
[plan](plan.md#design) names failed. The run stopped at its time limit with about a seventh of the
tests left, because many of them wait in real time; Project checks will run all of them.

## Decisions

**Remember it in memory, in one object per replica.**
Rationale: a restart tries the setting again, so it starts to work as soon as Azure supports it.
Alternatives considered: storing the refusal would need a data change and a way to reset it. An
environment setting would need a deployment for each comparison.

**The second attempt goes without the setting until the service has accepted it once (Q3).**
Rationale: this protects calls from a refusal in a form that nobody foresaw.
Alternatives considered: up to three attempts would change the rule of issue 696 and the check
of the stored attempts. Keeping the setting after every other failure would let every call fail if
the refusal isn't recognized.

**Only `param` counts as naming another part.**
Rationale: finding other names in a sentence written for people would be guesswork.
Alternatives considered: searching `message` for the names of other parts. Without that, an error
that names the voice only in its text turns the setting off until the restart. Q1 accepted this.

**A short fixed list of codes with their own cause.**
Rationale: without it, a model that isn't deployed would turn the setting off, because its type
also calls the request invalid. The list is an assumption, because neither reference has one. A
missing code can only turn the setting off too early, never make a call fail.
Alternatives considered: treating every error as a refusal of the setting, which the issue excludes.

**One new log entry.**
Rationale: the existing entries are about a whole start, and this one also appears for a call that
begins normally.
Alternatives considered: another code in `test.live.second_attempt`. It wouldn't exist for a
session that begins at the first attempt without confirming the setting.

## Limits that stay

- All voice models of a replica share what it remembers. If one model refuses the setting, it is
  off for the others too. Keeping it for each model isn't worth the code while one is in use.
- An answer that is invalid for another reason than the setting's value ends the start. Q2 keeps
  all other checks strict, and issue 696 allows no second attempt after an invalid answer.
- A service that never answers ends the start after ten seconds, because there is no time left.
- The exceptions in FR-005 of the [spec](spec.md).
