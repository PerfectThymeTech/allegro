# Research: Run many test conversations by themselves

| Decision | Reason | Not chosen |
| --- | --- | --- |
| One document per run that holds the state of all its items | Start, cancel and recovery are one write, and counts are always right. About 50 KB for 200 items | One document per item: a Cosmos batch allows 100 operations, so 200 items can't be stored or cancelled at once |
| One document per answer | 51 answers of up to 64 KB could exceed the 2 MB limit of a document | Answers inside the item |
| A counter document, changed in the same batch as the new run | Two starts at the same time conflict, so limits and numbers stay right, also after old runs expire | Highest number plus one |
| Three workers with fixed callers | The limit of three needs no counting | A pool with a semaphore |
| Store an item as running before its first request | After a crash it is clear which items may have started | Store it after the first answer: a crash could repeat a conversation |
| Read the live revision before each item and turn and after the last one | The runtime also reads it again for every text turn (`composition.py`, `refresh(require_current=True)`), so its cache can't answer with an older one | A hook in publishing (excluded in Q3) |
| Wait on temporary refusals only before the first event | The runtime sends the conversation ID first, so nothing has started without it | Retry after a broken stream: could repeat a turn |
| Reuse the turn function of the Test page | One text client with one set of checks | A second client for the engine |
| `origin` as an optional signed field | The runtime can trust only the permit, and refuses unknown fields today | A header or a field in the request body |
| Audit derived from the run, with a fixed ID | It can be written again without a double, as in #119 | An outbox |
| Service calls instead of routes | #167 and #169 run in the same app | HTTP routes without a consumer |
| 10 seconds per turn in the estimate | `docs/capacity.md` has no measured average | Measuring first: there are no runs to measure |
