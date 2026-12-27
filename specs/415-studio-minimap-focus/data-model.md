# Data model: Focused buttons and cards stay clear of the Studio minimap

No stored data, field or format changes. Only the way a row is found changes:

| Row in the handover list | Found by, before | Found by, now |
| --- | --- | --- |
| Handover to a colleague | ID | Kind and ID |
| Connection to a community | ID | Kind and ID |

The kind was already part of each row. The place and zoom of the canvas are kept
in the browser as before.
