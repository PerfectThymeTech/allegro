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
- **Rationale**: the runtime has the text that was sent. The secret check and the limits of the fields exist only in the management app.
- **Alternatives considered**: everything in the management app (the answer would pass the runtime unchecked); everything in the runtime (a second secret check).

## Finding the passage

- **Decision**: search the exact passage of an open suggestion, and accept only one hit. **Undo** searches
  the applied text the same way. A removed passage comes back only while the field is unchanged.
- **Rationale**: one hit is easy to explain and never changes the wrong place, and the instructions ask for a
  passage that is long enough to be unique. One rule for both directions needs no state per edit. @marvinbuss
  decided it in Q19.
- **Alternatives considered**: positions from the model (models count badly); a similar text (could
  replace something the editor didn't see); following the place of an applied text through each edit
  (about 60 more lines and several rules for rare cases).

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

- **Decision**: a JSON file beside the tests. A maintainer checks it by hand on the Instructions tab.
- **Rationale**: decided by @marvinbuss in Q19. It needs no product code and uses the way of every review.
- **Alternatives considered**: a command in the management app (about 100 lines); a dataset of Quality (it judges
  conversations, not prompts).

## When a fault counts as found

- **Decision**: an important suggestion names it, as the maintainer reads it. Each example says what that is.
- **Rationale**: a person reads every result anyway, and a word list can count a wrong hit.
- **Alternatives considered**: words that must be in the title or the reason (needs the command and a correction
  by hand); a second model as judge (costs, and its own errors).
