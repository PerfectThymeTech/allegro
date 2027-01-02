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
- **Rationale**: the runtime has the text that was sent, so the page and the command for the fixed set get the
  same checked result. The secret check and the limits of the fields exist only in the management app.
- **Alternatives considered**: everything in the management app (the page and the command would both have to
  check passages); everything in the runtime (a second secret check).

## Finding the passage

- **Decision**: search the exact passage of an open suggestion, and accept only one hit. Once it is applied,
  remember its place and move it with each edit.
- **Rationale**: one hit is easy to explain and never changes the wrong place, and the instructions ask for a
  passage that is long enough to be unique. For **Undo** a search isn't enough: somebody can change the
  applied text and type the same words elsewhere. Two comparisons per edit tell whether it is
  untouched. When they don't give one clear place, **Undo** goes off, as decided in Q11.
- **Alternatives considered**: positions from the model (models count badly); a similar text (could
  replace something the editor didn't see); a search with the text around it for **Undo** (fails after typing
  nearby, and can hit the wrong place).

## Showing an applied text

- **Decision**: only the card shows it: **Applied**, the old and the new text. The prompt field has no marks.
- **Rationale**: decided by @marvinbuss in Q14 for the first version. A browser can't mark a part of a plain
  text field.
- **Alternatives considered**: a hidden copy of the text behind the field with a background for the applied
  passages (about 35 lines more); an editor component (new dependency, other keyboard use); selecting the text
  (takes the focus and vanishes with the next click).

## Where the handover texts come from

- **Decision**: the management app builds them from the rows of the Handovers tab and adds the agents and
  the fixed sentences that only the runtime knows.
- **Rationale**: the page must review the unsaved draft, which the runtime doesn't have. The rows are already
  compared with the runtime by examples that both apps share.
- **Alternatives considered**: the runtime builds them from the draft (the whole configuration in the request,
  and its own check of a draft that may be incomplete); only the rows (the answer to Q12 rejects it).

## Cancel

- **Decision**: the service keeps the running request of each page and cancels it.
- **Rationale**: only two places exist in the management app. Ignoring the answer alone would keep a
  place for up to 28 seconds.
- **Alternatives considered**: only drop the answer; also stop the runtime's request to the model (a
  change for all judge paths, for a few seconds of a place).

## Place of the fixed set

- **Decision**: a JSON file and a command in the management app's image, like
  `management_app.services.apply_default_prompts`. It asks the running runtime on the same path as the page.
- **Rationale**: the examples then share the two places of the runtime with the judges, and conversations go
  first (FR-005). The measured time includes the whole way. No new permission is needed.
- **Alternatives considered**: a command in the runtime (about 15 lines less, but a second process
  has its own two places, so reviews and judges could together exceed the limit); a dataset of Quality (it judges
  conversations, not prompts); by hand (slow, and results can't be compared).

## When a fault counts as found

- **Decision**: an important suggestion names it. Each example lists words for its fault, and one of them
  must be in the title or the reason.
- **Rationale**: simple, and the same for every run. The passage doesn't count, because a suggestion about
  something else can quote the fault by chance. The command prints the title and the reason of each hit. Its
  number is preliminary: the maintainer takes wrong hits off, and the corrected number in the release
  record decides (Q13).
- **Alternatives considered**: a second model as judge (costs, and its own errors); the exact
  passage (a missing rule has none).
