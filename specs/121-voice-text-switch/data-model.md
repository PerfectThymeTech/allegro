# Data model: Switch between voice and text

Parts: **base** = from voice to text with two entries that name each other. **A** = going on by
text after a lost connection, **B** = one entry for both channels, **C** = from text to voice. The
[plan](plan.md) gives the size of each part.

## What is kept, where and how long

| Content | Today | With this feature |
| --- | --- | --- |
| Words of a call without a switch | memory of the runtime, until the call ends | the same |
| Words and tool results of a call, **Switch to text** chosen | never stored | one document in the text history, same time as typed words |
| The same, but the answer of the store was lost | not possible | the document may exist until its time is over. The page says so |
| The same, stored, but text never starts | not possible | the document stays until its time is over |
| Words in the half sentence at the moment of the switch | never stored | part of the document |
| Backups of the store | have typed words | also have these words, for the time of the backups (7 days by default) |
| Words after a lost connection (A) | deleted at once | memory of the runtime for at most 10 minutes; stored only when the person goes on by text |
| Typed words, then voice (C) | not possible | the document stays; new spoken words are added at the next switch to text |
| Audio | never in the history | the same |
| Record in Conversations | no words | no words; the id of the other entry (base) or the times of the switches (B) |

The time is `text_history_ttl`: 1 day in every deployed environment, 30 days as the default of the
runtime. It counts from the last write. There is no second setting and no second store.

## TextConversation (stored, existing)

The document of `domain/text_history.py` takes the words of the call. Its partition is the key of the
owner, a hash of tenant and actor.

- **entries**: the shared history of the call in its order, without `atMs`. New kinds aren't needed:
  `caller_speech`, `assistant_speech` and `delegation_result` exist. The copy also has what the
  history doesn't have yet: the sentence being spoken (the caller's is marked `partial`) and the tool
  results of a request that is still running. If a request is open, one `progress` entry with
  the state `failed` says that it wasn't answered. If a tool was running, it names the tool and says
  that it may have finished, so that an agent checks before it uses the tool again.
- **activeAgentId, activeCommunityId, pendingDestination**: from the call.
- **continuedFrom** (new, optional; base): the id of the voice entry. Left out when empty, so
  documents of today stay the same.
- **policyHash** (new, optional): the fingerprint of the version that the call used. A text turn with
  another fingerprint is refused like an unknown conversation. Left out when empty.
- **switches** (new, optional; C): how many switches there were, at most 20.

Integrity: The copy is made before anything of the call is deleted, and the document is complete or not written at all. One call has one text id for every try, so a repeated try can't store a second copy. After an unclear answer of the store, the id is read back once. The limits of today apply (256 KiB, 2,048 entries, 512 KiB); a conversation above them can't switch. `create` refuses an id that exists, and `replace` needs the etag, so two switches can't both win. An entry with `atMs` is still refused.

Transition: No migration. Old documents and records load unchanged, because every new field is optional and left out when empty. A record with a link is sent only to a console that asks for it, as with the field for the voice today.

## Record (stored, existing)

- Base: **linkedId** (new, optional) on both entries. It names the other one.
- B instead of that: `channels` has one or two values and `switches` has up to 20 rows with offset
  and target channel. Both entries become one, so the id of the call is also the id of the text
  conversation.

## Held words (A, memory only)

Owner key, id, the copied entries, the position, the revision and the time of the loss. At most one
for each person and at most 5 in total, the same number as calls. Removed when the person goes on,
starts another test, after 10 minutes, or when the runtime stops. Never logged and never part of a `repr`. Held only after an unexpected loss, never after the tab was
closed. Taking and storing them is one step, and a sixth person gets the end of today.

## States of a switch to text

```text
voice live → saving → saved → voice ends, slot released → text live
               ├→ refused: nothing stored, voice live, one sentence
               ├→ unclear: voice live, the sentence adds that the words may be kept
               └→ saved, but text can't start: thread stays, the button tries again
```
