# Data model: Switch between voice and text

Only one direction exists: from voice to text. The [plan](plan.md) names the files.

## What is kept, where and how long

| Content | Today | With this feature |
| --- | --- | --- |
| Words of a call without a switch | memory of the runtime, until the call ends | the same |
| Words and tool results of a call, **Switch to text** chosen | never stored | one document in the text history, same time as typed words |
| The same, but the switch failed after a write was tried | not possible | the document may exist until its time is over, and another press adds its own. The page says so, and it never gets the id |
| The same, but the call ended by itself or with **End** while saving | not possible | the document may exist until its time is over. The notice said so before, and the page doesn't start text |
| The same, stored, but text never starts | not possible | the document stays until its time is over |
| Words in the half sentence at the moment of the switch | never stored | part of the document |
| Backups of the store | have typed words | also have these words, for the time of the backups (7 days by default) |
| Words after a lost connection that weren't saved | deleted at once | the same |
| Audio | never in the history | the same |
| Record in Conversations | no words | no words; the id of the other entry |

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
- **continuedFrom** (new, optional): the id of the voice entry. Left out when empty, so
  documents of today stay the same.
- **policyHash** (new, optional): the fingerprint of the version that the call used. A text turn with
  another fingerprint is refused like an unknown conversation. Left out when empty.

Each later text turn writes the whole document again and keeps `continuedFrom` and `policyHash`.

Integrity: The copy is made before anything of the call is deleted, and the document is complete or not written at all. Each press has its own new id. Within one press, a later write replaces the document of this press, so it can't leave two. Nothing is read back: a write without a clear confirmation counts as failed, and its id is never sent. So text can't start with an older copy. The last write is compared with the call, and the call ends in the same step, so nothing can be missing in between. Only the sentence that the agent is just saying can be shorter in the document. The limits of today apply (256 KiB, 2,048 entries, 512 KiB); a conversation above them can't switch. Only one switch of a call runs at a time, so two can't both win. `create` refuses an id that exists, and `replace` needs the etag of the write before. An entry with `atMs` is still refused.

Transition: No migration. Old documents and records load unchanged, because every new field is optional and left out when empty. A record with a link is sent only to a console that asks for it, as with the field for the voice today.

## Record (stored, existing)

- **linkedId** (new, optional) on both entries: the id of the other one. The entry of the call gets it
  when the call ends with a switch, the text entry when it starts. A text entry exists only after the
  first message; until then, and after it has expired, the id leads to an entry that isn't available.
- **switchCount** (exists) stays 0 on both entries, because each of them has one channel.

## States of a switch to text

```text
voice live → saving → saved, nothing new → voice ends, slot released → text live
               │  ↑                                                  └→ text can't start: thread
               │  └ something new, within 4 seconds                     stays, the button tries again
               ├→ refused before a write: nothing stored, voice live, one sentence
               ├→ failed after a write was tried: voice live, the sentence adds that the words may
               │  be kept; the next press starts with a new id
               └→ the call ends by itself, or End was chosen: the end of today, no text
```
