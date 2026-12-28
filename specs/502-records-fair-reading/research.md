# Research: Records: fair reading, longest storage time and corrected documentation

## R1: How a newer read ends the older one

- **Decision**: the console keeps the newest turn per person in memory. A turn wraps each read in an `asyncio.timeout` without a deadline, and a newer turn sets the deadline to now.
- **Rationale**: the page's code already turns a failed read into a message with a button. An ended read arrives there as one more failed read, so no new state is needed. Tried on 2026-12-28 in a scratch copy, with a stand-in for the runtime that has four places:

  | Case | Result |
  | --- | --- |
  | Five tabs of one person read, then a second person | 2 places taken, 0 refused, 4 reads ended. The four older tabs show the failed message and none stays loading |
  | The oldest tab tries again afterwards | Works |
  | The same tab loads again while it reads | The old read ends, the new one shows its rows, and no message appears |
  | One tab has its list and reads the number, then another tab loads | The first keeps its rows and says that the number is unavailable |
  | After all reads | No person is remembered |

- **One turn for the list and the number**: with a turn per read, the number of an older tab would start after the newer tab's list and end it. The older read would win.
- **Where**: the runtime sees only the identity of the console, so it can't tell people apart. The limit counts within one running console, as the spec assumes.
- **Alternatives considered**: canceling the page's task would also stop changes of its state halfway and could leave a tab loading. A queue per person would let old tabs delay the newest one.

## R2: How often the runtime pauses

- **Decision**: every 10 records.
- **Rationale**: measured on 2026-12-28 with 20,000 made-up records per read, on the machine of this session. The table shows how long other work waits between two turns, as median and 99th percentile:

  | Pause every | Summaries, median / p99 | Whole records, median / p99 | Whole read, summaries / whole records |
  | --- | --- | --- | --- |
  | 100 records (today) | 1.06 / 1.25 ms | 2.83 / 3.21 ms | 0.22 / 0.57 s |
  | 25 records | 0.26 / 0.30 ms | 0.71 / 0.81 ms | 0.21 / 0.57 s |
  | **10 records** | **0.11 / 0.12 ms** | **0.28 / 0.32 ms** | **0.21 / 0.57 s** |
  | 1 record | 0.01 / 0.02 ms | 0.03 / 0.04 ms | 0.26 / 0.61 s |

  Ten makes the wait ten times shorter, and the read takes as long as before. A pause after every record makes summaries about 20% slower.
- **Limits**: one machine, small records and no live calls. Measuring reads together with live calls stays in [#287](https://github.com/PerfectThymeTech/allegro/issues/287).
- **Alternatives considered**: a pause after a fixed time needs a clock and is harder to test.

## R3: Where the name is removed

- **Decision**: on the server, when the page's state is filled. The page only leaves out an empty fact.
- **Rationale**: a fact that is only hidden would still be in the data that the browser gets.
- **Alternatives considered**: removing the name in the try service would change what it returns to every other caller, for no gain.

## R4: How to guard the start order

- **Decision**: a test reads the text of `container_apps.tf` and of the module `data-store`.
- **Rationale**: the changes in a Terraform plan hold no dependencies, so Terraform's own tests can't see that one is gone. The test file for the settings reads `container_apps.tf` as text already.
- **Alternatives considered**: `terraform graph` needs initialized providers and gives a text that has to be searched as well.

## R5: What connects a record with other data

- **Decision**: name the conversation id as the one connection, for text, for voice and for an evaluation run or try.
- **Rationale**: `conversationId` of the stored text conversation is the `id` of its record, and the evaluation container keeps it with the entry of a run or a try. `runId` and `itemId` exist in the schema, but the console doesn't send them, as [conversation-endpoints.md](../../docs/conversation-endpoints.md#record-fields-and-compatibility) says.
- **Alternatives considered**: removing the two fields from the schema would change a stored format, which the issue rules out.
