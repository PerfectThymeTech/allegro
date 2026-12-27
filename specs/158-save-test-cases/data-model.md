# Data - #158

Nothing new is stored. Datasets, cases, versions and limits are those of
[#119](../119-evaluation-foundation/data-model.md).

## Case

| Field | Test Lab starts with | Conversation starts with |
| --- | --- | --- |
| Turns | The caller's turns, spoken ones as understood | Empty |
| Name, scenario, expected outcome | Empty | Empty |
| Expected agent | "Any agent" | "Any agent" |
| Channel | Text, not shown as a choice | Text, not shown as a choice |

Shown but never saved: the agent that answered last or, for a conversation, its agents, tools,
outcome and last agent.

## "Test Lab saves"

Created by the first save with a fixed item ID, source `chats`, use `exploratory` and the one case.
Afterwards it is an ordinary dataset.

## Save

The form and the choice of dataset can't change while a save runs or its result is unclear.

1. Without the confirmation, or with a missing or invalid field, nothing is sent.
2. Read the latest version. For "Test Lab saves", "not found" means version 0 without cases.
   An archived dataset ends the save: nothing can be added to it any more.
3. After an earlier attempt: if the version it would have written exists by now, ask the existing
   `wrote` whether it is the editor's own with that content. If so, the case is saved. Done.
4. If a case has the same name, ask for another one.
5. Add the case at the end and save with the version read. On a conflict go to 2, three attempts in
   all. The same goes for "no room for a new dataset", because someone may just have created
   "Test Lab saves" in the last place.

An attempt without a clear answer stays open until its version exists or the dataset is archived.
As long as one is open, every other refusal leaves the result unclear, never "nothing saved".

| Result | Dialog |
| --- | --- |
| Saved, also with a pending audit record | Closes; the page links to the dataset |
| Three conflicts, or an earlier change is still being recorded | Nothing saved; try again |
| `unavailable` or 10 seconds over, before a save was sent | Nothing saved; try again |
| `unavailable` or 10 seconds over, after a save was sent | Unclear; **Save** looks for the case first; **Cancel** still works |
| Full dataset, not found, no room for a new dataset | Nothing saved; choose another dataset |
| Archived | Says so; choose another dataset |
| Problem with a field | Nothing saved; the reason stands at the field |
| `forbidden` | Nothing saved; says that the editor role is needed |

Everything entered stays in every row but the first.
