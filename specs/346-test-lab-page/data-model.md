# Display data

Nothing new is stored, sent or logged. The page uses the session, thread and
notice states in [#132's data model](../132-test-lab-conversation/data-model.md),
with the same limits and cleanup.

The only new rule is which page `/test` shows:

| Console selection | `/test` |
| --- | --- |
| None, or today's console | Today's test page |
| v2, valid (`int` with its display settings) | Test Lab page |
| Invalid | The management app doesn't start |

In either console a user without the needed roles gets **Role required**, and
the server refuses a permit. The current agent is always shown as "Agent".
