# Research: Store callers, datasets and judges

| Decision | Reason | Not chosen |
| --- | --- | --- |
| Pages call the service directly | #130 asks for "no new API", and pages run in the same process | HTTP routes with a contract: more code and tests for one consumer |
| One store class; tests use an in-memory container | The class under test is the one that runs in Azure | A second in-memory store, as configuration has, which can drift from the real one |
| The item keeps the small fields of its latest version (all except instructions, rubric and cases) | Lists and counts need one query and no version | A summary format per kind |
| The audit record is derived from the item document, with a fixed ID | It can be written again at any time without a double or an outbox | An outbox document per change |
| The number of items is checked under a lock in the app | Terraform fixes the app to one instance | A counter document |
| The setting is one switch, `enabled` | Container names are fixed in Terraform; the endpoint and database are already settings | A setting per container |
| Reads use the account's session consistency | One client writes and reads; the ETag stops stale changes | Strong reads |
| Versions keep the author's name without an expiry | #130 lists the author of every version, and versions never change | Only the ID: pages would need a lookup in Entra |
| Audit expiry is left to #273 | One Terraform value, as for the other audit containers | A retention job or a delete function in the app |

The issue comment of 2026-12-16 describes a wider design with its own service. The current
issue text replaced it.
