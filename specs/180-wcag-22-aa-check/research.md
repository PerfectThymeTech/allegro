# Decisions: Check all pages of Console v2 for WCAG 2.2 AA

## What a trial of the check found

A trial measured the ten pages and the sign-in page in both themes at 1440 and 320 px.

| Finding | Result |
| --- | --- |
| At 320 px the session warning completely covers "Test: open Test Lab" on Overview | Fails 2.4.11, corrected |
| The environment sign in the top bar is 22 px high | Passes 2.5.8: it has enough distance to the next control |
| Everything else outside the canvas is at least 24 px and never completely covered | Passes |
| A dragged card jumps back when the next item is selected, until the page is loaded again | Existing flaw, corrected, because the **Move** buttons would have it too |

The trial didn't open the account menu, the sidebar menu, the search or the notifications.
The new check does. What it finds there is fixed in the shared parts, with size, distance or
scroll margin only.

## Everything that can be dragged

| What | Way without dragging |
| --- | --- |
| Card in Agent Studio | New: the **Move** buttons |
| Canvas of Agent Studio, and its small map | New: a choice in the outline; the map also takes a click |
| Line between two cards | Existing: the dialog for a new connection |
| Slider on Channels and Judges | Existing: a click on the track |
| Audio in Datasets | Existing: a click on the bar of the browser's player |
| Height of a text field | Set by the browser; the text also scrolls |

## The warning moves the page, not itself

The confirmation message already scrolls a covered control into view and adds space at the
end of the page if needed. Rejected: a fixed scroll margin at the bottom, because it would move
pages without a warning too, and there can be nothing left to scroll. Rejected: the
warning at another place, because it would cover something else there.

## One check, compact density

Compact has the smallest controls, so what passes there passes in both. Rejected: both densities,
because it doubles the time. The trial took about 35 seconds per theme.

## Browser event between the inspector and the canvas

The positions live only in the browser, and the inspector and the canvas are separate parts of the page.
A browser event keeps it that way and answers at once. Rejected: through the server, because it
would send positions there. Rejected: buttons on the cards, because they shrink with the zoom.

## The canvas checks the edge

React Flow keeps an agent inside its community only while dragging. For a button the canvas has to
do it, with the full size of the community even if it is collapsed. Rejected: no limit,
because a card outside its community would say something wrong.

## No new test for the theme button

An existing test proves the new name and the focus for click, Enter and Space. A second
one would repeat it. The test with a real screen reader follows after the merge (#297).
