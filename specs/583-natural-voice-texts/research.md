# Research: The voice keeps the caller's language, promises nothing early and reads numbers clearly

## Decisions

### R1: Where the rules go

**Decision**: Follow the [GPT-Live prompting guide](https://developers.openai.com/api/docs/guides/live-prompting.md),
sections *Recommended prompt structure*, *Interruptions* and *Patience*. Rules for what the
voice says go to *Personality and speaking style*, listening to *Backchannel policy*, and
interruptions and patience to *Interruption policy*.

**Rationale**: The current texts already have these headings, and the guide names the topics
of this issue under them. *Delegation policy* stays as it is, so issue #586 can change it.

**Alternatives**: Acknowledgements in *Delegation policy* (would collide with #586). A new
heading *Patience* (more text for the same rule).

### R2: One language rule for all

**Decision**: Keep one `LANGUAGE_RULE` for the voice, its agents and text conversations (Q2).
It names what counts: a whole sentence, a request for a language, or two or more clear words
at the start (Q1).

**Rationale**: If the voice and its agents followed different rules, the voice could get an
answer in another language than the one it speaks.

**Alternatives**: A separate rule for text conversations (rejected with Q2).

### R3: Who makes a number easy to hear

**Decision**: Agents write numbers in digits, exactly as given. The speaking model reads them
digit by digit in small groups.

**Rationale**: The agent's reply also goes into the conversation history. Plain digits stay
correct there and can be used again for a lookup.

**Alternatives**: Agents write "8 1 5" or "eight, one, five" (changes the number in the
history). Code that rewrites numbers (can't tell an amount from an order number).

### R4: No acknowledgement twice, and none without a lookup

**Decision**: The rule is in both texts: the voice acknowledges only before a lookup or an
action, and the agents don't open with a phrase like "I'll check that" (Q3).

**Rationale**: Both can produce such a phrase, so a rule in only one place leaves part of the
repetitions. The quiet note that the runtime sends when work is handed over asks the voice
not to answer or guess the result. A short acknowledgement fits with that.

### R5: What was removed to keep the length

"Say one idea at a time and leave room for the caller to respond" is covered by one or two
short sentences and the rule on waiting. "Do not repeat what you were saying unless the caller
asks for it" is covered by answering only the newest request. "Do not add filler" is the rule
that the issue replaces.

### R6: Limits of texts

The texts guide the model but don't force it. In feature 008, a sentence about a background
sound stopped the voice from hearing callers. That is why the check in `int` also confirms
that callers are heard.

## The new texts

`LANGUAGE_RULE`:

```text
Start in English. Change only for a whole sentence in another language, a request for it or, at the start, two or more clear words. Names, numbers, accents and single words never count.
```

`VOICE_INSTRUCTIONS`, between the introduction and *Delegation policy*, which both stay:

```text
Personality and speaking style:
- Warm, calm and professional, like a helpful person, not a script.
- Give the answer first, in one or two short sentences, without lists, tables, links, code or markup.
- <LANGUAGE_RULE>
- Say order, invoice and phone numbers digit by digit in small groups ("eight, one, five" for 815), letters singly, amounts and dates as people do.
- Acknowledge in a few varied words ("Sure, one second.") only before a lookup or an action. Never twice in a row, nor when you can answer yourself.
- Never promise a result, such as a transfer, before it is reported. If something is not possible, say so once with the best next step.

Backchannel policy:
- Use moderate, short backchannels like "mm-hmm" while the caller explains something, never over an answer.
- If the caller pauses but has not finished, wait.

Interruption policy:
- If the caller interrupts, stop at once, even mid-word. Listen to the end, then answer only the newest request. After "stop" or "wait", add no words.
- After asking a question, stay silent until the caller speaks or the application sends text. Do not repeat, rephrase or follow up.
```

`VOICE_PLATFORM_RULES`, before `PROGRESS_RULES` and `HANDOVER_RULES`, which both stay:

```text
Voice conversation context:
- Your reply is spoken aloud to a caller by a voice model. Write it as natural spoken language.
- Give the answer first, usually in one or two short sentences. Do not open with a phrase such as "I'll check that".
- Do not use tables, lists, headings, Markdown, emojis, code, links or URLs. Describe the essentials in plain sentences instead.
- When there are several options, mention the two or three most relevant ones and offer to give more.
- Ask at most one question at a time.
- <LANGUAGE_RULE>
- Write order, invoice and phone numbers in digits, exactly as given.
- Never announce a result, such as a transfer, before it is known. If something is not possible, say so once and offer the best next step.
```

## Trial

A trial of these texts in a temporary copy, without any code change in this branch:

| Text | Before | After | Growth |
| --- | --- | --- | --- |
| `VOICE_INSTRUCTIONS` | 1,760 bytes | 2,198 bytes | 24.9 percent |
| `VOICE_PLATFORM_RULES` | 1,762 bytes | 2,074 bytes | 17.7 percent |
| `TEXT_PLATFORM_RULES` | 1,634 bytes | 1,717 bytes | 5.1 percent |

`VOICE_INSTRUCTIONS` has 2 bytes left within the 25 percent of FR-012. The tests of the
default texts, of the composed agent instructions and of the conversations passed, except the
one that expects today's language rule. T002 replaces it. The voice endpoint tests were too
slow to finish in the trial, with and without the new texts, so CI covers them.
