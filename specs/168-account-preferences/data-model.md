# Data — #168

## Preference

Kept in the browser's `localStorage`, one set for everyone who uses the browser.

| Field | Values and rule | Default |
| --- | --- | --- |
| `theme` | `light`, `dark` or `system`; Reflex's existing entry, unchanged | `system` |
| `timeZone` | Absent for the browser's zone, else `UTC` or a zone name that this browser's `Intl.DateTimeFormat` accepts | Absent |
| `density` | Absent for comfortable, else `compact` | Absent |

Integrity: Each entry is checked alone whenever a page loads. A damaged or unknown value
counts as absent, and the others stay. A value is never put into a page as code.

Transition: Browsers without the entries get the defaults, so nothing is migrated. A
change writes the entry, then changes the page. When storage is refused, the choice
lasts until the reload; saved entries that can still be read keep applying. Older versions and the legacy console ignore the new entries.

## Moment

What the server sends wherever a v2 page shows an absolute time.

| Field | Rule |
| --- | --- |
| `instant` | ISO 8601 with offset; empty for a finished text |
| `text` | The words around the time with one place for it, or a finished text such as a UTC day |

A missing or invalid instant shows a dash, as today.
