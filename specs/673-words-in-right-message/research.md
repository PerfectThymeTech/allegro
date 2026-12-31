# Research: Every word stands in the message in which it is heard

Read in the code on 2026-12-31, and tried with made-up sound. Nothing was run against the real
voice model, and the repository has no recorded example of its words and their times.

## How to match words to sound

- **Decision**: groups of words without a pause, matched in order to stretches of sound. The times
  of the words are used only for pauses and lengths.
- **Rationale**: words and sound of one side arrive in the order in which they are said. A pause
  between two sentences shows in both.
- **Alternatives considered**:
  - The times alone: the clock of the voice doesn't count the sound the runtime sends, and it moves
    ahead with each text the runtime adds (13.9 seconds after a call of 148 seconds in `int`).
  - The order of arrival alone, as today: it can't tell early words of the next sentence from late
    words of this one.
  - Always holding words back until the next pause: late words would then join the wrong message.
  - Times for the sound from the runtime: that changes the interface, and the voice service sends no
    such times.

## When the new agent speaks

- **Decision**: at the first pause after the announcement. Without a pause, at the first piece after
  a complete sentence and 0.4 seconds without new words.
- **Rationale**: before the runtime gives the new agent's text to the voice, it waits until no words
  have come for 0.5 seconds (`_others_spoken` in `services/conversation.py`, for at most 8 seconds).
  So such a gap in the arrival of the words is nearly always there. 0.4 leaves room for the way to
  the console. An early sentence that the first agent says before a handover is always complete.
- **Alternatives considered**: a fixed time after the announcement (in the prototype it cut "Okay. Let
  me check that." of the first agent in two); an agent on each word (the voice service doesn't know the
  agents).

## Which words were heard

- **Decision**: a phrase whose sound never started is unheard. After an interruption the phrases that
  still wait are forgotten. A phrase that broke off stays whole.
- **Rationale**: this needs no exact match of single words to the sound. A few words too many at the
  edge of an interrupted message were accepted before, and still are.
- **Alternatives considered**: removing the single pieces that start after the last sound, also at the
  end of a call. The approval dropped this as more than the issue needs.

## The prototype

A copy of `code/management` outside the repository, with the design in it:

- The planned regression failed on today's code with "I'll check. Invoice thirty," and "forty is
  due.", and passed with the design, with and without a change of the agent.
- 510 existing tests of voice calls, tries and runs passed. Only the stand-in for the voice and one
  helper had to give words a time.
- Thirty made-up cases gave the right messages: words 0.2 to 0.8 seconds early, a change known before
  or after the words, a change without a pause, jumps of the clock forward and back, words after
  their sound, three sentences far ahead, a pause inside a sentence, and the end of a call. One
  showed the limit of decision Q6. The prototype also removed single pieces from messages that broke
  off, which the approved design no longer does.

## What stays unknown

How long the pieces of the voice model are, and how large the gaps between them. If words of one
sentence were often 0.3 seconds apart, they would count as two phrases. The rule for jumps then still
joins them, as long as the sound goes on.
