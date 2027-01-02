# Data model: The caller of a conversation

## KnownCaller (new, runtime)

The one form for the signed start, the running conversation and the stored text conversation.

| Field | Rule |
| --- | --- |
| `reference` | exactly 64 characters of `0-9a-f`, made by the program. Only a key for finding and comparing, never a value that a tool can use. Hidden when the object is printed |
| `level` | `unknown`, `recognized`, `confirmed` or `strongly_confirmed` |
| `source` | who set the current reference and level: `test`, `contact_center` or `tool`. A check replaces reference, level and source together |
| `testName` | 1 to 40 characters. Required with `test`, allowed with `tool` (a check in a test), refused with `contact_center`. Hidden when the object is printed |

A start accepts only `source: test` in this feature. The form knows the other two already, and
nothing can write them yet.

## CallerChoice (new, console)

What the browser may send.

| Field | Rule |
| --- | --- |
| `name` | spaces around it are removed, and letters with accents get one spelling (NFC). 1 to 40 characters, all printable, with at least one letter or digit and none of the characters that only look empty. After NFKC no at sign and at most three digits of any script |
| `level` | one of the four levels |

The console makes the reference of a made-up caller: SHA-256 over a fixed word for this use, the
tenant, the signed-in tester and the name, with a separator that none of them can contain. So the
same tester and name give the same reference, and another tester or tenant gives another one.

## New fields of existing entities

| Field | Rule |
| --- | --- |
| `StartPermit.knownCaller` | optional. A `KnownCaller` with `source: test`. Never `null`, and never together with `origin` |
| `TextConversation.knownCaller` | optional. The `KnownCaller` of the conversation, the same at every save |
| `Record.testCaller` | optional. 1 to 40 characters, only in the details of a test. Hidden when the object is printed |

## Where it's kept and how long

| Place | What | How long |
| --- | --- | --- |
| signed start | the whole caller | at most 30 seconds, for which a start is valid |
| running conversation, in memory | the whole caller | until it ends |
| stored text conversation, `knownCaller` | the whole caller, for the next message | as long as the conversation today, 1 day in every deployed environment |
| details in Conversations, `testCaller` | only the made-up name | as long as the details today, 30 days for a test |
| logs | only `caller_level` | as today |
| what a model, a tool or a judge gets | only the sentence about the level; a tool and a judge get nothing | not kept |

Integrity: The caller comes only from the verified signed start. The running conversation has it as a value that can't be changed. A later text message takes the stored caller, also when none is stored, and its own start has no effect. A switch from voice to text writes the caller of the running call. `testCaller` is accepted only in the details of a test. Forms refuse unknown fields, `null` and a part without the others.

Transition: No migration. Both new fields are left out when empty, so documents from before this feature load unchanged and have no caller. A conversation without a caller is stored byte for byte as before. An older runtime can't read a document that has a new field: see *Recovery* in the [plan](plan.md).

## States

```text
start without caller ─► no caller, level "unknown" ─► end
start with caller    ─► caller and level fixed ─► handovers, messages, switch: the same ─► end
```

No state is carried into the next conversation.

## Why the later steps need no other form

| Step | What it does | What it uses |
| --- | --- | --- |
| #761 | a customer's tool raises the level during a conversation | replaces reference, level and source together, with `source: tool`. The name stays only if the conversation is a test. The stored caller already wins over each later start |
| #730 | a contact center names the caller at the start | the same claim with `source: contact_center` and without `testName`. The rule for the start gets this source |
| #738 | memory finds earlier conversations | `reference` has a fixed length and a simple alphabet, so it can be a key |

Rules for these steps, from the [independent review](research.md#independent-review-of-security-and-privacy):

- A level with `source: test` is only chosen, never checked. #761 never gives real data for it.
- #738 keeps memory of tests and real calls apart by the origin of the conversation, not by `source` alone.
- A customer number that a tool needs is kept apart from the caller, with its own protection and
  time limit. It never gets into `reference`.
- For real callers the reference is made with a secret key (HMAC-SHA-256, key in Key Vault), with its
  own prefix for each purpose, customer and kind of number. A plain hash of a phone number can be
  guessed. #738 needs a plan for changing the key, because a new key gives new references.
- The browser of a tester can read the signed start, and so the reference of its own made-up caller.
  A real caller's reference must not take this way.
