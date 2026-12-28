# Data model: Records: fair reading, longest storage time and corrected documentation

No stored format and no stored item changes. Two things exist only in the memory of the console.

| In memory | Holds | Ends |
| --- | --- | --- |
| Turn | Whether it is over, and its running read | With the load or "Show 50 more" that started it |
| Newest turn per person | The id of the signed-in person and their turn | With the turn |

A turn moves only forward: running, then over. It is over when a newer turn of the same person starts, or when its
load ends. A turn that is over never reads again.

The state of the Last conversation panel keeps its field for the starter. For everyone but editors it is empty.
