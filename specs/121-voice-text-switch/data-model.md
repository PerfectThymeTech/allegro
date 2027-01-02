# Data model: Switch between voice and text

Only one direction exists: from voice to text. The [plan](plan.md) names the files.

## What is kept, where and how long

| Content | Today | With this feature |
| --- | --- | --- |
| Words of a call without a switch | memory of the runtime, until the call ends | the same |
| Words and tool results of a call, **Switch to text** chosen | never stored | one document in the text history, same time as typed words |
| The same, but the answer of the store was lost | not possible | the document may exist until its time is over. The page says so |
| The same, stored, but text never starts | not possible | the document stays until its time is over |
| Words in the half sentence at the moment of the switch | never stored | part of the document |
| Backups of the store | have typed words | also have these words, for the time of the backups (7 days by default) |
| Words after a lost connection | deleted at once | the same |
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

Integrity: The copy is made before anything of the call is deleted, and the document is complete or not written at all. One call has one text id for every try, so a repeated try can't store a second copy. After an unclear answer of the store, the id is read back once. The limits of today apply (256 KiB, 2,048 entries, 512 KiB); a conversation above them can't switch. `create` refuses an id that exists, and `replace` needs the etag, so two switches can't both win. An entry with `atMs` is still refused.

Transition: No migration. Old documents and records load unchanged, because every new field is optional and left out when empty. A record with a link is sent only to a console that asks for it, as with the field for the voice today.

## Record (stored, existing)

- **linkedId** (new, optional) on both entries: the id of the other one. The entry of the call gets it
  when the call ends with a switch, the text entry when it starts. A text entry exists only after the
  first message; until then, and after it has expired, the id leads to an entry that isn't available.
- **switchCount** (exists) stays 0 on both entries, because each of them has one channel.

## States of a switch to text

```text
voice live → saving → saved → voice ends, slot released → text live
               ├→ refused: nothing stored, voice live, one sentence
               ├→ unclear: voice live, the sentence adds that the words may be kept
               └→ saved, but text can't start: thread stays, the button tries again
```
