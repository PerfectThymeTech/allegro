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

- **Decision**: a summary never waits in the queue of the judges. It looks each second for a free
  place, and it ends if a judge needs its place.
- **Rationale**: a request in the queue would go before the next judge. In the trial, a judge got the
  place of a running summary at once.
- **Found in the trial**: after the deadline, the place stayed taken for one more step, and a judge at
  this moment would be refused. So a place counts as free only when the request has ended, and a
  test covers it.
- **Alternatives**: own limits for summaries. Rejected, because the issue asks for those of the judges.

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

## Limits of the trial

- Formatted and type-checked: both applications, without an error. The linter still has three
  findings: one long line, and two loops that wait with a short sleep. The implementation solves them.
- Tried: the check and the place of a judge, as described above, and the existing backend tests for
  records, which found the error with the goodbye.
- Not tried: a model, a browser, the tests of the console and Azure. New tests don't exist yet.
