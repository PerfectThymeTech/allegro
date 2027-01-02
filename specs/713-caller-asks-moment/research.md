# Research: A caller who asks for a moment gets it, also when the voice stays quiet

## Trial of the design

The results come from a scratch copy outside the repository, with the composed runtime, the
scripted double of the voice service and an idle limit of 30 seconds. Nothing was measured in
`int`.

| What is said | Before | With the planned fix |
| --- | --- | --- |
| "One moment, I have to look for it.", no answer | question at the idle limit | question after 60 seconds |
| "Einen Moment, ich muss nachsehen.", no answer | question at the idle limit | question after 60 seconds |
| "One moment." and the answer "Of course." | question at the idle limit | question after 60 seconds |
| The same, then "It's order twelve." | question at the idle limit | question at the idle limit |

With the trial code, all 104 tests of `test_idle_question.py`, `test_voice_session_end.py` and
`test_content_privacy.py` passed, a few added cases included. The existing cases kept their
expected results. Only the helper of the unit tests now passes the caller's words.

**Not covered**: the repository check and the rest of the backend tests. The tasks and CI run them.

## Decisions

**D1: Remember when Allegro spoke.** The maintainer's rule needs the moment at which Allegro last
spoke. The words that the class keeps today can't tell: it drops those of Allegro that overlap the
caller's words. If "Of course." overlaps the end of "One moment.", a later "It's order twelve."
would then seem to belong to the same turn. The starts are therefore kept on their own.

**D2: The start of the caller's words decides.** With their end, words that overlap Allegro would
be cut off from the turn they belong to.

**D2a: The turn is worked out when the silence is decided.** Starting it afresh while words arrive
goes wrong if a transcript is late: Allegro's earlier words between "One mo" and "ment" dropped the
first piece, and "Of course." after "It's order twelve." ended nothing. The review found both.

**D3: A list of its own for the caller.** Adding the phrases to the present list would also let
Allegro's "One moment please, I'm checking." count, which the existing tests rule out.

**D4: A pause separates two words.** The pieces are joined directly, with a space only where the
next piece starts at least 0.3 seconds after the previous one ended, or on another connection, whose
clock can't be compared. The double of the voice service sends pieces that carry their own space.
Whether the service always does this between two sentences isn't known.

Rejected after the review: a second comparison with spaces between all pieces. It made "hold on" out
of "Can I hold on" + "to the receipt?" ([maintainer's
decision](https://github.com/PerfectThymeTech/allegro/pull/714#issuecomment-8297287604)).

**D5: Spoken forms in the list (agent decision Q4).** The issue gives its phrases as examples. In
the trial, a list without "ich schau nach" and "ich schau mal nach" missed both. The additions
are near variants of the listed phrases, and a wrong match only delays the question.

Rejected: deciding by sentences or pauses, and ending the moment at a handover. The maintainer
chose the whole last turn instead (Q1, Q2).

Rejected: asking a model. The issue rules it out, and it would cost time and money in every call.

Rejected: making the voice say "Take your time" again. The voice text isn't part of this issue.
