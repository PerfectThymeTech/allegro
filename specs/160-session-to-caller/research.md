# Research: Simulated caller from a test session

## A path of its own in the runtime

- **Decision**: a second path beside `/v1/evaluation/caller-turn`, with the same helper and permit.
- **Rationale**: the request and the answer have nothing in common with the next message of a caller,
  and the old path needs a stored conversation, which a test doesn't have. The old path stays
  untouched.
- **Alternatives considered**: a second kind of request on the old path (its rules would depend on the
  kind); a call from the management app to the model (needs a new role and goes around the queue).

## Whose session it is

- **Decision**: ask `OwnSessions` of #372 for the owner and the channel.
- **Rationale**: the server writes it itself when a test is ready, so the page can't claim a session or
  a channel.
- **Alternatives considered**: trust the page; keep a second list; keep the conversation on the server
  (a new copy of personal text, rejected in Q2).

## Who checks the answer

- **Decision**: the runtime checks structure and size, the management app the existing `Caller` model.
- **Rationale**: the limits of a caller stay in one place. The runtime doesn't have to change when a
  field of the form does.
- **Alternatives considered**: all limits in the runtime too (two places that can differ); let the form
  show what is wrong (the editor would have to repair the model's mistakes).

## Values of the persona

- **Decision**: send the suggestions of the form with the request, and allow other short texts.
- **Rationale**: the suggestions cover only English and German. A fixed list would turn a French
  conversation into an English caller. The form allows any text too.
- **Alternatives considered**: a fixed list in the answer format (wrong callers); no list (values that
  differ from the usual ones without need).

## The way to the form

- **Decision**: the page state of the callers page keeps the text on the server until the form takes
  it once.
- **Rationale**: nothing is stored or put into the address, and the unsaved-changes question, **Save**
  and the field checks work as for typed text.
- **Alternatives considered**: a stored draft (out of scope); the address or the browser's storage
  (the text would stay in the history or on the device).

## Time

- **Decision**: one limit of 30 seconds around waiting, both attempts and the checks, and the same
  limit in the open page, which a lost connection can't delay.
- **Rationale**: it is what the issue asks for. The time limits that exist, 40 seconds per call and 65
  per try, are longer and stay for their own use.
- **Alternatives considered**: 30 seconds per attempt (up to a minute of waiting); a limit only on the
  server (after a lost connection Test Lab could wait longer, and a late answer could open the form).
