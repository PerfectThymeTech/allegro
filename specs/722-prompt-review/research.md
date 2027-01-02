# Research: AI review of a prompt

## The way to the model

- **Decision**: a new path beside `/v1/evaluation/written-caller` in the runtime, with its sign-in,
  permit, limits and places.
- **Rationale**: the issue asks for the same way as the judges. That path already shows how one request
  without a stored conversation works.
- **Alternatives considered**: a second kind of request on an old path (its rules would depend on the
  kind); a call from the management app to the model (needs a new role and goes around the queue).

## The shape of the request

- **Decision**: prompt, description, and a list of label and text for everything around them.
- **Rationale**: the runtime needs no knowledge of communities, tools or settings. One loop checks every
  text for secrets and can name it. A new kind of text later changes only the management app.
- **Alternatives considered**: a typed structure for handovers, tools and agents (about 60 more lines in
  both apps, and no better review); only the composed text (the model couldn't say where a
  contradicting text is).

## Where a suggestion is checked

- **Decision**: the runtime checks the structure, the passage and the order. The management app checks
  secrets and sizes.
- **Rationale**: the runtime has the text that was sent, and the fixed set runs there. The secret check
  and the limits of the fields exist only in the management app.
- **Alternatives considered**: everything in the management app (the fixed set would need a second
  copy of the passage check); everything in the runtime (a second secret check).

## Finding the passage

- **Decision**: search the exact text, and accept only one hit.
- **Rationale**: positions shift with every key press. One hit is easy to explain and never changes the wrong
  place. The instructions ask for a passage that is long enough to be unique.
- **Alternatives considered**: positions from the model (models count badly); a similar text (could
  replace something the editor didn't see); tracking every edit (much code).

## Marking an applied text

- **Decision**: a hidden copy of the text behind the field, with the same font and wrapping, in which
  only the applied passages have a background. Its scrolling follows the field.
- **Rationale**: a browser can't mark a part of a plain text field. The field itself stays as it is,
  with its keyboard use, screen reader support and edit events.
- **Alternatives considered**: an editor component (new dependency, other keyboard use); selecting the
  text (takes the focus and vanishes with the next click); only the card (possible, see *Size* in the
  [plan](plan.md)).

## Cancel

- **Decision**: the service keeps the running request of each page and cancels it.
- **Rationale**: only two places exist in the management app. Ignoring the answer alone would keep a
  place for up to 28 seconds.
- **Alternatives considered**: only drop the answer; also stop the runtime's request to the model (a
  change for all judge paths, for a few seconds of a place).

## Place of the fixed set

- **Decision**: a JSON file and a command in the runtime's image, like `caller_runtime.recovery`.
- **Rationale**: only the runtime may use the model, and the command then uses the same instructions, model
  and check as the page. No new permission is needed.
- **Alternatives considered**: a command in the management app (goes through permits and the limit of ten
  a minute); a dataset of Quality (it judges conversations, not prompts); by hand (slow, and results
  can't be compared).

## When a fault counts as found

- **Decision**: an important suggestion names it. Each example lists words for its fault, and one of them
  must be in the title, the reason or the passage.
- **Rationale**: simple, and the same for every run. The command also prints the titles, so the maintainer sees a
  hit by chance.
- **Alternatives considered**: a second model as judge (costs, and its own errors); the exact
  passage (a missing rule has none).
