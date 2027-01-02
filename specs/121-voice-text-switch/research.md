# Research: Switch between voice and text

## Decisions

### One document is written at the switch, not during the call

- **Decision**: The runtime copies the history of the call into one text conversation when the person
  chooses **Switch to text**, and ends the voice only after the store has confirmed it.
- **Rationale**: Without a switch, nothing is stored, as today (Q2). If the store fails, the call
  goes on. The existing text history, its time limit, its owner check and its size limits are reused.
- **Alternatives considered**: Writing after every exchange survives a restart, but stores the words
  of every call. Sending the words through the browser would let the browser change them.

### Saving is repeated until nothing is new

- **Decision**: After each confirmed write, the runtime compares the document with the call and writes
  again if something is new, for at most 4 seconds for each press (Q7). The call ends in the same step
  as the last comparison.
- **Rationale**: The agents work on while the store writes, and the last words can arrive late. One
  press is enough, and text has everything that was understood. The runtime reads on while it saves,
  because a playback that already waits for some seconds could otherwise reach its limit of 8 seconds,
  and **End** and a lost connection would be noticed late.
- **Alternatives considered**: Saving once and refusing when something is new would make the person
  press again. Pausing the agents while saving would change the call for a switch that can still fail.

### Each press has its own id, and nothing is read back

- **Decision**: A new press gets a new id. A write without a clear confirmation is a failure (Q8).
- **Rationale**: With one id for each call, a second press could take the older copy as its own, and
  everything said in between would be missing. It is also less code.
- **Alternatives considered**: Reading the older copy and replacing it needs 8 to 15 lines more. Deleting
  it after a failure needs the same store that just gave no answer.

### The id travels on the message that ends the call

- **Decision**: `ended` gets an optional `conversationId`.
- **Rationale**: The trial first sent a message of its own. It never arrived, because the runtime
  drops waiting messages when a call ends. One field is also less code.
- **Alternatives considered**: Waiting until the queue is empty would change the end of every call.

### The conversation keeps the fingerprint of its version

- **Decision**: The document has `policyHash`. A turn with another fingerprint is refused.
- **Rationale**: The fingerprint covers only the content of the version. A draft that wasn't changed
  gives the same one, so the normal way to start a text test works, including its editor check.
- **Alternatives considered**: Keeping the frozen draft of the call lets a changed draft go on, but
  lives only 15 minutes, needs its own rules, and could skip the editor check.

### A second try of the first message continues the same entry

- **Decision**: The text entry starts with the first message. If this message fails and is sent again,
  the entry that exists is continued.
- **Rationale**: Today the writer refuses to create an entry twice, and the turn would be missing. So
  the writer looks whether the entry exists. The typed words in the history can't tell this, because
  condensing a long history removes them. A look can miss an entry that was just written, so a refused
  creation leads to one more look.
- **Alternatives considered**: Creating the text entry at the switch would leave an empty conversation
  when nobody writes.

## Size

This feature (voice to text, two entries that name each other) was written as real
code in a throwaway copy, formatted, linted and type-checked. It isn't part of this branch. It has
**410 new lines**, counted with `git diff --numstat`. With the real runtime and a stand-in for the
store, a switch gave the right result when the store confirmed, lost its answer, refused and gave no
clear answer. The trial still read the document back and didn't compare; both changed with Q7 and Q8, so
this part is an estimate now. The page code was only checked for its form, never run in a browser.

Existing tests on the trial copy: of 774 console tests, 771 passed. The 3 failures come from two
tests of *Conversations* that compare complete values and don't know the field for the link yet. The
runtime tests for voice, text and records showed no failure, but every run was cut off by its time
limit, the longest after about two thirds. So the runtime part isn't proven; the complete suite runs
when the feature is built.

The left-out parts were only read, not written. With them, the feature would need about 885 lines: 110
for going on after a lost connection, 105 for one entry, and 260 for the switch to voice.

## Independent review of privacy and access

A separate review agent, which had no part in the design, read the drafts and the code on
2027-01-02. It changed nothing and ran no tests.

**Result**: Nothing in the design lets one person read or go on with the conversation of another.
The longer keeping and the rule for who may go on are safe **if the points below are changed**.
No finding is CRITICAL or HIGH. All points for this feature are in the design now. The review also read
the parts that were left out later: "1" is going on after a lost connection, "3" is the switch to
voice, and "smallest" is what is built.

| Finding | Level | Part | What changed |
| --- | --- | --- | --- |
| R1: after a lost answer, the words may be stored although the page says they aren't | MEDIUM | smallest | The page says that the words may be kept as soon as a write was tried, and the notice says it before. One id for each call was replaced by Q8 |
| R2: the page says today that no transcript is stored | MEDIUM | smallest | A sentence next to the button names words and tool results, and that they are deleted automatically |
| R3: a tool that is still running is missing in the copy and could run twice | MEDIUM | smallest | The entry for the open request names the tool and says that it may have finished |
| W1: the stored conversation isn't bound to its version | MEDIUM | smallest, 3 | Fingerprint in the document, checked at every turn |
| W2: the copy of a draft disappears when the voice ends | MEDIUM | smallest | No copy is needed; an unchanged draft has the same fingerprint |
| W3: a kept copy could skip the editor check | MEDIUM | smallest | The normal ticket with its check is used |
| W4: saving and ending can overlap | MEDIUM | smallest | A switch is refused once the end has begun |
| R5: two documents become untrue | LOW | smallest | `docs/security.md` and `docs/runbooks/text-history.md`, also half sentences and backups |
| W5: the runtime can't tell an application from a person | LOW | smallest | The console refuses `switch` for applications |
| R4: a closed tab looks like a lost connection | MEDIUM | 1 | Not needed, the part was left out |
| Held words: timer, sixth person, taking and storing, logs | LOW | 1 | Not needed, the part was left out |
| The document is read before the place is reserved | LOW | 3 | Not needed, the part was left out |

Checked and in order: the owner comes from the signed permit and is the partition of the store; an id
of somebody else reads like an unknown one; tickets work once; one place for each person; two writers
can't both win; switched and typed conversations have the same time limit; nothing is stored without
a switch; logs have no words.

Not checked by the review: how a closed tab ends the connection, crash dumps, and the code itself,
which doesn't exist yet. Before the merge, the same two questions are reviewed again on the real code.

## Independent review of the real code

The same two questions, how long spoken words are kept and who may go on, were reviewed on the built
code on 2027-01-02. The agent had no part in the work, read every changed file with the points of the
first review, changed nothing and ran no tests.

**Result**: No finding is CRITICAL, HIGH or MEDIUM. Nobody can read or go on with the conversation of
another person. Every point of the first review that applies to this feature is done in the code. Four
points are LOW. All four are repaired, each with a test first:

| Finding | Level | What changed |
| --- | --- | --- |
| A switch that was interrupted because the call ended left no log line (FR-014) | LOW | It is logged as a failure, without words or ids |
| With a request made by hand, testers could go on with their own **typed** conversation under another published version, because typed conversations store no fingerprint (FR-010) | LOW | The console only accepts the id of a call that it has just switched |
| The opened other entry could close when a list that was still loading arrived (FR-013) | LOW | It stays open |
| **Show more** didn't mark the row of the opened entry | LOW | The row is marked |

The same agent then read the four repairs and found no new problem.

The second repair works because the console runs as exactly one replica. If the console restarts between
the end of the call and the start of the text, going on is refused.

Known and left as it is:

- For a tool that is still running, the text agent is told that it may have finished. Nothing technically
  stops it from calling the tool again, and the spec asks for no more.
- If the person switches before the first greeting is understood, text may say a second time that the
  agent is an AI.

No test covers: a role that is lost while going on, two text turns at the same time in a switched
conversation, an application that sends an id to go on with, and the time limit of a copy that a failed
try left.
