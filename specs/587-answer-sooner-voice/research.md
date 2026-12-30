# Research: Answer sooner in voice

## Which agents does Routing get, and how do they fit in?

- **Decision**: The rules allow every enabled agent of each routable community. At each step,
  Routing is offered Goodbye, the first agent of every community and, in the order of their
  names, as many of the others as fit into this model request.
- **Rationale**: Q4 named the limit of 128 tools. There is a second one, and it can be reached
  first: a model request may have at most `max_input_tokens` (131,072 in `int`), counted as one
  per byte plus 1,024 for every tool and handover. Fifty communities with four agents each
  would need more than 200,000. Above this limit the request is refused with
  `model_context_limit`, and that ends the session. How much room is left depends on the
  instructions and on the length of the conversation, so only a check at each step keeps the
  promise that no request fails because of the number of agents. A handover is checked against
  the complete list, so an offer is never refused because the room changed.
- **Alternatives considered**: A fixed number of agents is simpler, but it is too high for a
  long conversation and needlessly low for a short one. A fixed share of the limit has the
  same weakness. A search tool for agents would add a step, which costs the time that this
  feature saves.

## How does Routing know who is the fallback?

- **Decision**: If a community offers further agents, the description of its first agent gets
  one more sentence: it is the choice when no other agent of this community fits better.
  Further agents are described by their own description, or by their name.
- **Rationale**: The runtime writes the description at each call. Published versions carry
  their own copy of the prompts, so a changed prompt would not reach them.
- **Alternatives considered**: A new sentence in the default prompt of Routing. It would need
  a new publication of every configuration. A community with one agent keeps its text.

## When is the first sentence complete?

- **Decision**: At `.`, `!`, `?` or `…`, with closing quotes and brackets, followed by white
  space and the first character of the next sentence. The text up to there needs at least
  five words. It doesn't count as an end if the full stop follows only digits or a single
  letter ("3. Januar", "z. B."), or if the next character is a lower-case letter. A line break
  alone is no end.
- **Rationale**: This follows Q1 and Q2 and needs no language setting. A wrong split only
  causes a pause: both pieces together are always the exact text of the agent.
- **Alternatives considered**: A list of abbreviations for each language. It is never complete,
  and "Dr. Weber" after five words costs only a pause.

## How is the first sentence spoken while the agent still writes?

- **Decision**: The first sentence goes to the voice in a task of its own, and the stream of
  the agent is read on meanwhile. The rest, a tool, a handover, a failure and the end of a call
  first settle this task: it is cancelled if nothing was sent, otherwise its result is awaited.
- **Rationale**: Giving a sentence to the voice waits for silence, for the first word and
  possibly for a second attempt, up to several seconds. The agent must not stand still for
  that. One place that settles the task makes it possible to test every way out.
- **Alternatives considered**: Sending it inside the loop that reads the stream. It is simpler,
  but it holds back the agent. A queue for all sentences would prepare "sentence by sentence",
  which the answer to Q3 excludes.

## What does the voice hear about the rest?

- **Decision**: Two new fixed notes, sent only to the voice and never stored. The first
  sentence comes with "this is the beginning of the answer, more follows, add nothing". The
  rest comes with "this continues the answer, don't repeat what you said". A complete answer
  keeps today's note.
- **Rationale**: Today's note says that the text is the complete answer. With more to follow,
  that would be wrong (FR-007).
- **Alternatives considered**: No note for the rest, as for later parts today. Those follow
  within 2 seconds. After a longer gap the voice could take the rest for a new answer.

## How does the next agent know what was said?

- **Decision**: The history gets today's entry for a delivered result, or for one that was not
  delivered. For the running request, the next step also gets one fixed line with the heard
  sentence and the instruction not to repeat it.
- **Rationale**: The next step sees everything the agent wrote, also what nobody heard. Without
  the line it can't tell the two apart.
- **Alternatives considered**: Removing the unheard text from the input. The agent's own words
  explain why it used the tool, and today they stay.

## Which times are logged, and where?

- **Decision**: `test.turn` gets new fields, listed in
  [the contract](contracts/turn-log-fields.md). Its existing fields keep name and meaning. For
  an answer that began early, the event is written when the rest begins or the turn ends.
- **Rationale**: `turn_seconds` already ends at the first spoken word of the answer and leaves
  out remarks, which is the meaning that #602 uses. One event for each turn needs no joining.
- **Alternatives considered**: A second event for the first sentence. #602 would have to join
  both without a common identifier. More measurements in `test.latency` have the same problem.

## Where do the release notes go?

- **Decision**: Into `docs/configuration-guide.md`, section *Handovers*, as a short notice for
  editors, and into the summary of the pull request.
- **Rationale**: Allegro has no release notes for the product. `CHANGELOG.md` is only for the
  harness, and there are no GitHub releases.
- **Alternatives considered**: A new file for product release notes. That is a decision about
  all features, not about this one.
