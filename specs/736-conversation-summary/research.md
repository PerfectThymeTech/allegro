# Research: A short summary after each conversation

What I read in the code, and what I tried in a trial outside the repository on 2027-01-02.

## Where a conversation ends

- **Decision**: one hook in `Observer.submit`.
- **Rationale**: voice, text, simulated callers, runs, internal failures and expiry all write their
  end there.
- **Alternatives**: hooks in voice and text (two places, easily forgotten); the sweep of the writer
  (survives a restart, but a record has no key of its owner, so it can't read the text).

## Where the summary is stored

- **Decision**: one optional field of the record.
- **Rationale**: it expires, is read and is exported with the record. Nothing else to clean up.
- **Alternatives**: a document of its own. An older runtime would ignore it, so going back would be
  easier, but the list would need a second read, and the two could expire at different times.

## How a voice call passes on its words

- **Decision**: in memory, just before the call forgets them.
- **Rationale**: nothing of them is stored, as the issue asks.
- **Alternatives**: store them for a short time. Rejected, because the issue forbids it.

## The limits of the judges

- **Decision**: a summary looks each second for a free place. It isn't stopped for a judge, as the answer
  to Q12 says.
- **Found in the code**: the runtime has no queue. It refuses a judge at once if both places are taken, and
  the console decides what happens next. A quality run asks again after 5, 10, 20 and 40 seconds, then
  each minute, for up to an hour; a message of a simulated caller is tried again in the same steps until
  the time of its conversation is over. Trying a judge by hand and having a caller written don't ask
  again: the editor sees at once that the runtime is busy.
- **Found in the trial**: after the deadline, the place stayed taken for one more step. So a place counts
  as free only when the request has ended, and a test covers it.
- **Alternatives**: own limits for summaries, rejected, because the issue asks for those of the judges;
  a judge that stops a running summary, left out by the answer to Q12, because a summary is over after a
  few seconds.

## The check before storage

- **Decision**: a small check in the runtime, in the order of the plan.
- **Rationale**: the existing check for secrets belongs to the console and to the form of its
  configuration, and the runtime can't import it. The patterns cover the same kinds.
- **Tried**: "Invoice 4711 charged twice" becomes "Invoice … charged twice", "Call 0151 234-567 back"
  becomes "Call … back", and "Room 12b" becomes "Room …b". An e-mail address, a link, a domain, a
  token, two lines, six words and a text of only digits are dropped. The error has no cause.
- **Alternatives**: a service that recognizes names (a new service, cost and delay); dropping each
  text with a digit (changed by the answer to Q2).

## Storing into a goodbye record

- **Decision**: the repository accepts a change of only the summary.
- **Found in the trial**: my first version also accepted the same goodbye written twice, and an
  existing test failed. The rule now needs a changed summary.

## Who can read

- **Decision**: the console asks the runtime only for an editor.
- **Rationale**: the check of the role at the start of each read already says whether the person is
  an editor.
- **Alternatives**: send it always and hide it on the page. Rejected by the answer to Q1.

## The log entry

- **Decision**: a random correlation id and a trace of its own.
- **Found in the code**: without a correlation id, the log already makes a random one. A new span
  belongs to the current trace, so it would link the entry to the conversation. I tried it with the
  tracing library: with an empty parent, the span starts a new trace.
- **Alternatives**: the usual ids, rejected by finding P5 of the privacy review.

## Limits of the trial

- It was written before the answer to Q12. It still had both parts that are now left out, and none of the
  changes for the privacy review. It no longer exists.

- Formatted and type-checked: both applications, without an error. The linter still has three
  findings: one long line, and two loops that wait with a short sleep. The implementation solves them.
- Tried: the check, as described above, a judge that takes the place of a summary (now left out), and the existing backend tests for
  records, which found the error with the goodbye.
- Not tried: a model, a browser, the tests of the console and Azure. New tests don't exist yet.
