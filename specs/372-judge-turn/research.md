# Research: Judge a turn in Test Lab

## Where the trace comes from

- **Decision**: the management app checks the timing of the turn, turns it into small steps and sends
  them in one optional field of the judge request.
- **Rationale**: the issue decided that a judge reads the timing event. The runtime can't find a Test
  Lab conversation, because the permit covers only conversations of runs. The timing lists the agents,
  each followed by its tools, so the agent of each call is known.
- **Alternatives considered**: a permit for the conversations of people, which would open stored
  conversations to judging; applying rules in the management app, which would be a second scoring.

## Whose session it is

- **Decision**: a small note in the memory of the management app, written when a test is ready.
- **Rationale**: the app starts every test itself and runs as exactly one replica. The note needs no
  storage and ends with the process.
- **Alternatives considered**: trusting the session that the page names, which a forged event could
  change; storing it in Cosmos DB, which is new data for a check of a few minutes.

## What the text is worth

- **Decision**: the page sends the text of the conversation, and the server doesn't compare it.
- **Rationale**: only the page has the text of a voice session. An editor who changes it fools only
  themselves, because nothing is stored or decided from it. The server checks role, session and
  limits.
- **Alternatives considered**: reading the stored text of a text session, which would need a new
  permission and would leave voice out.

## Agents of the tested version

- **Decision**: keep the assigned read-only tools next to the agent names that Test Lab already reads
  on the server for a running test.
- **Rationale**: a test of an own draft uses a copy that is discarded when the test ends.
- **Alternatives considered**: reading the revision again at each click, which fails for drafts.

## Timing before the text

- **Decision**: the page keeps timing that matches no turn yet, and applies it when the reply's ID
  becomes known: with the first text, or with the event that ends the reply. A stop before the first
  word brings no ID. Then the kept timing goes to the turns that still wait, in order. What is left
  is dropped.
- **Rationale**: a turn learns its reply ID only from the first text today. The runtime answers
  messages in order, sends no timing for the greeting or a failed turn, and sends the timing of the
  open turns when it stops.
- **Alternatives considered**: giving the timing to the oldest waiting turn at once, which could show
  the greeting's timing on a turn; a change of the runtime, which isn't needed.
