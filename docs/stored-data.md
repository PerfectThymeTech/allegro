# Which data Allegro keeps

This page is for people who check data protection, for example the data protection officer of a
customer. It says which data exists, where it is, how long it stays and who can see it. The technical
details are in [security](security.md).

Today, only tests with made-up data are allowed. What is still due before real people call is in
[#297](https://github.com/PerfectThymeTech/allegro/issues/297), and the plan is in
[#748](https://github.com/PerfectThymeTech/allegro/issues/748).

## In short

- **Allegro keeps neither the sound nor the words of a real call.** Both are gone when the call ends.
- The words of a chat stay for one day, so that the chat can go on.
- Everything is stored in the customer's own Azure subscription, in the region that the environment
  names. `int` is in Sweden. The storage has no public address.
- Allegro keeps no list of customers and no phone numbers, and it doesn't recognize anybody by voice.

## Data about callers

| Data | What for | How long | Who can see it |
| --- | --- | --- | --- |
| Sound and words of a voice call | Hold the call | Until the call ends, only in memory | Nobody. In Test Lab, the tester sees the own call |
| Words of a chat, and what tools answered | Go on with the chat | 1 day after the last message | Nobody in the console |
| Record of a conversation: times, channel, agents, handovers, tools by name, errors. No words | See how well it works | 90 days, tests 30 days | Editors and testers |

## Data from tests

Only made-up data is allowed here.

| Data | How long | Who can see it |
| --- | --- | --- |
| Recordings in Test Lab, if a tester switches them on | 30 days, or until they are deleted | The tester who made them |
| Recordings of simulated callers, if the starter switches them on | 30 days, or until they are deleted | Editors and testers |
| Runs on Quality: conversations and the verdicts of the judges | 30 days after the last change | Editors and testers |
| Datasets, judges, simulated callers and the sound of their cases | No limit. Editors archive them | Editors and testers |

Recording works only in tests. The program refuses it for every other conversation.

## Data about people who use the console

| Data | How long |
| --- | --- |
| Name of the person who published a version | As long as the version, without a limit |
| Name of the author of a draft | 30 days after the last change |
| Who changed, published, exported or played something | 30 days for changes, 1 day for recordings |
| Notifications, and which ones somebody has read | 30 days |

## Logs and backups

- **Logs** stay for 30 days. They have times, counts and error codes, never words, sound or names of
  callers.
- **Backups** of the database go back 7 days. Within that time, they can still contain data that was
  deleted.

The times for records, logs, backups and changes are values of each environment. Shorter ones are
possible.

## Which Microsoft services get data

| Service | Gets | Where it may be processed |
| --- | --- | --- |
| Text models in Azure AI Foundry | The words of the conversation, the instructions and what tools answered | Inside the EU (`DataZoneStandard`) |
| Voice model GPT-Live in Azure AI Foundry | The sound of the call and the text that the agent says | **In any region of the world** (`GlobalStandard`) |
| Speech model for tests | Made-up texts and recordings of tests | In any region of the world (`GlobalStandard`) |
| Azure Cosmos DB, Blob Storage, Key Vault, Container Apps, Log Analytics | What the tables above say | In the region of the environment |

The models don't learn from the data. Microsoft checks automatically for misuse. If something is
flagged, a sample is stored in the same part of the world as the environment, and people at Microsoft may
read it. A customer can ask for an exception, but only for models that came out before 15 January 2027. See
[Microsoft's page about data and privacy](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy).

On 2 January 2027, Microsoft offers GPT-Live inside a fixed zone only for the US, not for the EU
([list of regions](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)).
Check this list before real people call. With an EU zone, one value in the file of the environment
changes it: `sku` of the voice model.

Tools and MCP servers that a customer connects get what the agent asks them. They belong to the
customer.

## What callers are told

- **That they talk to an AI.** The program makes sure that the greeting says it once. Editors can
  change the words but can't switch it off.
- **That the call is recorded.** Allegro doesn't record real calls. If the contact center does, it
  tells the callers and asks for consent.

## Delete or give out data of one person

Nothing that Allegro keeps today has a name, a customer number or a phone number, apart from the words of
a chat, which are gone after one day. So there is nothing to search for. This changes with the memory
across calls ([#738](https://github.com/PerfectThymeTech/allegro/issues/738)). An action for it follows
in [#759](https://github.com/PerfectThymeTech/allegro/issues/759).