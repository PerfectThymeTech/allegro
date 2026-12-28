# Decisions: Correct seven small flaws in Console v2

## The bell uses the read of Retry

`NotificationsState.retry` clears the last error and reads at once; only the latest
answer counts. Rejected: a parameter that lets `refresh` skip its limit, because the
timer and new pages use the same event and a mistake there would read too often.
Rejected: a shorter limit, because the list could still be old after a publish.

## The field is off, not only read-only

The issue asks for a field that is off like **Send** and the microphone. A read-only
field looks ready and takes the focus. A field that is off can't keep the focus, so it
moves to **New session**, which is the next step that the field names. Rejected: only
another placeholder in a read-only field.

The page can't write in other moments too, for example while it connects or stops.
There the text would be wrong, so the field stays read-only as today. The same holds
while a cleanup isn't confirmed: a new session isn't possible then.

## A text without a period

The issue rules out passing the period to the console. The runtime can delete after
one day or after 30, so the texts name what is always true: the owner and the
automatic deletion. The confirmation of a replay has the same flaw and gets the same
answer. The texts about recordings stay, because recordings always end after 30 days.

## One width for the numbers

The list is a set of separate rows, so a column can't take its width from the widest
badge. A minimum width for three digits is enough for 999 revisions. Rejected: one
grid for the whole list, because it would change a component that other pages share.

## The logo keeps its box

The drawing area of the word goes on after the word ends, which is why the logo looks
shifted to the left. Ending the area with the word and centering both parts corrects
it. Rejected: a narrower box, because an existing test and the page rely on its size.
Rejected: moving the logo by a fixed number of pixels, because it hides the cause.
