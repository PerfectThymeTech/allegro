# Data model: The end of a voice call shows the right result and every word

No stored field, format or allowed value changes. These values differ:

| Case | Stored before | Stored now |
| --- | --- | --- |
| An error follows the end of the time while parts wait | error, without the waiting parts | limit of minutes, with all parts |
| **End call** or a new live version follows an ending | cancelled, or live version changed | the first ending |
| A normal end in the middle of a part | kept only when the caller leaves | kept for both sides, with the time at which it was heard last |
| **End call**, a new live version or an error in the middle of a part | that part isn't kept | the same |
| End of the call with slow storage | the time at which the result was stored | the time at which the call ended |

The order stays: the parts first, then the result. Nothing is added after it.
