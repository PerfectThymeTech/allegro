# Feature Specification: Try a new simulated caller, and correct six wrong texts in Console v2

**Issue**: [#527](https://github.com/PerfectThymeTech/allegro/issues/527)

**Observed behavior**: An editor who creates a simulated caller can't try it until the
page is reloaded, and nothing says why. Six other places say something wrong: an old
number of callers, formatting characters in a transcript, a pass rate of 0% when nothing
failed, "No judge failed a conversation" when an advisory judge did, "Not available yet"
for a quality result that exists, and "Unknown agent" for conversations with a draft.

**Expected behavior**: A new caller can be tried as soon as it is saved, and a start that
can't happen says why. The six places say what is true.

```sdd-scope
{
  "repair": true,
  "expected": "A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.",
  "source": {
    "kind": "spec",
    "revision": "commit:ca541257b6a9056198de62a021cf49946071f110",
    "reference": "specs/156-try-text-caller/spec.md#FR-013",
    "authority": "Approved and merged spec of issue 156: without an earlier conversation the page says so. Issue 527 decides how this and the six other faults are corrected."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors and testers see the corrections."},
    "intentChanged": {"value": "yes", "fact": "Issue 527 asks for more than approved specs say: a failure of an advisory judge is listed (169 FR-016), and conversations with a draft take agent names from the live version (133 FR-005, 143 FR-008)."},
    "interaction": {"value": "yes", "fact": "Try one call works right after the first save and says why when it can't start; more conversations can be opened on Quality."},
    "interface": {"value": "no", "fact": "No route, setting or stored format is planned to change. The exported file stays as it is (FR-011)."},
    "data": {"value": "no", "fact": "Nothing stored changes; numbers are counted from the same results."},
    "access": {"value": "no", "fact": "Roles and ownership checks stay the same."},
    "security": {"value": "yes", "fact": "Answers written by a model are shown formatted in two more places. They are untrusted, so the rules of 006 FR-011 must hold there too."},
    "privacy": {"value": "no", "fact": "The same people read the same conversations as before."},
    "breaking": {"value": "no", "fact": "Nothing outside the console depends on these texts or numbers."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

Acceptance scenarios: new cases for a caller that was just created, a start that can't happen, runs without a verdict, failures of advisory judges and conversations with a draft, listed under the user stories below.

**Feature Branch**: `copilot/fix-console-v2-simulated-caller-issues` | **Created**: 2026-12-29 | **Status**: Draft

**Input**: "[Bug]: Console v2 · A new simulated caller can't be tried, and six wrong texts from the second test in int"

**Restores**: FR-001 and FR-013 of [`specs/156-try-text-caller`](../156-try-text-caller/spec.md)
(start one conversation of a saved caller; say so without an earlier one). The other
corrections follow the issue.

Visual decision: No new element. Transcripts use the look of Test Lab. A conversation that only an advisory judge failed is a row like the other failures, below them, marked "advisory" as in the list of judges.
Diagram decision: not required

## Clarifications

### Session 2026-12-29

- Q: When only some conversations of a run have a verdict, should the pass rate and "N
  of M passed" leave out those without one? → A: Yes, on every page that shows this
  result. One function counts, and all pages use it. The verdict, the thresholds and the
  release gate stay as they are. (Q1, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958))
- Q: Should "Latest run" on Simulated callers also list conversations that only an
  advisory judge failed? → A: Yes, below the others and marked "advisory".
  (Q2, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958))
- Q: Should an exported conversation with a draft name its agents as the page will? →
  A: No, the export keeps "Unknown agent". (Q3, [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8169521958))
- Q: What do the other pages show when no conversation has a verdict? → A: The list of
  simulated callers says "no verdict", the last result of a dataset "No verdict", and
  the pass rate on Quality is "–". This follows from Q1. (agent decision Q4)
- Q: Does a conversation that broke count as not passed when no judge that can block a
  release applies to it? → A: No, it can't get a verdict either. It shows as "1 error"
  beside the result, as today. This follows from Q1 and FR-005. (agent decision Q5)

Q1 replaces agent decision Q6 of
[`specs/167-simulated-caller-runs`](../167-simulated-caller-runs/spec.md), which counted
every conversation that ended.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Try a new caller (Priority: P1)

As an editor, I create a simulated caller and try it at once.

**Why this priority**: Today this stops the editor without a word.

**Independent Test**: With another caller selected, create a caller, save it and choose
**Try one call**, without a reload.

**Acceptance Scenarios**:

1. **Given** another caller is selected, **When** the editor chooses **New caller**,
   **Then** "Last conversation" says "This caller has had no conversation yet".
2. **Given** this new text caller, **When** the editor saves it and chooses **Try one
   call**, **Then** a conversation with it starts.
3. **Given** a start can't happen, **When** the editor looks at or uses the button,
   **Then** the panel says why.
4. **Given** one stored text caller, **When** a second one is saved, **Then** the card
   **Run** says "2 text callers" without a reload.
5. **Given** an agent's text answer with bold text and a list, **When** it shows in
   "Last conversation" or in the dialog of a conversation from a run, **Then** it is
   formatted as in Test Lab.

### User Story 2 - Quality says what happened (Priority: P1)

As an editor or tester, I read the result of a run and can trust its numbers.

**Why this priority**: "0%" reads as a failure of everything when nothing failed.

**Independent Test**: Finish a run in which only advisory judges apply and one of them
fails a conversation, then read Quality.

**Acceptance Scenarios**:

1. **Given** a run of three conversations in which no judge can block a release,
   **When** it has finished, **Then** there is no pass rate and no "0 of 3 passed", and
   the page says "3 without a verdict".
2. **Given** an advisory judge failed one of them, **When** someone reads "Failed
   conversations", **Then** that conversation is listed with judge and reason, marked
   "advisory", and opens its transcript. The verdict and the counts stay the same.
3. **Given** a judge that can block a release and an advisory one failed different
   conversations, **When** the list shows, **Then** those that count for the gate come
   first.
4. **Given** no judge failed a conversation, **Then** the page says so, as today.
5. **Given** a run of four conversations of which two passed, one failed and one has no
   verdict, **When** any page shows its result, **Then** it says "2 of 3 passed", and
   Quality and "Latest run" also say "1 without a verdict".
6. **Given** an advisory judge failed a conversation of a run of simulated callers,
   **When** someone reads "Latest run", **Then** it is listed there in the same way.

### User Story 3 - Releases and Conversations name what is there (Priority: P2)

As an editor, I find the quality result of my draft and see who spoke in a
conversation with a draft.

**Why this priority**: The texts mislead, but the information exists elsewhere.

**Independent Test**: Open an own draft on Releases, and a conversation that tested a
draft on Conversations.

**Acceptance Scenarios**:

1. **Given** an own draft, **When** Releases shows its steps, **Then** "Quality" says
   "See Ready to publish? on this page."
2. **Given** a conversation with a draft whose agents are also live, **When** the list
   or its details show, **Then** they have the names from the live version.
3. **Given** an agent that exists only in the draft, **Then** it is called "Agent of a
   draft".

### Edge Cases

- The editor switches callers quickly: the panel is about the caller that is selected
  last, and a late answer for another one is dropped, as today.
- Selecting another stored caller has the same fault today as a new one: the panel stays
  on "Loading…". FR-001 covers it.
- A conversation has an error for a judge that can block a release, and an advisory
  judge failed it: it still counts as an error and is also listed as advisory.
- A conversation broke in a run in which no judge can block a release: "1 error" shows, and
  still no pass rate.
- An advisory judge was unsure: this counts as not passed, as for other judges.
- A failure of an advisory judge on a draft: it says "advisory" and isn't compared with
  the live version.
- More than three failures: "Show all" on Quality, and the sentence about the others in
  "Latest run", count both kinds.
- A colleague's draft: the step "Quality" says "Only the author can check this draft.",
  as "Validation" does.
- An environment without the evaluation setting: the step keeps "Not available yet.",
  because **Ready to publish?** shows no result there.
- Nothing is live, or the live version can't be read: "Unknown agent", as today. The
  same goes for a conversation with a published version whose agent can't be found.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001 New caller**: "Last conversation" MUST be about the selected caller at any
  time. For a caller without a conversation it MUST say so, also before the first save.
- **FR-002 Start**: **Try one call** MUST start a conversation after the first save
  without a reload. When a start can't happen, the page MUST say why.
- **FR-003 Number of callers**: The card **Run** MUST count the stored text callers after
  each save and archive, without a reload.
- **FR-004 Transcript**: Text answers of agents MUST be formatted as in Test Lab, in
  "Last conversation" and in the dialog of a conversation from a run. FR-011 of
  [`specs/006-modality-aware-agents`](../006-modality-aware-agents/spec.md) on untrusted
  output MUST hold there.
- **FR-005 No pass rate**: When no conversation has a verdict, pages MUST NOT show a pass
  rate in percent or "0 of N passed". Quality shows "–" as the pass rate, as it does
  without a result to count, and keeps "N without a verdict". The list of simulated
  callers says "no verdict", and the last result of a dataset "No verdict".
- **FR-006 Mixed runs**: When only some conversations have a verdict, the pass rate and
  "N of M passed" MUST leave out those without one. An error still counts as not passed
  when a judge that can block a release applies to the conversation. This holds wherever
  the result shows: Quality, Simulated callers, the last result of a dataset and **Ready
  to publish?**. One count MUST serve all of them.
- **FR-007 Advisory failures**: On Quality a conversation that only advisory judges failed
  MUST be listed after the others, with judge and reason, marked "advisory", and MUST
  open its transcript. It MUST NOT change the verdict or any count of passed or failed
  conversations. "No judge failed a conversation" MUST show only when that is true.
- **FR-008 Latest run**: The card **Latest run** on Simulated callers MUST
  list conversations that only advisory judges failed in the same way as FR-007.
- **FR-009 Quality step**: For an own draft the step "Quality" MUST point to **Ready to
  publish?** wherever that card shows the result.
- **FR-010 Agents of a draft**: The list and details of Conversations MUST name the agents
  of a conversation with a draft from the live version, or else "Agent of a draft".
- **FR-011 Export**: In an exported file, the agents of a conversation with a draft MUST
  stay "Unknown agent", and its communities "Unknown community".
- **FR-012 Documentation**: The maintained documentation MUST describe the new behavior.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An editor creates, saves and starts a caller without a reload in every
  tested run.
- **SC-002**: One test each for the new caller, the pass rate and the advisory failure
  fails without the correction and passes with it.
- **SC-003**: No tested page shows a pass rate or "0 of N passed" for a run without a
  verdict, and none denies a failure that a judge gave.
- **SC-004**: No script, embedded HTML or address other than `https` from an answer runs
  or loads in a transcript.

## Assumptions

- Messages of the simulated caller and of voice calls stay plain text, as in Test Lab.
- "Live version" means the one that is live when the page is read. The names of tools
  and communities of a conversation with a draft come from there too; those that aren't
  there stay "Unknown tool" and "Unknown community".
- The verdict, thresholds and the gate for publishing don't change.
- Out of scope: new settings, routes or stored fields, and the way runs are scored.
