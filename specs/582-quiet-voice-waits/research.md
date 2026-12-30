# Decisions

## How do internal steps stay out of a call?

- **Decision**: Voice agents don't get the tool `report_progress`.
- **Rationale**: What an agent can't report can't be spoken. It also saves one model step
  per report.
- **Alternatives considered**: Keep the tool and don't speak its text: the caller would
  still wait for the extra steps. Only change the instructions: the model wouldn't always
  follow them.

## What about published versions with the old rules?

- **Decision**: One fixed line in the composed text, only if the texts of the agent mention
  `report_progress`. @marvinbuss decided on the line (Q3); the condition is part of this
  plan.
- **Rationale**: Existing versions carry their own copy of the voice rules, which asks for
  reports. An agent that calls a tool that doesn't exist makes the request fail. New
  versions don't need the line, and it would only mention a tool that isn't there.
- **Alternatives considered**: Remove the old rules while composing: texts that editors
  have changed wouldn't match, and the console would no longer show what is stored.

## Is there room for this line?

- **Decision**: The runtime accepts it on top of the limit of 36 KiB.
- **Rationale**: Otherwise a published version at the limit couldn't be loaded any more.
- **Alternatives considered**: A higher limit for everyone. Nobody asked for it.

## From when does a pause count?

- **Decision**: From the last word of the voice (agent decision Q6).
- **Rationale**: The caller hears silence from then on. Counted from when a remark is sent,
  a remark that takes 3 seconds would leave only 2 of the 5 seconds.
- **Alternatives considered**: Fixed times from the start of the request. A remark could
  then come right after other words of the voice.

## When does an answer wait for a remark?

- **Decision**: Only if the remark was already sent to the voice model (agent decision Q5).
  It then waits at most 2 seconds for the first word, as decided in issue 542.
- **Rationale**: The voice model drops an answer that arrives while it starts a remark. The
  words of the remark would look like the answer, so it wouldn't be sent again.
- **Alternatives considered**: Send the answer although a sent remark has no word yet. It
  would save up to 2 seconds in some cases and bring back the lost answers of issue 542.

## Where do the status lines come from?

- **Decision**: From the runtime, in the existing `progress` message (Q2), at most 6 per
  request (agent decision Q7).
- **Rationale**: The runtime knows the active agent and the tool. The console ends a test
  at 128 rows, so the number needs a limit.
- **Alternatives considered**: A new message. Issue #585 already adds one for the start and
  the end of a request.
