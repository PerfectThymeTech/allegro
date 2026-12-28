# Data model: Correct seven small flaws in Console v2

No stored field, format, period or request changes. The pages use existing values
differently:

| Value | From | Used for |
| --- | --- | --- |
| Time of publication | The revision, as before | Day, time and zone in the details |
| Time of the last read | The page's notification state, as before | Limit for the timer and new pages; opening the bell also sets it |
| Status and cleanup of the session | The Test Lab session, as before | Whether the message field is on, read-only or off |
| Role of the agent | The configuration, as before | Whether "Lifecycle" is offered |
