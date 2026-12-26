# Data model: Test Lab voice choice and Session tab

Nothing is stored. All of this lives in the page, its server-side state or the
signed permit.

## Test voice

A catalog id, or nothing for the revision's own voice.

| State | Meaning | Changes when |
| --- | --- | --- |
| none | The next voice session uses the revision's voice | A voice is picked |
| picked | The next voice sessions use it | Another one is picked, an editor picks the own voice, a tester without that role picks "Published voice", or the page is left or reloaded |
| waiting for the dialog | A voice was picked during a voice session | Confirm makes it *picked*; cancel drops it |

## New fields

| Model | Field | Rule |
| --- | --- | --- |
| `TicketRequest` | `voice` | Optional; voice mode only; must be in the catalog |
| `StartPermit`, both sides | `voice` | Optional; left out when unset; voice mode only; the runtime checks the catalog |
| `ConsoleSnapshot` | `voice` | The voice this session asked for; can't change within a session |
| `ConsoleSnapshot` | `conversationId` | Unset until known; can't change once set |

## Session facts

| Fact | Before a session | Running or ended |
| --- | --- | --- |
| Revision | Published revision | Snapshot |
| Conversation | "Starts with the first message" | Snapshot |
| Entry agent | Published revision, editors only by name | First agent of the session, editors only by name |
| Voice | Picked voice, or the revision's | Snapshot, or the revision's; "test only" if picked |
| Idle timeout | Published revision, editors only | The session's revision, editors only |
| Retention | Text and voice | The session's channel |

In a text session, Voice shows what a voice session would use, because text has no
voice. An ended session keeps its facts when the tester picks another voice.
