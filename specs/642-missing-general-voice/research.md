# Research: Settings stay usable when the chosen voice is no longer offered

## What fails today

Observed by reading the code and by running tests in a temporary copy of `code/`.

| Where | Observed |
| --- | --- |
| Runtime, `supported_voice` in `domain/configuration.py` | Refuses the whole version. A text conversation, a call with an offered German voice and a call without one all fail to start |
| Console, `validate` | With a known list, a published general voice that isn't in it is refused, so reading the settings answers 503 |
| Console, `check_graph` of the draft store | Checks the stored draft against the published version only. After a restart the list is unknown, so a new voice in the draft is refused |
| Console, `composition.py` | Only the route `/v1/status` gives the list to the check |

The issue says that the runtime already uses the default voice for an unavailable voice. That is
true only for the voices of single languages. The answer to Q1 therefore includes the runtime.

With the runtime design applied in the copy, all three conversations start. Of the four test files
that cover the settings and the voices, one existing case changes: it expects that a voice outside
the list is refused. With the changed check applied, the 439 existing tests of the check, the
drafts, the stored settings, the tested versions and the Channels state still pass.

## Decisions

### The runtime checks only the form of the general voice

- **Rationale**: This is the rule for the voices of single languages since #606. The choice at the
  start of a call is the one place that knows the list and the default voice.
- **Alternatives**: Replacing the voice while the version is loaded would change content whose hash
  is checked. Keeping the last loaded version doesn't help after a restart, which is when the list
  changes.

### The check gets the stored draft as `saved`

- **Rationale**: What is stored was accepted once, so it may be opened. Publishing doesn't pass
  it and so stays strict (Q2).
- **Alternatives**:
  - Check voices only when publishing. Rejected, because saving a voice that isn't offered and
    loading an earlier version with a missing voice must stay refused.
  - Skip the check when a draft is opened. Rejected, because it also finds other faults, such as
    secrets.

### Channels doesn't read the status before the draft

- The issue suggests it. With `saved` the draft opens without the list, and also while the runtime
  can't be reached, which another order wouldn't solve. Channels and Studio read the status right
  after the draft, so publishing after a restart knows the list.
- The other half of the suggestion is done: every successful read of the status is remembered.

### A test on an earlier version accepts its general voice

- **Rationale**: The runtime falls back in a test as in a call. The comparison document in
  `tested_graph` gets the general voice too.
- **Alternatives**: Adding `voice` to `VOICE_SETTINGS`. Rejected, because that list also decides the
  schema version and what testers don't see.

### The notice says "Calls that would use it start with …"

- **Rationale**: A language with its own offered voice doesn't use the general one, so "Calls use …"
  would be wrong for it.
