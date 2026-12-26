# Contract: page addresses with a selection — #134

Compatibility: additive. `/studio` and `/channels` without a parameter work as
before, and the legacy shell ignores both parameters. No endpoint, stored
document or accepted sign-in return address changes.

| Address | Result for a signed-in editor |
| --- | --- |
| `/studio?agent=<agentId>` | Agent Studio opens with that agent selected. |
| `/studio?agent=<unknown>` | Nothing is selected and the page says "Item unavailable". |
| `/channels?section=<section>` | Channels opens that section: `voice`, `text`, `handovers` or `service`. |
| `/channels?section=<unknown>` | Channels opens Voice. |

- The page removes the parameter from the address after using it, unless the
  address has a different value by then. If the parameter appears more than
  once, cleanup leaves it untouched if any value differs from the one used.
  It adds no history entry.
- Unpublished edits stay, as when the page is opened from the sidebar.
- Users without the editor role get **Role required**, as today.
- Someone who is signed out lands on the page without the selection.
- An empty parameter counts as none. Other parameters are ignored.
- Values are data only: compared with known IDs and never shown or run as code.
