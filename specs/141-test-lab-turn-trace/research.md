# Research: Test Lab turn trace

Findings come from the code on `main` at `fee27db` and from PR #389 at `2b23c0e`.

## Where the trace is drawn

**Decision**: in the browser, by the Test Lab script, from hidden samples of the
shared components.

**Why**: the script already receives the event and draws the conversation. Timings
then never leave the page, and they disappear with the conversation. The recording
clip already uses a hidden sample.

**Rejected**: sending the event through the page's server-side state (a round trip
per turn, and timings would be kept in server memory); letting the charts take live
values (they check their numbers when the page is built, and other pages rely on
that); separate markup in the script (a second look to maintain).

## Which turn a voice event belongs to

**Decision**: the newest turn, and none if that one already has its timing.

**Why**: a voice event has no message id. The runtime sends it in three cases, and in
each the next turn's words haven't reached the page yet: when it accepts new caller
words, before forwarding them; when a new request goes to the agents; and when the
answer's first audio is played. When a turn's own words arrive after its event, its
timing is left out instead of being shown on a wrong turn.

**Rejected**: matching by time (the browser would have to measure); a new id in the
event (changes the contract of #125); keeping an unmatched event for the next message
(it could label the wrong turn).

## Two events for one message

**Decision**: a voice event ends the caller's open message.

**Why**: the page joins caller words that follow each other within a second. A caller
who interrupts would continue the same message, and one message would get two events.

**Rejected**: replacing the first event with the second (hides the interruption);
two rows of chips under one message (nobody could tell which is which).

## When the numbers don't fit

**Decision**: check only what the reader sees: phases end within the total, the text
reply ends at the total, the voice parts add up.

**Why**: agent phases may overlap the answer when an agent speaks before a later one
has finished, and shortened events leave out tools. A stricter rule would hide correct
turns.

**Rejected**: requiring that every phase starts where the one before ended.

## Names

**Decision**: add tools to the names that #389 already sends.

**Why**: one place decides who may see names, and they stay tied to one revision. The
revision document holds the id and name of each tool.

**Rejected**: a second lookup; names in the event (changes #125 and would reach every
tester).

## Target

**Decision**: a constant in its own module. No such value exists in the management
app today.

**Rejected**: a setting (the reply rules it out); a constant inside the chips module
(#149 would import from a page component).
