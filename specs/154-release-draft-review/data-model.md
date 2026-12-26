# Data — #154

Integrity: Loading uses #129's single conditional batch: the draft and its receipt are written together or not at all, and only if version, live revision and `replace` still match. Reading never writes, not even to remove an expired draft.

Transition: Drafts exist only in the disposable store, so nothing is migrated. A draft goes from absent or saved to loaded, and then to published, discarded or expired as today. Reverting the code and destroying the host removes every new field.

## Stored fields

| Field | Rule |
| --- | --- |
| Draft `draftId` | Random, set when the draft is created, kept until it ends, also when it is replaced |
| Draft `author` | Sign-in name from the session at the last save, at most 256 characters; may be empty. Deleted with the draft |
| Command `draftId` | The draft that the action belongs to |
| Command `ended` | True when the action removed the draft |
| Receipt `action` | New value `draft.load`. The receipt holds no content, revision content, item name or author name |

Replacing a draft keeps its `created` time, so the retention limit doesn't move.

## Draft row

| Field | Rule |
| --- | --- |
| `id` | `draftId` |
| `mine` | Whether the caller owns it |
| `author` | Empty when not recorded; never an account ID |
| `items` | Number of items changed when the draft was last saved |
| `savedAt` | Time of the last change |

The caller's own draft comes first, then the others, newest first. Expired drafts
and drafts of another environment or tenant are never returned.

## Draft change

| Field | Rule |
| --- | --- |
| `key` | The item key that #129 uses to discard |
| `kind`, `title`, `summary`, `added`, `removed`, `lines` | As in [#138](../138-releases-history/data-model.md#change), joined per item |
| `overlap` | Whether another draft changes the same item; names nobody |

An item that now reads the same as live has no row.

## History entry

`action` is Saved, Discarded, Updated, Loaded or Published, with `at`. Newest
first, 20 at a time. Entries disappear when their command record expires.
