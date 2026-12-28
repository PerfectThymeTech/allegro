# Data model

The code stores nothing. Its three lists live in the memory of the console and start empty.

## Unfinished sign-in

Key: hash of the sign-in cookie. Value: end, flow and return address, as today.

- `LoginFlow.private`: only MSAL's flow data, no longer the application.
- At most 10,000. A new one drops the oldest. It ends after 300 seconds or when it is used, once.
- At most 100 requests wait for the sign-in service, as today.

## Finished sign-in

`ServerSession`, unchanged.

- At most 20 for one tenant and actor. Another one ends the one that was finished first.
- At most 1,000 in total, as today. The marks of an ended sign-in in `_scoped_revocations` go with it.

## Remembered page

Key: hash of the client token. Value: account and last use.

| Moment | What happens |
| --- | --- |
| Connect | Pages that are due are forgotten. Then the owner and the limits are checked, and the last use is set |
| Refused by an owner or a limit | Nothing new is remembered, and an entry that was known stays as it was |
| Denied by the editor's own check | The connection goes. The entry goes too if it is new |
| Disconnect | The connection goes, and the last use is set |
| Due | No connection, last use longer ago than `redis_token_expiration`, and no state in Reflex |

- At most 500 for one account and 5,000 in total. A page that is known already needs no new place.
- At most 100 connections for one account and 2,000 in total.
- The account of an entry never changes.

Integrity: An entry is removed only when all three conditions of "Due" are true, or when the editor's own check denied a new page. So a client token belongs to one account for as long as Reflex has its state. For the runbook: only documents whose `id` or `itemId` is the one ID that was found are deleted.

Transition: No stored field or format changes, so nothing is migrated. After a deployment or a revert the lists start empty, and people sign in again, as at every restart. A deleted item goes from "item and versions" to "versions only" to "nothing", and each step can be repeated.

## Where the content of an item is

| Place | What | Removed by |
| --- | --- | --- |
| `evaluation-control`, item | Name, settings and other facts for the lists | The runbook, first |
| `evaluation-control`, versions | The full content of each version | The runbook, second |
| `evaluation-audit` | Who changed what and when, with the ID and no content | Expires after 30 days, with #482 |
| `evaluation-records` | Runs with the ID, the name of the caller, answers, conversations and reasons, which can repeat content | Expires 30 days after the last change, with #482 |
| Blob container `evaluation` | Audio clips of a dataset | The hourly clean-up, once they are older than 22 hours |
| Continuous backup | All documents above, but no clips | 7 or 30 days, by the tier of the account. A restore brings the item back |

The times count only while the storage is switched on. Without an item no further change happens, so its last
audit record isn't written again.
