# Data: records that are switched off

Nothing is stored. The new values live only in memory.

| Where | Value | Set | Cleared |
| --- | --- | --- | --- |
| Shared live read of the server | off | the read answers `records_off`; the kept values are dropped | any other result |
| Shared figures of the server | none; a failure of its own kind | the read answers `records_off`; the kept figures of all ranges are dropped | not kept |
| Overview of one tab, live and figures | off, one each | the shared read says off | any other result |
| Conversations of one tab | off | a read of the rows, the number or more rows answers `records_off` | any other result of the rows |

While a tab reads again, it keeps the last value, so the page doesn't flicker.

## What a page shows

| Overview: live | Overview: figures | Result |
| --- | --- | --- |
| off | anything | empty state |
| anything | off | empty state |
| not off | not off | cards, each with its own loading state, values or error |
