# Research: A conversation goes on when a model fails

## The trial

The whole feature was written once outside the branch, to count its lines and to find what the design
misses. It included the two parts that are PerfectThymeTech/allegro#763 now. Its code wasn't kept:
only the counts and results are in these documents.

- **Lines**: 843 new ones, 921 as GitHub counts them, with the new version of the records contract,
  which the trial had missed. The [plan](plan.md#size) has each file.
- **Shown** with simulated models: a failed and a slow text model, in both directions, by voice and by
  text; a broken text model that is avoided; two text messages in a row without an answer; the end
  of a call after two requests.
- **Backend unit tests**: 1,914 of 1,915 pass. The other one expects that a failed request stays
  open, which this feature changes.
- **Not shown**: the integration, contract and management tests didn't run to their end. There are
  failures among them, and not all are examined. Terraform wasn't formatted or validated, no browser
  test ran, and nothing was tried in `int`.

The trial found a fault of today: after a failed request of a text conversation, the next message is
refused without asking the model, because the failed request still counts as open.

## Decisions

### Where the other model steps in

- **Decision**: In the two adapters that talk to the models.
- **Rationale**: Only they know whether the person already received a word.
- **Alternatives considered**: In the service that runs a conversation: it would need to learn both
  from the adapters, for voice and for text. In a gateway before the models: a new service, and it
  can't keep the rule of one open request.

### When a text model is too slow

- **Decision**: After 6 seconds without a first word, for each request, if another model can follow.
- **Rationale**: In `int`, 99 % of 442 voice answers had their first text after 4.9 seconds. For 97
  text answers it was 8.5 seconds, so a few of them will come from the other model (Q7).
- **Alternatives considered**: Ask both models at once: twice the cost for each request.

### A failed request is closed at once

- **Decision**: The runtime closes it as abandoned, waits at most 2 seconds for that, and then asks the
  other model.
- **Rationale**: The store allows one open request. Without this, neither the other model nor the
  next message gets one.
- **Alternatives considered**: Allow two open requests: a larger change of a rule that protects the
  place of a conversation.

### The third voice start in the store

- **Decision**: The store accepts a further start only for another model.
- **Rationale**: It extends the one write of feature 696 and can't lead to a loop on one model.
- **Alternatives considered**: A new call for the other model: the caller would lose the place, and the
  platform would see two calls.

### Where failures are counted

- **Decision**: In memory, per replica.
- **Rationale**: One replica runs today. A shared count needs a write for every failure, in the moment
  in which things already fail.
- **Alternatives considered**: The store; the metrics of Azure, which arrive minutes later.

### One function for the greeting and the goodbye

- **Decision**: Both use one shared function that sends the request, counts its use and checks the text.
- **Rationale**: Their code differs only in the input and the effort. Without it, the takeover would be
  written twice.
- **Alternatives considered**: Also the shortening of a long conversation: it keeps the main model and
  has no limit for its text, so the function would need two exceptions.

### Stack

- **Decision**: Python, FastAPI, Reflex, Terraform and the store that exist, without a new dependency.
- **Rationale**: The feature changes the order of calls that the runtime already makes.
- **Alternatives considered**: A library for retries: it doesn't know first words or open requests.
