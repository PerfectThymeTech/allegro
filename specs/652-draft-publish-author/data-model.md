# Data model: A revision published from a draft names its publisher

No field, container or format is new. Two existing fields of a revision get a
value after a publish from a draft:

| Field | Today, from a draft | After the change |
| --- | --- | --- |
| `publication.publishedByName` | empty | the publisher's sign-in name, at most 256 characters, or empty if the sign-in has none |
| `publication.agentStamps.<agent>.changedByName` | empty for an agent that the draft changes | the same name. An unchanged agent keeps its stamp |

The draft, its receipt and the audit records keep their fields.

Integrity: The name is written in the same transaction as the revision, the active pointer and the end of the draft. It isn't part of `graphHash` or `policyHash`. If the answer of the store is lost, the stored revision is compared with the expected one, including the name.
Transition: Nothing is migrated. Revisions with an empty name, such as R16, stay valid and say "Author not recorded". Versions of the console from before this change can read both forms.
