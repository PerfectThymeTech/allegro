# Data model: Simulated callers don't talk over the agent

No stored field, format or allowed value changes.

Integrity: Stored calls, times and verdicts stay as they are. Dropped words are never stored.

Transition: None. The slowest answer of an old call is worked out when it is shown, so it can become lower.

## The caller's turn in the console

| State | Event | Result |
| --- | --- | --- |
| Asked, not on purpose | The caller's sound starts | A turn, as today |
| Asked, not on purpose | The agent is heard first | Dropped; asked again after the agent's part |
| Asked, with a goodbye to come | The agent is heard first | Dropped in the same way; the call goes on |
| The caller chose to wait | The agent is heard | It listens, as today |
| Asked, on purpose | The agent goes on | A turn, as today |
| The caller's sound has started | The agent is heard | Both speak, as today |

## The caller's conversation in the runtime

| When `drop` arrives | Words for the voice | Words in the conversation |
| --- | --- | --- |
| The text model still answers | never given | never added |
| Some parts were given | the rest isn't given | removed |
| All parts were given | already there, not played | removed |

What the caller heard before the drop stays in the conversation.

## Listening sound

One stretch of the caller's speech that fits all of these:

- It lasts at most 1 second.
- It has one or two words, and each is in the list. Case, hyphens and marks don't count.
- It begins after the first and before the last sound of one part of the agent. A part
  ends after 1 second of silence.

| Language | In the list |
| --- | --- |
| All | mm, mmm, hm, hmm, hmmm, mhm, mhmm, mm-hm, mm-hmm, uh-huh, ah, ahh, aha, oh, ohh, ok, okay |
| Portuguese | uhum, aham, hum |
| French | mmh, hum |
| Hindi | हम्म, ओके |
| Japanese | ふーん, へえ, オーケー, オッケー |
| Korean | 음, 아, 오케이 |

German has no form of its own that is missing in the first row.
