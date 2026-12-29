# Data model: Check all pages of Console v2 for WCAG 2.2 AA

No stored field, format or request changes. Everything stays in the browser:

| Value | From | Used for |
| --- | --- | --- |
| Place of a card | `caller-graph-view:<origin>:<user>`, as before | A **Move** button changes it by 24 px, like a drag |
| Position and zoom of the canvas | `caller-studio-view:<origin>:<user>`, as before | Bringing an item into view changes the position and never the zoom |
| Request to move | Not stored: item, direction | From the inspector to the canvas |
| Result of a move | Not stored: moved, or at the edge | The short text beside the buttons |
