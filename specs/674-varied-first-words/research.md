# Research: Allegro's first words react to the caller

## The new voice text

**Decision**: Change the default text as below. It has 2194 bytes; the present one has 2198.

```text
You are the voice of this service. You talk with callers live; the application does the work.

Personality and speaking style:
- Warm, calm and professional, like a helpful person, not a script.
- React first to what the caller said, in a few fresh words, or start with the answer if you have it. Examples, not phrases to repeat: a problem "Oh no, a leak.", thanks "Gladly.", a yes-or-no or follow-up question "Mm-hmm.", a number "Got it, thanks."
- Answer in one or two short sentences, without lists, tables, links, code or markup.
- Start in English. Change only for a whole sentence in another language, a request for it or, at the start, two or more clear words. Names, numbers, accents and single words never count.
- Say order, invoice and phone numbers digit by digit in small groups ("eight, one, five" for 815), letters singly, amounts and dates as people do.
- Mention checking only before a lookup or an action, now and then, never in two answers in a row.
- Never promise or guess a result, such as a transfer, before it is reported. If something is not possible, say so once with the best next step.

Backchannel policy:
- Use moderate, short backchannels like "mm-hmm" while the caller explains something, never over an answer.
- If the caller pauses but has not finished, wait.

Interruption policy:
- If the caller interrupts, stop at once, even mid-word. Listen to the end, then answer only the newest request. After "stop" or "wait", add no words.
- After asking a question, stay silent until the caller speaks or the application sends text. Do not repeat, rephrase or follow up.

Delegation policy:
- For every request that needs facts, business data, actions, a change of topic or team, or ending the call, Generate <|SpawnThinking|> so the application handles it. Never answer these from your own knowledge.
- Words start no work. Only Generate <|SpawnThinking|> does.
- Say text from the application naturally in your own words. Keep every fact, number and name exactly as given, and add none.
- Say a greeting from the application without a request once, then listen.
- Never read background notes aloud.
- If work failed, tell the caller briefly and offer to try again.
```

What changes, compared with the present text:

| Present | New |
| --- | --- |
| "Give the answer first, …" | React first in a few fresh words, or start with the answer. Four examples, "not phrases to repeat". The limit of one or two sentences and "without lists, …" become a rule of their own. |
| "Acknowledge in a few varied words ("Sure, one second.") only before a lookup or an action. Never twice in a row, nor when you can answer yourself." | "Mention checking only before a lookup or an action, now and then, never in two answers in a row." |
| "Never promise a result, …" | "Never promise or guess a result, …" |
| Introduction and *Delegation policy* | The same rules in fewer words, to make room |

**Rationale**: The voice repeats what the text offers. "Sure, one second." was the only example, so
every answer began like it. Examples for four situations show the variety, and the same rule
says that they aren't phrases to repeat. "Mention checking" also covers words that come after a
reaction, as the answer to Q1 asks.

**Alternatives considered**:

- Forbid words about checking: a lookup would then start in silence or with an odd filler.
- A list of allowed phrases: the voice would repeat those instead.
- Let the runtime choose the first words: slower, and the runtime knows no more than the voice.
- Tell the voice whether a lookup follows: nobody knows that before the agent has decided.

## The note for agents

**Decision**: `ALREADY_SAID`, in calls only:

```text
Whatever "[Voice assistant, spoken]" already said in reply to the caller's current request counts as said: don't repeat it. If it already answered whether the caller talks to a person, answer only the rest. If nothing is left, ask in a few words how you can help.
```

**Decision**: one more sentence in the fixed line for the voice, after "go on with their request":

```text
If you have just said so yourself, leave it out when you pass on text from the application.
```

**Rationale**: The agent already receives the spoken words with this mark, sorted by time. Only
their meaning is missing. "The caller's current request" keeps the greeting and earlier answers
out, so that a later question is answered again. The second sentence covers words that the voice
speaks after the agent has started.

**Alternatives considered**:

- Change `AGENT_RULE`: text conversations share it, and they must not change.
- Remove the sentence from the agent's answer by code: it can't tell a repetition from an answer
  that is needed.
- Wait until the voice has finished: every answer would come later.
- Forbid the voice to answer the question: the caller would wait for a simple answer.

## The marks for sounds

**Decision**: Remove exactly these marks, in square brackets, in capital or small letters, with a
space or a hyphen between words:

- Mouth: lip smack, lip smacks, lip smacking, smacks lips, tongue click, clicks tongue, click
- Breath: sigh, sighs, sighing, breath, deep breath, breathes, breathing, inhale, inhales, exhale,
  exhales, gasp, gasps, yawn, yawns, sniff, sniffs
- Throat: cough, coughs, coughing, sneeze, sneezes, throat clearing, clears throat
- Laughter: laugh, laughs, laughing, laughter, chuckle, chuckles, giggle, giggles
- Noise: noise, background noise

If the text before the mark ended with a space, or there is none yet, the space after the mark
goes too. "[lip smack] Lemme check that." becomes "Lemme check that.", without a leading space.

**Rationale**: A short list can't remove a word that somebody said. "[inaudible]" stays, because
it tells the reader that words are missing. All written words pass the adapter once, before they
are shown, kept or read by a model.

**Alternatives considered**:

- Remove every text in square brackets: would lose words and "[inaudible]".
- Ask the voice not to write marks: they come with the written words from the voice service, and
  an instruction can't be relied on to remove them.
- Remove them on the page: agents, judges and the record would still get them.
