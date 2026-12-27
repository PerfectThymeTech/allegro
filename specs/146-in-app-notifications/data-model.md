# Data — #146

One container `notifications` in the console's database, partition key `/owner`,
default expiry 2,592,000 seconds (30 days).

## Event

| Field | Rule |
| --- | --- |
| `Event.id` | Type and subject, for example `revision-published:revision-…`. The same event has the same ID |
| `Event.owner` | Always `events` |
| `Event.type` | A known type; now only `revision-published` |
| `Event.audience` | One or both of `editor` and `tester`, without repeats |
| `Event.at` | Time of the event with time zone |
| `Event.revision` | Revision number, 1 or higher |
| `Event.person` | Display name, up to 256 printable characters, may be empty |

Unknown fields are refused when an event is sent. No text, prompt, note or
conversation has a field. When listing, a damaged event or an unknown type is
skipped and logged without content.

## Reading record

| Field | Rule |
| --- | --- |
| `Reading.id` | Always `reading` |
| `Reading.owner` | `person:` and the signed-in person's ID |
| `Reading.read` | IDs of read events with their event times. Those older than 30 days are dropped at each change, and only the newest 200 stay |

## Templates

| Type | Title | Detail | Icon | Page |
| --- | --- | --- | --- | --- |
| `revision-published` | R13 published | Published by Kim Lee, or "Published by a colleague" | `i-release` | Editors: `/releases?revision=13`; testers: `/` |

Integrity: An event is only created, never changed, and a second one with the same ID is refused. A reading record changes only if its ETag still matches; otherwise it is read again and the change repeated, five times at most. Marking adds only events that the person can see now.

Transition: The container starts empty, and no existing record changes. A person without a reading record has read nothing. Removing the switch removes the container and no other data.
