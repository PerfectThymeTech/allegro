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
- An environment can switch on a short summary of each conversation. It is off everywhere today.
- What Allegro stores is in the customer's own Azure subscription, in the region that the environment
  names. `int` is in Sweden. The storage has no public address. The models may work elsewhere, see
  [which Microsoft services get data](#which-microsoft-services-get-data).
- Allegro has no list of customers or phone numbers. Only the words of a chat can contain such
  details, for one day. A summary can name a person by mistake. Nobody is recognized by voice.

## Data about callers

This table is about what Allegro keeps and shows. The models also get the sound and the words, see
[which Microsoft services get data](#which-microsoft-services-get-data).

| Data | What for | How long | Who can see it |
| --- | --- | --- | --- |
| Sound and words of a voice call | Hold the call | Until the call ends, only in memory. With a summary, up to 30 seconds longer | Nobody in the console. In Test Lab, testers see their own call |
| Words of a chat, and what tools answered | Go on with the chat | 1 day after the last message | Nobody in the console |
| Record of a conversation: times, channel, agents, handovers, tools by name, errors. No words | See how well it works | 90 days, tests 30 days | Editors and testers |
| Short summary of a conversation: reason, result, mood, next step and open question. A text model writes it, without digits. Only if the environment has it switched on | Find a conversation again | As long as its record: 90 days, tests 30 days | Editors |

## Data from tests

Only made-up data is allowed here.

| Data | How long | Who can see it |
| --- | --- | --- |
| Recordings in Test Lab, if a tester switches them on | 30 days, or until they are deleted | The tester who made them |
| Recordings of simulated callers, if the starter switches them on | 30 days, or until they are deleted | Editors and testers |
| Words of a call in Test Lab, if the tester chooses **Switch to text** | 1 day after the last message | Only this tester, in Test Lab |
| Runs on Quality: conversations and the verdicts of the judges | 30 days after the last change | Editors and testers |
| Datasets, judges and simulated callers | No limit. Editors archive them | Editors and testers |
| The sound of test cases | As long as a dataset uses it. Unused sound goes about a day later | Editors and testers |

Recording works only in tests. The program refuses it for every other conversation.

## Data about people who use the console

| Data | How long | Who can see it |
| --- | --- | --- |
| Name of the person who published a version | As long as the version, without a limit | Editors and testers |
| Name of the author of a draft | 30 days after the last change | Editors |
| Who changed, published or exported something | 30 days | Nobody in the console. Operators with access to the database |
| Who played or deleted a recording | 1 day | Nobody in the console. Operators with access to the database |
| Notifications | 30 days | The roles that they are meant for |
| Which notifications somebody has read | 30 days | Only this person |

## Logs and backups

- **Logs** stay for 30 days. They have times, counts and error codes, never words, sound or names of
  callers.
- **Backups** of the database go back 7 days in `int`. An environment can choose 30 days instead.
  Within that time, they can still contain data that was deleted.

The times for records, logs, backups and changes are values of each environment. Shorter ones are
possible.

## Which Microsoft services get data

Each environment chooses this for its models with the value `sku`. The table shows `int`.

| Service | Gets | Where it may be processed |
| --- | --- | --- |
| Text models in Azure AI Foundry | The words of the conversation, the instructions and what tools answered | Inside the EU (`DataZoneStandard`) |
| Voice model GPT-Live in Azure AI Foundry | The sound of the call and the text that the agent says | **In any region of the world** (`GlobalStandard`) |
| Speech model for tests | Made-up texts and recordings of tests | In any region of the world (`GlobalStandard`) |
| Azure Container Apps | Everything that passes through during a conversation. It stores nothing | In the region of the environment |
| Azure Cosmos DB | Chats, records, versions, drafts, runs, and who did what | In the region of the environment |
| Azure Blob Storage | Recordings and the sound of test cases | In the region of the environment |
| Azure Key Vault | Keys and the secret for the sign-in, no data about people | In the region of the environment |
| Azure Log Analytics | The logs | In the region of the environment |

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

Nothing that Allegro keeps about callers today has a name, a customer number or a phone number, apart
from the words of a chat, which are gone after one day. So there is nothing to search for. This changes with the memory
across calls ([#738](https://github.com/PerfectThymeTech/allegro/issues/738)). An action for it follows
in [#759](https://github.com/PerfectThymeTech/allegro/issues/759).
