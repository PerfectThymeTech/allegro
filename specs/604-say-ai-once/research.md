# Research: Allegro says once at the start that it is an AI

Read at `main` of 2026-12-30, after #590. The trials ran in a scratch script outside the
repository, without a model.

## How a conversation starts today

- The Welcome agent writes every greeting with one request to the text model. The voice then
  speaks this text in its own words. The limit is 5 seconds in voice and 4 seconds in text.
- The request asks for English. This is why a German Welcome prompt still leads to an English
  greeting (Q4).
- A voice greeting is skipped when the caller speaks first and dropped after 5 seconds. A text
  conversation that starts with a question has none.
- `GreetingState.greeted` is also true for a skipped greeting. Only its `status` says whether
  the caller heard one.

## Decision 1: the model says it, the application checks it

**Decision**: The existing greeting request also asks for the half sentence, and to put it
between `⟦` and `⟧`. The application removes the marks. If the half sentence is missing, the
application adds it.

**Rationale**: The model finds a natural place and the right language. The marks show in every
language, without a second request, whether it was said.

**Rejected**:

- *A second request that checks the greeting*: it delays the first word, which the maintainer
  excluded.
- *Only asking for it*: an editor's prompt can forbid it, and models sometimes leave it out.
- *Always adding a fixed sentence*: it sounds like a notice, comes twice with an own greeting
  that says it, and exists in two languages only.
- *An answer as JSON*: a cut or wrong JSON would lose the whole greeting.

## Decision 2: a word check for clear words

**Decision**: Patterns for the words of Q2 in English, German, French, Spanish, Italian, Dutch
and Polish. They decide about texts without marks, about own words, and about what the voice
said.

**Trial**: 16 texts that say it and 12 that don't, for example "Ich bin Ihr KI-Assistent." and
"I can explain AI products.". All 28 were judged correctly. When a language isn't covered, the
marks still work.

**Rejected**: *every "AI" counts*, because it also appears in product names; *any "assistant"
counts*, which Q2 excluded.

## Decision 3: add it inside the first sentence

**Decision**: "Hello and welcome! How can I help you today?" becomes "Hello and welcome, I'm your
digital assistant! How can I help you today?". If the first sentence is a question, the words
come before it.

**Trial**: It worked for English, German and French texts. Two faults came up, and the plan
rules them out: a cut after "St." in "Welcome to St. Mary's clinic!", and a space before the
comma in the French "Bienvenue !".

## Decision 4: the first answer without a greeting

**Decision**: The agent's instructions for this one step ask it to begin the answer with the
half sentence. The start of the answer is held until the half sentence or the first sentence is
complete, at most 200 characters.

**Trial**: Text in pieces of 1, 3, 7 and 500 characters gave the same result each time.

**Rejected**: *a greeting in front of the answer*, because it needs another request or another
notice; *a fixed sentence at once, without holding*, because it exists in two languages only.

## Decision 5: a rule of its own for honest answers

**Decision**: One fixed line follows the platform rules, as the lines for announced agent
changes and for progress reports do today. The voice gets a line of its own after its
instructions. `VOICE_INSTRUCTIONS` and all other default texts stay as they are, so the list of
known texts in #594 doesn't grow.

**Rejected**: *changing the default texts*, because own texts would lack the rule (Q5).

## Decision 6: one optional setting, schema 2.4.0

**Decision**: `conversationSettings.aiIntroduction`. A version gets schema `2.4.0` only if it
has own words. This repeats the pattern of `2.2.0` and `2.3.0`, so all other versions stay
readable for an earlier release.

**Rejected**: *a new field in schema 2.3.0*, because an earlier runtime would refuse a version
number that it claims to know; *storing the default words*, because absent means default.

## Work in parallel

- **#594** rewrites `live_instructions` and the default voice texts. This feature adds one line
  there and touches no default text.
- **#608** will speak the first sentence of an answer earlier. The helper for the first answer
  takes pieces of text, so it also fits a stream.
