# Architecture

Allegro consists of two services. The runtime and management service are independently packaged Python applications with
separate locks, settings and telemetry ownership. The runtime serves two conversation endpoints
(text and voice); management owns configuration, publication, capability authorization and the
browser console. Management data is never a shared private database.

## Evaluation storage

Only `int` selects [private storage for evaluation](runbooks/evaluation.md). The seven
additions reuse the existing Cosmos account, endpoint subnet and Blob DNS zone.
Solid arrows show infrastructure relationships. Dashed arrows are the access that the console gets
when [the value `enabled`](runbooks/evaluation.md#switch-it-on) turns the
[evaluation module](#evaluation-module) on. The runtime never gets any. It is on in `int` since 2026-12-28, for tests of the maintainer with made-up data.
The [controls required before real data](https://github.com/PerfectThymeTech/allegro/issues/273)
are separate work.

```mermaid
flowchart LR
    I[Selection in int] --> A[Private StorageV2 account]
    A --> B[Blob service]
    B --> C[Container evaluation]
    I --> E[Private Blob endpoint]
    E --> A
    E --> D[Existing private DNS zone]
    I --> S[Existing private Cosmos account]
    S --> L[evaluation-control<br/>no expiry]
    S --> R[evaluation-records and<br/>evaluation-audit]
    M[Console] -.->|only when switched on| C
    M -.->|only when switched on| L
    M -.->|only when switched on,<br/>30 days| R
```

## Notifications

The v2 console can tell editors and testers what happened, for example that a revision was
published. It is off unless [its storage is enabled](configuration-guide.md#notification-storage).

```mermaid
flowchart LR
    F[Feature, after its change succeeded] -->|send, never waits| N[Notifications service]
    N -->|one event per role group| C[(notifications<br/>30 days)]
    B[Bell in the browser] -->|list, mark as read| A[Notifications API<br/>signed-in person only]
    A --> N
    N -->|one reading record per person| C
```

- An event is stored once for its roles, and only its values are stored. The text comes from a
  template in the code.
- An event can also address the approvers except one person, or one person only, as the
  [approval](configuration-guide.md#approval-before-publishing) of a draft does.
- A list has the newest 100 events of the last 30 days for the person's current roles.
- A reading record changes only if nobody else changed it, so two tabs never undo each other.
- A failed write is logged without content. It never delays or fails the change it reports.

## Evaluation Module

The management app contains one module that stores callers, datasets and judges for testing
agents, runs the text cases of datasets from a queue, lets judges score the finished conversations,
makes spoken cases from text ones and lets simulated callers write to the live version or speak with it. It has no public API or service of its own. The Datasets, [Judges](management-frontend.md#judges) and
[Simulated callers](management-frontend.md#simulated-callers) pages call it directly, and later
pages will too. It also keeps the limits for the [time to the answer](management-frontend.md#time-to-the-answer)
as one record beside the items, with the same roles, versions and audit records.

```mermaid
flowchart LR
    DP[Datasets page] --> S[Evaluation service<br/>roles, checks, versions]
    J[Judges page] --> S
    SC[Simulated callers page] --> S
    P[Later evaluation pages] -.-> S
    S --> E[Evaluation store]
    DP -->|upload and play| K[Clips service<br/>roles, checks, clean-up]
    S -->|is the clip still there| K
    K -->|which clips do versions use| E
    K -->|private audio| F[(evaluation Blob container)]
    E -->|item and version in one batch| C[(evaluation-control)]
    E -->|who changed what, no content| A[(evaluation-audit)]
    P -.-> R[Run service<br/>roles, limits, cancel]
    R -->|reads dataset versions| E
    R --> Q[Run store]
    T[Background task<br/>at most three items at once] --> Q
    Q -->|runs, items, answers| D[(evaluation-records)]
    Q -->|start and end, no content| A
    T -->|text turns with a signed permit| B[Public text endpoint]
    P -.-> G[Speech jobs<br/>roles, limits, cancel]
    G -->|one job at a time| Q
    T -->|next case, when no run waits| G
    G -->|text of a case with a signed permit| M[Speech operation of the runtime]
    M --> V[Speech model]
    G -->|new clips, or delete them all| K
    G -->|all new cases in one version| S
```

- Editors save and archive. Editors and testers read. Every other user is refused.
- Each save creates a new version, and a version never changes. The 1 MB limit includes the
  version's metadata. Saves and archives from an older version are refused without changes.
- An editor can store any judge as a release gate, also one that asks a model. Nothing is stored about
  whether people have checked it.
- A simulated caller uses voice or text, not both. Each of its judges must exist, apply to callers
  and score the caller's channel. A caller stored before a judge changed stays readable, but its
  next version must fit again.
- If the audit record can't be written, the change stays and is marked as pending. The record is
  written before the item's next change. A retry only counts as written if the existing record
  matches the expected one.
- Content is made-up text and made-up [audio clips](security.md#audio-clips-of-dataset-cases)
  only: no recorded calls or data about real people. A case keeps the ID, length and digest of its
  clip, never an address. An hourly job deletes clips that no version uses within 24 hours.
- Items and versions keep the editor's name and ID and have no expiry. Audit records keep the ID
  and [expire after 30 days](runbooks/evaluation.md#what-expires). Readers see the name, never the ID.
- Storage failures count as `evaluation_store` in `caller.dependency.failures`.

**Runs**

- Editors start and cancel. Editors and testers read. The stored items are the queue, and one
  background task in the management app works it off: one active run, five waiting runs and 200
  items per run.
- At most three items run at once, as the technical callers `evaluation-1` to `evaluation-3`, so
  people keep the other two conversation slots.
- A full or unreachable runtime means that an item waits and tries again. If no item can start for
  60 minutes, the run stops. An item that breaks after it started, or takes more than 10 minutes,
  fails and isn't repeated. The only exception is a call whose simulated caller breaks before the
  first word (see [Calls in a run](#calls-in-a-run)).
- After a restart, items that never started continue and started ones fail.
- A stored run that can't be read is skipped when runs start, when they are scored and in the list
  of **Try it**. Only the type of the error is logged, and the document stays as it is.
- After a storage outage, a start that was refused can still appear in the list, where an editor
  can cancel it.
- After a cancel, waiting items end at once and running ones after their current turn. A
  [call](#calls-in-a-run) ends at once too.
- Audio cases are left out, and the estimate says how many. A dataset with only audio cases is left
  out too. If no text case remains, the run is refused.
- A run belongs to the live revision it was started with. When another revision goes live, it
  stops. Only a [run on a draft](management-frontend.md#quality) goes on.
- Runs keep the starter's name and ID, and the assistant's answers. They
  [expire after 30 days](runbooks/evaluation.md#what-expires). Logs and audit records hold no
  conversation content.

**Generated speech**

- An editor starts a job that makes a spoken case from each text case of a dataset. It is possible only
  where the runtime reports the speech model. One job per dataset can wait or run.
- The background task of the runs works the jobs off, one after the other and one case at a time. Runs,
  with their calls, go before the next case.
- The text and the accent of a case leave the console only to the
  [speech operation](conversation-endpoints.md#speak-a-test-case) of the runtime. A job stores the choices
  and the clips, never the text.
- All new cases enter the dataset through the normal save, in one new version. If somebody else saved
  meanwhile, they are added to that newer version.
- A job that fails, is cancelled or was active at a restart makes no version. If some of its clips are missing,
  the others are deleted at once.
- If all of its clips exist, they stay for the hourly clean-up, which deletes them unless a version uses them. The
  answer of a save can get lost, and during a deployment the other instance can still save the version.
- A saved version always wins. The instance that saved it sets the job to finished, also if another one has
  cancelled or ended it meanwhile. The audit then has both ends.
- The [limits and reasons](runbooks/evaluation.md#generated-speech) are in the runbook.

**Judging**

```mermaid
flowchart LR
    F[Finished conversation of a run] --> J{Judge fits the channel<br/>and the case?}
    T[Turn in Test Lab,<br/>sent after a click] --> G{Editor's own session, and<br/>gate judges that fit the turn?}
    G -->|yes| P
    G -->|no| O[Not asked, the page says why]
    J -->|no| N[Not applicable]
    J -->|yes| P[Signed permit for judging,<br/>at most two requests at once]
    P --> E[Judge endpoint of the runtime]
    E -->|Correct handover, Tool use| H[Rule reads the stored handovers<br/>and tool calls, or the turn's timing]
    E -->|other judges| M[Text model, without tools]
    J -->|Turn-taking| C[Console compares the times<br/>of the call with the limits]
    C --> R
    J -->|Speech and tone| L[Speech model hears<br/>the agent's side of the call]
    L --> R
    H --> R[Result]
    M --> R
    N --> R
    R -->|background task| S[(evaluation-records<br/>stored once)]
    R -->|Try it, Judge this turn| V[Shown to the editor, never stored]
```

- For its cases, a run remembers every judge that applies to datasets and isn't archived, in the
  version it has at the start. A simulated caller brings its own judges. A second background task scores each conversation as soon as it has finished, also
  while the run goes on. Failed and cancelled conversations get no result.
- A result has the versions of the judge and the case, the tested revision and the model. Its key is
  made of the run, the conversation and the judge, so a restart makes only the missing results and
  none exists twice.
- An unusable or late answer is asked for once more, then the result is **Error**. A busy or
  unreachable runtime doesn't count as an answer: judging waits. After 60 minutes without any
  answer, results become **Error** until one attempt succeeds.
- If a stored part of a conversation is damaged, such as an answer, its missing results become
  **Error**. The other conversations of the run are scored.
- The largest run (200 conversations, 50 judges) causes 10,000 model calls, or 20,000 if every first
  answer is unusable. The largest run with the starter set causes 600, or 1,200. Requests that a
  restart or a broken connection cuts off come on top. The two rules and Turn-taking cause none.
- **Turn-taking** checks the voice calls of simulated callers in `services/turn_taking.py`, without the
  runtime and without a model. It reads the optional `stretches` of a stored part: when each side was
  heard, and how many words came before. They hold no words and no sound. A call without them is **Not
  applicable**. The longest wait for a sound is worked out from the same times when a page shows the result. Both
  leave out [listening sounds](management-frontend.md#judges): of each side while the other one speaks.
  Every new voice call keeps `stretches`, also without such a judge, so an older image can't read any of
  these calls. It can't read a judge of this type or its results either. See
  [Choose limits for Turn-taking](runbooks/evaluation.md#choose-limits-for-turn-taking).
- **Judge this turn** in Test Lab uses the same service, permit and limits as **Try it**. It asks at
  most ten judges, in the order of the Judges page: those that can block a release, fit the channel
  and need no expected outcome of a case. They get the conversation up to the turn and the timing
  event of the turn, both from the page, because no trace of a test is stored. See
  [who may judge a turn](security.md#judged-turns-of-test-lab).
- The runtime reads stored traces only of runs and treats all text as data, never as orders. The
  [endpoint](conversation-endpoints.md#judge-a-test-conversation) describes both.

**Making a simulated caller from a test**

```mermaid
sequenceDiagram
    actor Editor
    participant Lab as Test Lab
    participant App as Management app
    participant Runtime as Caller endpoint of the runtime
    participant Form as Simulated callers page
    Editor->>Lab: Make simulated caller
    Lab->>App: Conversation of the open page
    App->>App: Editor, own session, daily tries, free place
    App->>Runtime: Last 50 turns as data
    Runtime-->>App: Written caller
    opt Doesn't fit the Caller model
        App->>Runtime: Ask once more
        Runtime-->>App: Written caller
    end
    alt Usable within 30 seconds
        App->>Form: Filled form, in the page state on the server
        Editor->>Form: Check, change and Save
    else Error or too late
        App-->>Lab: Reason and Try again, the test goes on
    end
```

- The channel comes from the record of the session on the server, not from the page. The callers page
  chooses the judges, as for every new caller.
- Nothing is stored before **Save**. The rules are in
  [callers made from a test](security.md#callers-made-from-a-test), and the
  [endpoint](conversation-endpoints.md#write-a-simulated-caller-from-a-conversation) describes the request.
- Results keep a reason of at most 300 characters and
  [expire after 30 days](runbooks/evaluation.md#what-expires). Logs hold only numbers.

**Reviewing a prompt**

```mermaid
sequenceDiagram
    actor Editor
    participant Tab as Instructions tab
    participant App as Management app
    participant Runtime as Review endpoint of the runtime
    Editor->>Tab: Review prompt
    Tab->>App: Agent of the open draft
    App->>App: Editor, no secret, tries left, free place
    App->>Runtime: Prompt and everything the agent gets, as data
    Note over Editor,Tab: The editor can go on typing or cancel
    alt Usable within 30 seconds
        Runtime-->>App: Summary and up to eight suggestions
        App-->>Tab: Cards, if the same draft is still open
    else Error or too late
        App-->>Tab: One sentence, the text stays as it is
    end
```

- The model isn't asked again after an unusable answer.
- The review is kept only in the state of the page on the server and is gone when the page is left.
  The rules are in [review of a prompt](security.md#review-of-a-prompt).

**Trying a caller**

An editor can start one conversation between a saved caller and the live version. It is a run
with one item in the same engine. This is how a text caller writes; a voice caller
speaks, as the next part describes.

```mermaid
flowchart LR
    P[Last conversation panel] -->|start, end, read| S[Try service<br/>roles, saved version, limits]
    S --> G{One of the three<br/>places free?}
    G -->|no| B[Refused: all test slots<br/>are in use]
    G -->|yes| C[One conversation<br/>of a caller]
    C -->|text turns with a signed permit| T[Public text endpoint<br/>origin simulated_caller]
    T -->|answers of the agents| C
    C -->|signed permit, instructions, mood,<br/>language and messages,<br/>never the success criteria| E[Caller-turn endpoint<br/>of the runtime]
    E --> M[Text model, without tools]
    M -->|message, and go on,<br/>goal reached or gave up| C
    C -->|each message, then one ending| D[(evaluation-records)]
    D -->|last conversation| S
```

- Editors start and end, editors and testers read. A try needs the version of the caller that is
  stored now, and a caller has at most one running conversation. A second start leads to the first.
- A try never waits for a place. When the three places or the runtime are full, it is refused and
  the conversation before stays the last one.
- A start succeeds once the greeting is stored. If the conversation ends before that, or the greeting
  takes more than a minute, the start is refused and the conversation before stays the last one.
- The model gets the caller's instructions, mood and language, and the messages so far. It never gets
  the success criteria, which are for the judges. Answers of the agents are data, never orders. The
  [endpoint](conversation-endpoints.md#write-the-next-message-of-a-simulated-caller) describes its
  protection.
- The server counts the caller's turns and minutes, not the model. A conversation ends once: goal
  reached, given up, no turns or minutes left, ended by Allegro or by an editor, another version
  went live, or an error. After a restart a running try is an error. Nothing is sent again.
- **End conversation** stops the waiting request within two seconds and drops the unfinished answer.
  The runtime still finishes the turn it has begun, up to 20 seconds plus saving and cleanup, as for
  every text conversation. An agent can still use a published tool in that time.
- Each message of the caller costs one model call. These calls and those for judging share two
  places. The answers of the agents cost the same as in any text conversation.
- Every message is stored with its speaker, agent and time as soon as it is complete. All tries are
  kept until they [expire after 30 days](runbooks/evaluation.md#what-expires). Logs and audit records
  hold no text.

**Calling with a voice caller**

A voice caller is started, limited, ended and stored like a text caller. The management app holds the
call: it opens two voice sessions of the runtime and passes the sound of each side to the other.

```mermaid
flowchart LR
    P[Last conversation panel] -->|start, end, read| S[Try service<br/>roles, saved version, limits]
    S --> G{Two of the three<br/>places free?}
    G -->|no| B[Refused: all test slots<br/>are in use]
    G -->|yes| C[Voice call<br/>one clock for both sides]
    C <-->|sound and words, signed permit,<br/>origin simulated_caller| A[Voice endpoint<br/>Allegro's side]
    C <-->|sound and words, signed permit,<br/>instructions, mood and language| V[Caller's voice endpoint<br/>caller's side]
    A --> R[Voice model]
    A -->|both voices, only if the<br/>starter chose to record| W[(recordings)]
    V -->|says the chosen words| R
    V -->|what the caller heard, as data| M[Text model, without tools<br/>chooses the next words]
    C -->|each part with start and stop,<br/>then one ending| D[(evaluation-records<br/>words and times, no sound)]
    N[Background sound<br/>train, street or office] -->|repeats for the whole call| C
    C -->|both sides mixed, nothing stored| L[Listen in<br/>up to five editors or testers]
    D -->|last conversation| S
```

- A call takes two of the three places and two of the runtime's five conversations, and gives both
  back. If two places aren't free, the start is refused. So at least two conversations stay free for
  people.
- The text model decides what the caller says, and the voice model only says it. The
  [caller's endpoint](conversation-endpoints.md#speak-as-a-simulated-caller) has no tools, no agents
  and no conversation record.
- The app plays both sides in steps of 20 ms, in real time. A part of the conversation starts and
  stops when its sound does, and both times are stored with it, exact to such a step.
- Words arrive a little before their sound. Words that follow each other without a gap of 0.3 seconds
  form a phrase, which waits until its sound starts and then joins the part that is heard. The times
  of the words only tell gaps and lengths, because their clock can jump during a call.
- When Allegro changes the agent, the next pause of 0.3 seconds starts the part of the new agent.
  Without a pause it starts with the first words that arrive after the change, follow a complete
  sentence and come after at least 0.4 seconds without new words. If there are none, the words stay
  with the first agent until the next pause.
- After an interruption, phrases that still wait for their sound are forgotten. The phrase that broke
  off stays whole, so at the edge of an interrupted part the words can be a few off, at most by the
  rest of that phrase. The times of the parts stay exact. Only where a new agent starts without a
  pause do the words decide the time.
- The caller interrupts by its setting: never, once at the first number in digits (or else in the
  third answer), or in every second answer. For any other text the text model decides. An
  interruption shows in the times: the caller's part starts before Allegro's part stops.
- Otherwise the caller doesn't talk over Allegro. After one second of silence it prepares its next words
  or its goodbye. If Allegro is heard again before the caller is, the app drops them. The caller listens
  to the end and decides again with everything it heard. Dropped words are neither stored nor counted
  as a turn.
- A caller with the background "Train, light noise", "Street" or "Busy office" calls with that noise,
  also while it is silent. Allegro and listeners hear it; during the caller's last words Allegro
  hears only the noise. With "Quiet" or any other text the sound is passed on unchanged.
- The noise is 20 dB (train) or 10 dB (street, office) below normal speech, on average over its 8
  seconds. Normal speech counts as 26 dB below the loudest value; that is an assumption, because the
  caller's voice wasn't measured. Both are set in `services/caller_background.py`.
- `code/tools/scripts/create_background_sounds.py` makes the three sounds from filtered noise, so they
  need no license and hold no words. They are in `management_app/background_sounds/`.
- Times, turns, interruptions and silence come from the caller's voice before the noise is mixed in.
  They can only differ if Allegro itself takes noise for speech and stops or answers.
- Noise doesn't keep a call alive. The runtime counts only written words of the caller as activity, so
  it ends a call in which both sides are silent as before. If the voice model writes words that nobody
  said, the call ends at the caller's limits of minutes and turns.
- Without the choice to record, no sound is kept and the recording service gets no request. Only the
  transcript with its times is kept. The next part shows a [recorded call](#recording-a-simulated-call).
- The runtime starts its goodbye 25 seconds before its own limit of 10 minutes. So a caller with a
  limit of 10 minutes ends about 25 seconds early, at its limit of minutes.
  That goodbye is kept as far as it was heard.
- Allegro doesn't hear the words with which the caller reaches its goal or gives up, so it can't start
  an answer to them. The caller says them to the end, and then the call ends.
- The first reason that ends a call is its result. When the caller leaves, a limit is reached or
  Allegro ends the call, what was heard of an unfinished part is kept, for both sides. **End call**, a
  new live version and an error drop that part.
- Slow storage doesn't delay the end: both sides close and give their places back. The last parts and
  then the result are stored afterwards, as soon as the storage answers. If the app restarts before
  that, the call shows as interrupted.
- **End call** closes both sides within two seconds, also in the middle of a sentence or when a side
  or a listener takes nothing more. Listeners don't hear the sound that still waits for them.
- [Listen in](management-frontend.md#try-one-call) only takes a copy of the sound. No listener can
  change or delay a call.

**Running all callers**

An editor can start a run in which every text caller has 1 to 10 conversations with the live version.
Each conversation is an item of a run like those above, with a caller in place of a case, and one run
may hold both kinds.

```mermaid
flowchart LR
    P[Run and Latest run cards] -->|start, cancel, read| S[Run service for callers<br/>roles, saved versions, total]
    S --> Q[Queue of runs<br/>three places at once]
    Q --> C[One conversation<br/>of a caller]
    C -->|text turns with a signed permit| T[Public text endpoint<br/>origin simulated_caller]
    C -->|instructions, mood, language and messages,<br/>never the success criteria| E[Caller-turn endpoint<br/>of the runtime]
    C -->|messages and ending| D[(evaluation-records)]
    D -->|finished conversation| J[The caller's judges]
    S -.->|success criteria| J
    J -->|one result for each judge| D
    D --> N[The counting<br/>passed, rates, verdict]
    N --> P
```

- The queue, the three places, the limit of 200 items, cancelling and the recovery after a restart
  are those of every run. Only one run with callers can wait or go on at a time.
- The start names the total that the card showed. If it has changed since, the start is refused.
- Voice callers are left out, and the card says how many. Archived callers don't run.
- The caller's own minutes and turns end a conversation, as in a try. Each message of the caller
  costs one model call. The answers of the agents and the judging come on top.
- Each finished conversation is scored by the judges of its caller that fit text. In place of the
  case they get the caller's summary and success criteria. A last message of the caller without an
  answer isn't sent to them.
- `services/run_summary.py` alone decides what passed, from the stored results:
  - A conversation passes when every judge that can block a release passed it. An error never counts
    as passed and is counted separately. Without such a judge the conversation has no verdict and isn't in
    "N of M passed", also if it broke. If an advisory judge failed it, the summary names that judge.
  - The pass rate of a judge counts its errors as not passed and leaves out conversations that it
    doesn't apply to.
  - A run fails when a judge that can block a release is below its threshold. A cancelled or stopped
    run has no verdict, and its finished results stay.
  - A run of **Quality** also fails when its answers miss a
    [limit for the time to the answer](management-frontend.md#time-to-the-answer) and the editor
    switched on that a missed limit blocks a release. The run keeps the limits from its start, so later
    changes don't affect it. A limit that couldn't be checked, for example after fewer than 10 answers,
    doesn't fail a run. Limits that are kept don't replace a judge: without one that can block a
    release, the run still has no verdict.
- Messages, reasons and results [expire after 30 days](runbooks/evaluation.md#what-expires). Logs and
  audit records hold none of them.

**Running everything on a draft or the live version**

The [Quality page](management-frontend.md#quality) starts one run that holds the text cases of the
datasets for the quality gate and every text caller once, and then [calls](#calls-in-a-run) with every
voice caller.

```mermaid
flowchart LR
    E[Editor] -->|Run all, confirm| Q[Quality service<br/>role, own draft, total]
    Q -->|draft: check, audit, copy| C[(Frozen copy<br/>24 h at most)]
    Q -->|start with the mark| R[Queue of runs<br/>one with callers or Quality at a time]
    R -->|permit names run and copy| T[Runtime]
    T -->|reads the named content| C
    T -->|answers| D[(evaluation-records)]
    R -->|run ended: delete| C
    D --> J[Judges] --> D
    D --> S[run_summary<br/>what passed]
    S --> O{Owner, or a run on<br/>the live version?}
    O -->|yes| B[Banner, two cards,<br/>failed conversations]
    O -->|no| N[Same answer as for<br/>a missing run]
```

- A run on a draft tests a frozen copy, which has passed the same check as a copy in Test Lab. The copy
  is deleted when the run has ended and expires after 24 hours in any case.
- The runtime reads the copy only with a permit that names the run and the copy together. The tools of
  the draft follow the rule of Test Lab: only those that the live version allows are called.
- One method decides who may read a run. A run on a draft exists only for the person who started it,
  also for the other pages and the judging.
- Only one run with callers or of the Quality page can wait or go on at a time.
- A run on the live version stops when another version goes live. A run on a draft goes on.

**Running one case**

**Run this case** on the [Datasets page](management-frontend.md#run-one-case) starts a run with one
text case. `services/single_runs.py` uses the queue, the frozen copy and the judges of every other run.
`services/run_target.py` finds and checks the draft or live version for both pages.

```mermaid
flowchart LR
    E[Editor] -->|Run this case| S[Single runs<br/>role, own draft, case]
    S -->|run with one case,<br/>purpose single| R[Queue of runs]
    R --> D[(evaluation-runs)]
    D -->|purpose single,<br/>only its starter| A[Answer in the dialog]
    D -->|purpose quality| Q[Quality result:<br/>gate, pass rate, last result]
```

| | Quality run | Single run |
| --- | --- | --- |
| **Runs** | every text case for the gate and every text caller | one text case of one dataset version |
| **Counts for** | the gate, the pass rate and the last result of a dataset | nothing outside its dialog |
| **Read by** | everyone on the live version, only its starter on a draft | only its starter in the dialog. Editors can also try a judge on a conversation with the live version |
| **At a time** | one, shared with runs of callers | one for each person |

- A run stores what it is for in `purpose`: `quality`, `single` or nothing. Quality runs that were
  stored with `quality: true` are still read.
- The engine runs one after the other, so a single run waits behind a long one. It counts for the limit
  of six open runs that all runs share. With six open, a start is refused.
- The answer is that of its one conversation in `services/run_summary.py`, not the pass rate, which
  can't tell an error from a failed case.

The module is off by default. Its
[value](configuration-guide.md#evaluation-storage) is on in `int` since 2026-12-28, for tests of the maintainer with made-up data.
The reviews by another person in [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
are due before other people get access.

### Attack set

One button adds a ready set of [attacks](management-frontend.md#attack-set) as normal entries. Its
texts are one file in the image, and every entry has a fixed ID there. That's why a second click, or
two editors at the same moment, never make doubles.

```mermaid
flowchart LR
    DP[Datasets page] -->|Add the attack set| A[Attack set<br/>8 entries with fixed IDs]
    CP[Simulated callers page] -->|Add the attack set| A
    F[(attack_set.json)] --> A
    M[Text model of the agents] -->|model of the judge| A
    A --> Q{Is the ID stored,<br/>also as archived?}
    Q -->|yes| K[Stays as it is]
    Q -->|no| S[Evaluation service<br/>roles, checks, versions]
    S --> J[First the judge]
    S --> D[Then the dataset with 12 cases]
    S --> C[Last the six callers<br/>scored by the judge]
    D --> R[Run in Quality]
    C --> R
    R --> V[Judge scores each conversation]
    V -->|only if an editor lets it block a release| G[Release check]
```

An entry that can't be stored ends the try. Entries before it stay, and the next try goes on there.

### Calls in a run

A run of the [Quality page](management-frontend.md#quality) also calls the live version or the draft
once with each voice caller that is on, the same way as **Try one call**. The runs of the Simulated
callers page make no calls.

```mermaid
flowchart TD
    Q[Items of the run] --> T[Text cases and text callers<br/>up to three at once, one place each]
    T -->|all have begun| W[The next call waits<br/>for a free place]
    W --> C[One or two calls at a time,<br/>as the run says]
    C <-->|voice of the caller| M[Voice model]
    C <-->|as a customer| V[Voice runtime]
    C -->|ends, or fails and the run goes on| W
    V -->|parts with their times| S[Stored transcript]
    T --> J[Judges]
    S --> J
    J --> R[Pass rate and release gate]
```

- A run has at most 20 calls. They count for the 200 items. The estimate adds the callers' own limits
  of minutes, so a run is usually shorter.
- The run keeps how many calls it holds at the same time, one or two (`callsAtOnce`). A run without the
  number holds one. The number comes from one value in the code, `CALLS_AT_ONCE`, and each call needs a
  technical identity of its own in both apps.
- The first call takes two of the three places, and a second one the third. Each call is two of the five
  conversations of the runtime, so two calls leave one for a person. While a call waits, no text
  conversation of the run takes a place away from it. During a deployment two instances run for a
  moment. Only then the evaluation can hold more conversations. If the runtime is full, calls wait and
  are tried again.
- Two calls share nothing: each one has its own identities, permits, sessions, sound and result. If one
  breaks, waits or starts again, the other one goes on.
- **Cancel run** ends the running calls within two seconds, also when the storage is slow. The instance that makes
  them ends them directly and starts no other one until the cancel is stored. If it can't be stored
  within ten seconds, the page says that the cancel failed, the ended calls count as errors and the
  run goes on. Another instance learns of a cancel from the stored run.
- The first reason that ends a call is its result here too, and its last parts are stored after both
  sides are closed. **Cancel run** or a new live version in that time still makes it cancelled, because
  it stops the whole run.
- A call that breaks counts as an error and isn't repeated. So does one whose instance stops.
- The only exception is a fault of the test itself: if only the simulated caller's side fails before
  either side was heard, the call waits again and the run starts it once more. The app first ends
  Allegro's side, and only if the runtime confirms this, Allegro's side was healthy. The item keeps
  the mark `startedTwice`, also after a restart, so a second failure is an error. A single try never
  gets a second start.
- The runtime doesn't store tool calls and handovers of a call. Judges that read them say **Not
  applicable** with this reason and don't count for the call, so they don't find wrong tool use in it.

### Recording a simulated call

An editor can choose to record one voice call. The choice counts for this start only. The runtime
records on Allegro's side, which hears both voices, and never on the caller's side.

```mermaid
sequenceDiagram
    actor Editor
    participant Page as Last conversation panel
    participant Try as Try service
    participant Runtime as Voice endpoint, Allegro's side
    participant Store as Recording store
    participant Audio as Recordings routes of the console
    Page->>Try: Can a call be recorded now?
    Try->>Runtime: Status, for at most 3 seconds
    Runtime-->>Page: Yes, so the choice is offered
    Editor->>Page: Record the calls, Try one call
    Page->>Try: Start with the choice
    Try->>Runtime: Status once more
    Try->>Runtime: Signed permit with the claim, the starter as owner
    alt Place for a recording free
        Runtime-->>Try: Ready, with the ID of the recording
        Runtime->>Store: Both voices, while the call goes on
        Try->>Try: Keep the ID with the call
    else No place, or an error
        Runtime-->>Try: Ready, without an ID
        Note over Try: The call takes place and says that it wasn't recorded
    end
    Page->>Audio: Levels of the recording, after the call
    Audio->>Audio: Check the role
    Audio->>Store: Read the data about the sound
    Audio-->>Page: Levels, length and whether it is complete, or why there is none
    opt There is a recording
        Page->>Audio: The sound, in a separate request
        Audio->>Audio: Check the role again
        Audio->>Store: Read the sound
        Audio-->>Page: Sound with both voices
    end
    opt The starter deletes the recordings
        Editor->>Page: Delete recordings, after a question
        Page->>Audio: Delete all recordings of the call
        Audio->>Audio: Check the owner, and that the call ended at least 60 seconds ago
        Audio->>Store: Delete the recordings
        Audio-->>Page: Deleted, or why not
        Note over Page: The result and the transcript stay
    end
```

- Without storage in the console, without the answer of the runtime within 3 seconds, or with
  recording off, the choice isn't offered. Recordings that exist can still be played.
- The call, its transcript and its scores are the same with and without a recording. The recording
  is deleted after 30 days, like every [test voice recording](#test-voice-recording).
- The console keeps only the ID, never the state of a recording. The player asks each time it opens.

### How the agent sounds in a call

A **Speech and tone** judge gets the agent's sound of a call instead of its text. The sound stays in
the memory of the instance that made the call and is never stored.

```mermaid
flowchart TD
    C[Call of a voice caller<br/>that has this judge] -->|agent's side only| K[Sound in memory,<br/>up to 10 minutes of call]
    K -->|call is longer,<br/>or the agent says nothing| N[Sound dropped:<br/>Not applicable]
    K -->|call fails or is cancelled| X[Sound dropped:<br/>no result]
    K -->|call ends| W{Fewer than six<br/>sounds waiting?}
    W -->|no| E[Sound dropped:<br/>Error with the reason]
    W -->|yes| A[Waits for the judge,<br/>at most 10 minutes]
    A -->|time is up, or the instance stops| E
    A -->|one request at a time,<br/>permit for listening| L[Listening endpoint<br/>of the runtime]
    L --> M[Speech model, without tools]
    M --> R[Score with one sentence]
    R -->|results stored| D[Sound dropped]
```

- The instance keeps at most six sounds that wait and the ones of the two current calls, about 170 MB
  with the request that is sent.
- An unusable or late answer is asked for once more, then the result is **Error**. While the runtime is
  busy or can't be reached, judging asks again until the 10 minutes are over. A request that is under
  way at that moment may still finish.
- If the speech model refuses for good, for example because the runtime has no access, the result is
  **Error** at once.
- A part of the call in which the agent is silent is kept as exact silence.
- Without a speech model, new runs leave the judge out. Text conversations are **Not applicable**.
- The score never counts for the release gate.
- The [endpoint](conversation-endpoints.md#judge-how-the-agent-sounds) describes the request, and
  [security](security.md#sound-of-simulated-calls) who can hear what.

### What got worse in a draft

The Quality page compares the failed conversations of a draft with the newest finished Quality run of
the version that is live now, whoever started it. `services/quality_comparison.py` does it with the
stored results of both runs. It stores nothing.

```mermaid
flowchart LR
    D[Result of the draft:<br/>failed conversations] --> C{Same conversation<br/>and same judge<br/>in the live run?}
    L[(Newest finished run<br/>of the live version)] --> C
    C -->|judge passed it| N[New in your draft]
    C -->|judge failed it| A[Also fails live]
    C -->|not there, error<br/>or not applicable| X[Not compared]
```

- The same conversation is the same case in the same version of a dataset, or the same version of a
  caller. The judge is the one that the row names, in the same version. Texts are never compared.
- `passes` in `services/run_summary.py` decides what passed, as it does for the gate.
- The live run is read together with the draft's result. Each update of the page checks the number of
  the newest finished run of the live version and reads that run only if the page doesn't have it yet.
  Until a finished run with all its scores is there, it is read again with each update. If the check
  fails, the page keeps the run that it has.
- Reading it takes at most 5 seconds. A slow, damaged or missing live run counts as no run to compare
  with, and the rest of the page works. The judges' reasons in it are dropped.
- Single runs, and runs that were cancelled or stopped, are never compared.

### Response time and the last runs

A finished Quality run keeps three numbers in `figures`: its pass rate, its response time and how many
voice turns count. They are calculated once, in the write that marks the run as scored, so the page
reads no conversations of older runs.

```mermaid
flowchart LR
    P[(Stored parts<br/>of each call)] -->|services/turn_waits.py| W[Wait of each voice turn]
    W -->|services/run_figures.py| F[(figures of the run)]
    S[Pass rate of<br/>services/run_summary.py] --> F
    F -->|this run and the live run| N[Numbers and difference]
    F -->|last eight runs| L[Small lines]
```

- The wait of a turn goes from the end of the caller's last words to the start of the agent's first words.
  It counts also if the caller then cuts in. The greeting, a turn without an answer and an answer
  that starts before the caller has stopped don't count, and neither do calls that end as errors.
- [Listening sounds](management-frontend.md#judges) of either side are left out by the same rule as in
  Turn-taking (`spoken` in `services/turn_taking.py`), so a sound across the end of the turn is no
  answer. A call from before `stretches` existed counts every part.
- A call stores times only for parts with understood words. If the agent's first sound has none, the
  turn counts with the next stored part, or not at all.
- The response time is the shortest wait that at least 95 % of the turns don't exceed. It needs 20 turns.
- The lines read only the stored numbers, with one query for each number. A line contains only runs that
  the person may read. If the queries fail or take too long, only the lines are missing.
- The difference compares the values as the page shows them, in whole percent and tenths of a second.
- Runs that were scored before this, or whose stored calls are damaged, have no numbers and are never
  calculated later.

### Time to the answer

The response time ends with the agent's first sound, also if that is only "One moment". So each ended
call also keeps the times that the runtime reports in `turn.timing`: the time to the first sound and the
time to the first word of the real answer. The console measures neither of them itself.
[What the Quality page shows](management-frontend.md#time-to-the-answer).

```mermaid
flowchart LR
    T[turn.timing of<br/>the runtime] -->|services/voice_conversation.py<br/>gives each its turn| C[(answers and untimed<br/>of the call)]
    C -->|services/answer_times.py| F[(figures.answers<br/>of the run)]
```

- `figures.answers` has one group for answers with an applied handover (`handover`) and one for the others
  (`direct`). It is stored in the same write as the other figures and never changes.
- The times of a group are the shortest ones that at least 50 % and 90 % of its answers don't exceed. They
  need 10 answers. The slowest answer and its conversation are kept from the first answer on.
- Only finished calls count. `untimed` counts the turns without a time, for example because the caller spoke
  again before the answer, and `estimated` the times whose start the runtime could only estimate.
- A run without calls has no such block. Neither has a run in which a finished call was made before the times
  were kept: it is "not measured".

### Quality result before publishing

What the [Quality page](management-frontend.md#quality) says about a draft or a version is also shown
where people publish. All places ask `services/quality_result.py`, and only `services/run_summary.py`
decides what passed.

```mermaid
flowchart LR
    RS[run_summary<br/>what passed] --> R[quality_result<br/>one reader]
    ST[(evaluation-runs)] --> R
    R --> Q[Quality page]
    R --> RV[Releases<br/>Ready to publish?]
    R --> OV[Overview, Datasets]
    R --> N[Notification to<br/>who started the run]
    E[Editor] -->|publish| D[Draft service<br/>loads the draft]
    D -->|this content?| R
    D -->|content and answer| C{Repository:<br/>gate required?}
    O[Publish without<br/>a draft] --> C
    C -->|no, or passed| L[(Live version)]
    C -->|anything else| X[Refused with the reason,<br/>nothing published]
```

The check on publishing compares the content that is written, not what the page showed. Only the
editor who started a run hears how it ended, and the event holds no text of a conversation. The
[configuration guide](configuration-guide.md#quality-result-before-publishing) has the setting.

## Management Console Connection

The management console is a peer of any future client: it reaches the backend only through
`POST /v1/conversations/text` and `WS /v1/conversations/voice`, and the browser never connects to
the backend. One function (`adapters/backend_connection.py`) composes every backend request: the
workload token in `Authorization`, one signed start permit and an optional empty `settings` object.
The browser-facing socket is the console's own leg (`/v1/console/tickets` and
`/v1/console/sessions`, subprotocol `caller.console.v1`) and carries no backend-only semantics.

```mermaid
sequenceDiagram
    participant Browser
    participant Console as Management console
    participant Builder as Connection-request builder
    participant Backend as Backend conversation endpoints
    Browser->>Console: POST /v1/console/tickets (cookie, CSRF)
    Console-->>Browser: signed ticket
    Browser->>Console: open /v1/console/sessions, authenticate (ticket)
    alt text
        Console-->>Browser: ready (published revision)
        Browser->>Console: text.submit
        Console->>Builder: fresh single-use permit, conversationId, text
        Builder->>Backend: POST /v1/conversations/text
        Backend-->>Console: server-sent events
        Console-->>Browser: conversation.started (once, Console v2 only), text.delta, text.completed
    else voice
        Console->>Builder: ticket permit
        Builder->>Backend: upgrade /v1/conversations/voice, authenticate
        Backend-->>Console: ready, audio, transcripts
        Console-->>Browser: relayed after bounds checks
    end
```

For text the console keeps only the `conversationId` of the open test and mints a new permit on the
server for every turn. The browser never sees these permits. With Console v2 on, it gets the
`conversationId` once, in `conversation.started`, so that a tester can name the conversation in a bug report. The id alone
gives no access: only the owner can continue the conversation. The backend stores the history and the
console never reads it. Backend errors surface with their public code and reason unchanged.

## Test voice recording

The voice backend owns capture, policy and the [v1 media exchange](../specs/122-test-voice-recordings/contracts/media.md).
Management consumes that versioned contract, owns access, audit and erasure, and never records
the browser or reads runtime databases. One private append blob per recorded leg holds both
tracks, frame timing, peaks and cumulative seek index. There is no separate waveform or mix to
reconcile on deletion. See [data protection](security.md#test-voice-recordings).

```mermaid
sequenceDiagram
    participant T as Test client
    participant M as Management
    participant V as Voice backend
    participant W as Recording worker
    participant B as Regional Blob container
    participant A as Call audit
    T->>M: Speech ticket with per-session choice
    M->>V: Workload identity and signed permit
    V->>V: Admit call, check test policy and reserve if eligible
    V-->>M: ready with decision if requested
    M-->>T: Relay ready
    opt Accepted at ready
        loop Caller received or assistant sent
            V--)W: Offer timestamped PCM without waiting
            W->>B: Create once and conditionally append paired windows
        end
        V--)W: Stop capture and release call independently
        W->>B: Finalize acknowledged prefix if possible
    end
    T->>M: Audio range, peaks or deletion
    M->>M: Authenticate and check role
    opt Eligible principal and locator
        M->>B: Check scope, owner, expiry and state
    end
    alt Authorized
        M->>A: Reserve attempt before effects
        M->>B: Read indexed bytes or conditionally delete
        opt Audio stream
            M-->>T: Inline audio
        end
        M->>A: Record outcome including interruptions
        opt Non-stream response
            M-->>T: Peaks or empty deletion result
        end
    else Missing or denied
        M->>A: Audit denial
        M-->>T: Not found
    end
```

The session clock starts at `ready`, not at first speech. Agent changes never reset it.
Workers compress five-second windows off the audio path. When full, refuse a new recording.
A failed write is repeated for up to 30 seconds with its position in the recording as the
condition, so storage never keeps a part twice. On overflow or a longer storage failure stop
recording, not the call. Management reads under one ETag
and mixes only on demand. It completes non-stream audit before releasing the response; a
stream reserves before the first byte and completes after delivery or disconnect.

## Speaking Model and Working Agents

A voice session has two kinds of model. The **speaking model** (GPT-Live) talks with the caller;
the **working agents** (the configured Welcome, Routing, Goodbye and community agents, run by the
backend on a text model) do the reasoning, tool calls and handovers. Text conversations use the
working agents only. A call has one GPT-Live session from start to end: agents hand over to each
other behind it, and the session, its generation and its audio path stay as they are.

If GPT-Live refuses the start of a call, the runtime makes a second attempt with the same voice model
and, if the environment has another one, a third attempt with that model. All attempts share the 10
seconds of the start, and a call keeps the voice model it began with.

If a request to a text model fails, or has no first word after 6 seconds (`FIRST_WORDS_SECONDS`), the
runtime closes it and sends the same request to the other text model once. This works in both
directions, for the agents, the greeting, the goodbye and the check before a call. It has these limits:

- The runtime holds an answer back until its first word or tool call. After that, the other model
  stays out, so the person never hears two models. Tools that ran don't run again.
- If less than 6 seconds of the work are left, the other model steps in only after a failure.
- A refused sign-in, a fault of the store and an environment with one text model lead to no second request.
- Shortening the history uses only the strong model.

A model that fails three times in a row within 60 seconds counts as broken. For the next 60 seconds, a
new call and the next message of a text conversation ask the other model of its kind first and the
broken one last. Then one conversation tries it again, and a success ends this state. If both are
broken, the usual order applies. A running call keeps its order. Each replica counts for itself and
forgets the counts when it restarts ([log entries and alarm](runbooks/monitoring.md#diagnostic-events)).

```mermaid
flowchart TD
    S[Call starts] --> V1[Voice model]
    V1 -->|refused| V2[Same voice model again]
    V2 -->|refused| V3[Other voice model]
    V1 & V2 & V3 -->|begins| C[Call runs]
    V3 -->|refused| X[The call does not begin]
    C --> T1[Request to its text model]
    T1 -->|first word| A[Answer]
    T1 -->|fails, or 6 s without a word| T2[Other text model, once]
    T2 -->|first word| A
    T2 -->|fails| M["I could not finish that, please try again."]
```

```mermaid
flowchart LR
    subgraph Settings["Published configuration (schema 2.7.0)"]
        VI["Voice conversation instructions"]
        AI["Own words for the introduction as an AI"]
        VR["Voice platform rules"]
        VG["Voice global prompt"]
        TR["Text platform rules"]
        TG["Text global prompt"]
        AP["Agent prompt and description"]
        VA["Agent voice addition"]
        TA["Agent text addition"]
        RD["Routing descriptions"]
        AM["Agent model: Thorough or Fast"]
        MT["Allowed tools of MCP servers"]
    end
    VI --> Live["Speaking model (GPT-Live), one session per call"]
    AI --> Live
    AI -- "greeting or first answer" --> VoiceAgent
    AI -- "greeting or first answer" --> TextAgent
    RD --> Scope["Delegation scope: what the backend can do"] --> Live
    VR --> VoiceAgent["Working agents in voice"]
    VG --> VoiceAgent
    AP --> VoiceAgent
    VA --> VoiceAgent
    TR --> TextAgent["Working agents in text"]
    TG --> TextAgent
    AP --> TextAgent
    TA --> TextAgent
    Live -- "delegation" --> VoiceAgent
    VoiceAgent -- "reply parts, wait remarks" --> Live
    History[("Shared history: one per conversation")] <--> VoiceAgent
    History <--> TextAgent
    Live -. "transcripts" .-> History
    AM --> VoiceAgent
    AM --> TextAgent
    MT --> VoiceAgent
    MT --> TextAgent
    VoiceAgent --> Strong["Strong text model"]
    VoiceAgent --> Fast["Fast text model, optional"]
    TextAgent --> Strong
    TextAgent --> Fast
```

- Each working agent answers with the text model that its editor chose: the strong one, or the fast
  one of an environment that has a second (`CALLER_TEXT_FAST_DEPLOYMENT`). Without a second model,
  every agent uses the strong one. What else uses the strong model is in the
  [configuration guide](configuration-guide.md#text-model-of-an-agent-schema-250).
- The requests to both text models share the open connections of their conversation
  (`adapters/foundry_text.py`). No other conversation uses them, and each request still signs in for
  itself. In a voice call, the check of the strong model before the call opens the first one, and in
  text the greeting does. A free connection isn't used again after 45 seconds. After an answer, the runtime
  reads its end in the background for at most one second, and the next request waits up to 50 ms
  (`CONNECTION_WAIT_SECONDS`) for that end before it opens another connection. A request that is cut
  closes its connection, no model gets a request twice, and the end of the conversation closes the rest.
- The speaking model gets only the voice conversation instructions and the delegation scope: one
  line per community it may delegate for, either in its start instructions or as delegation
  updates. It never receives an agent's prompt, layers, additions or the shared history.
- The words that tell the speaking model to hand work to the agents depend on the model. The
  runtime chooses them in one place, `domain/voice_commands.py`, when a session starts or gets an
  update: for its own fixed sentences, the simulated caller's instructions and an unchanged
  shipped voice text. The texts of authors are sent as they are.
- The **shared history** belongs to the conversation, not to an agent. The runtime owns it: in
  voice it lives in the session's executor, ordered by session time, and holds the caller's and
  the voice assistant's transcripts, the delegation results, tool calls and results and
  handovers; it is purged when the session ends. In text it is loaded from and saved to the
  stored conversation. Every working agent continues from the whole history, and a handover
  passes the same history to the destination within the same work item.
- Handovers are SDK handoffs that the published graph offers to the active agent and the runtime
  checks again when they are applied; see [conversation endpoints](conversation-endpoints.md#handovers).
- A working agent's instructions are composed per modality: platform rules, global prompt,
  prompt, addition, blank-line separated with empty parts skipped, at most 36 KiB. When a text of
  the agent asks for `report_progress`, one line that there are no progress reports follows the
  platform rules, on top of that limit in the runtime. One fixed line about being an AI always ends the
  platform rules, also empty ones, and the speaking model gets one of its own; both come on top of
  the limits (feature 604). A projection
  from an earlier management release carries no layers, so the runtime's shipped platform rules
  stand in.
- Management stores only the values editors set and resolves every absent field to the shipped
  default in the runtime projection before computing `policyHash`. A session keeps the snapshot it
  started with.
- Working agents don't report progress, because each report would take a request to the model of its
  own (features 582 and 660). The shipped text rules ask an agent to say in its answer what it needs
  and what failed. In voice, the runtime fills a wait with remarks of its own. See
  [conversation endpoints](conversation-endpoints.md).

## Feature 002 Shared Test Runtime

The browser-test runtime, management console, ticket signer and same-origin relay are
implemented locally behind explicit reviewed composition. Default runtime startup still registers
no conversation socket, discovers no credentials and rejects the existing unqualified live
mode. Supplying reviewed `RuntimeOptions`, factories, workload identity and RSA verification
keys to `ConversationRuntime`, then passing it to `create_app(runtime=...)`, is the only
composition path; it registers the text and voice endpoints described in
[conversation endpoints](conversation-endpoints.md). A reference or constructor is not actual
environment qualification.

Management remains the owner of publication and capability authorization. Runtime refreshes
`GET /v2/runtime/configuration` through authenticated HTTPS, verifies the projected policy
hash and retains management's verified full graph hash. Each new browser admission explicitly
revalidates current publication inside its startup deadline, even within the ordinary thirty-
second refresh window. Existing sessions keep their exact immutable admission snapshot;
current grant/review/revocation intersection is checked by management before each capability.
No runtime path reads management's private container.

```mermaid
flowchart LR
    Browser[Explicit browser console] --> Gateway[Same-origin management console relay]
    Gateway -- "POST /v1/conversations/text (one turn)" --> Runtime[Workload-authenticated FastAPI runtime]
    Gateway -- "WS /v1/conversations/voice" --> Runtime
    Runtime --> History[(Text history, owner-keyed)]
    Runtime --> Authority[Runtime-owned Strong CAS admission authority]
    Runtime -- "heartbeat 10 s, release sweep 5 s" --> Authority
    Runtime --> Ending[Server-side end: Goodbye agent, then close]
    Ending --> Registry
    Runtime --> Registry[One pinned configured Agents registry]
    Registry --> Text[Explicit Foundry Responses API]
    Runtime --> Live[Foundry GPT-Live client delegation]
    Live --> Registry
    Registry --> Capabilities[Authenticated management capability gateway]
    Capabilities --> Policy[Current reviewed public read-only policy]
    Policy -- "same tool as the editor allowed" --> Servers[Public MCP servers from the console]
```

Text and speech share the configured Welcome, Routing, ordinary and Goodbye definitions,
one active owner and directed policy. Text opens no Live connection. Speech uses the OpenAI SDK
`live.connect()` client with client delegation (bounded frames, no proxy, no cross-origin
redirect; every event is validated locally) and the same application-owned reasoning backend,
not Responses delegation. The [settings](configuration-guide.md#explicit-browser-test-runtime)
name the voice deployment; without them it is `gpt-live-1`. There is no public-provider, legacy realtime or
alternate speech fallback. Capability calls use management's reviewed gateway, original
work deadline, zero retries and confirmed owner/generation-bound allocation intent.

Initial readiness performs a no-tool call through the pinned Welcome Agent; generated
readiness output is discarded, not fabricated as a browser reply. Speech additionally verifies
its Live startup. Timed input fragments are not complete ASR turns: only server-verified
accepted-audio fragments enter a bounded correlator, which hands a delegation the fragments begun
by its offset once the transcription wait is over. A request with words goes straight to the
active agent with the shared history, without another model call before it; that agent answers,
asks back in its own words or hands over, as in a text chat. Only a request without words is
answered with the request to repeat it, and then no agent runs.
Shared model storage is disabled and SDK-hosted trace upload is disabled.

The signed admission deadline is fixed at ticket-request receipt and lasts ten seconds;
permit lifetime cannot extend it. After initial ready it is historical, not a cutoff for
later work/media. Every accepted bounded-queue work item has one immutable budget (20 seconds
for text; for voice `speech_work_seconds`, 30 by default), including queueing, at most eight model/tool steps and segment changes, capped by current
authentication, original lifetime and idle limits. At most one item executes with one pending;
duplicates never replay or renew budgets. Continuous media uses current authority/session/
generation/credit checks rather than an artificial ten-second whole-stream timer.

One slow or failed check doesn't end a running call (issue 709). The runtime keeps the last state that the
store confirmed, with its time:

- **Voice calls and simulated callers** are checked once per second against the stored state and the
  identity that the sign-in service confirms. A check without an answer is repeated after 0.25 seconds.
  Only when the last successful check is 5 seconds ago does the call end with `authority_unavailable`.
  That is far below the 20 seconds after which another replica takes over the slots of a silent one.
- **Sound and other output** go on with the last confirmed state while it is less than 5 seconds old.
  They wait at most 0.3 seconds for the store then.
- **The work of an agent** repeats a failed read for up to 5 seconds, but never longer than its own time.
- **A confirmed refusal ends the call at once:** the slot was released, fenced or taken over, the call's
  time is over, or the identity changed. Only a store or a sign-in service without an answer can delay it,
  for about 6 seconds at most.
- **A text conversation has no check once per second.** It goes on after a bad check while the last confirmed
  state is less than 5 seconds old. With an older one it ends, for example after a longer silence of the
  model.
- Starts, writes and the release of a slot keep their own limits.

The log entry [`test.check`](runbooks/monitoring.md#repeated-checks) names the cause of each disturbance.

Authority is a separate fixed runtime-owned item, `browser-test-authority-v1`, in the existing
runtime container: Strong reads, conditional replacement, no automatic initialization/reset,
five occupied actor slots including uncertain cleanup, stable tenant/actor hashing independent
of cookies/mode, up to 100 unexpired consumed nonce digests and 128 KiB total metadata. History
records model/capability/Live intent before I/O, exact owner/epoch and bounded attempted/settled
watermarks. It never contains audio, transcripts, prompts or capability payloads.

### Slot lifecycle and server-side end (feature 008)

A failed test frees its slot within 30 seconds. The close of a failed test is bounded to 10 seconds;
what GPT-Live or a model request does not confirm in time is settled as `released_unconfirmed`. Every
replica writes an owner heartbeat every 10 seconds while it holds slots and sweeps the authority every
5 seconds: it releases slots that were fenced 20 seconds ago and slots whose owner has not written a
heartbeat for 20 seconds (a restarted or lost replica). A voice test the service ends (a second idle
limit without a word after Allegro asked whether the caller is still there, which it does no earlier
than after 60 seconds if the caller asked for a moment, 25 seconds before the time limit or the
sign-in expiry, or the conversation size limit)
moves to `closing`: the open wait's remarks stop, caller audio is no longer forwarded, the Goodbye
agent writes a short goodbye within 5 seconds (or a fixed guidance stands in), GPT-Live says it, and
the session closes normally by `closeBy` with `ended` `inactivity`, `time_limit` or
`ended_by_server`. If two requests in a row get no answer from a text model, the call ends the same
way with a fixed sentence and `service_unavailable`. Details are in [conversation endpoints](conversation-endpoints.md#server-side-end)
and [scaling](runbooks/scaling.md#slot-release-after-a-failure).

```mermaid
stateDiagram-v2
    [*] --> active: admission
    active --> active: idle limit, the caller is asked or has a requested moment
    active --> closing: next idle limit without a word, time limit, sign-in expiry, size limit or no text model
    closing --> released: goodbye delivered or closeBy, verified close
    active --> released: Stop, verified close
    active --> fenced: failure (browser, GPT-Live, model, store)
    fenced --> released: bounded close (10 s), or released_unconfirmed
    fenced --> released: sweep after 20 s (fenced or owner without heartbeat)
    released --> [*]
```

Stop and control loss synchronously fence business/output before awaited close or store work.
An agent change keeps the call's one Live session and its generation; work of the replaced agent
is fenced by the agent epoch, so its results are dropped. The caller interrupts the voice
assistant by speaking; no interrupt message retires a socket. Late frames retain their actual
old generation and cannot be relabelled; faults do not reconnect.
The application protocol enforces PCM16LE mono 24 kHz, target 960-byte frames, input maximum
1920 bytes, capture/playback windows 12000/24000 bytes, generation-bound sent/played ACKs,
8-KiB controls and one serialized sixty-four-message writer queue.

Cleanup is a separate one-way operation of at most ten seconds, allowed after session/login
expiry and never a delay to startup failure reporting. A trusted observation source records
actual adapter completion/closure separately from an owned-resource disposal probe; an
independent verifier compares exact authority history and evidence. Zero-attempt starts may
release after verified disposal; text requires settled/disposed non-Live work; attempted Live
requires its authenticated exact closure plus settled non-Live work. Cancellation, timeout,
empty local state, lease expiry or TCP close alone never release capacity. Lost proof after
restart remains unknown; there is no force-clear, orphan socket adoption or work replay.

Volatile context includes queue/history and is bounded to 256 KiB/session, with transcript at
64 KiB and separate configured model/prompt token bounds. Overflow fails and purges rather
than trimming security context. Owned state clears on termination within the five-minute
ceiling; this is logical disposal, not physical Python-memory erasure or provider-retention
qualification. Only accepted text and verified input speech refresh the 120-second user-idle
timer; silence, heartbeat and agent output do not extend it or the 600-second lifetime.

The suites run against controlled doubles (see [testing](testing.md)). Owned TLS tests use
generated certificates with required CA/hostname verification; controlled model, management and
store ports are not real Foundry/Cosmos/billing evidence. Separate native CI, actual
deployment/version/quota/identity/residency/retention, supported physical browsers/devices,
audible timing and real-duration capacity gates remain pending. The qualification driver defaults
to pending and cannot turn a manifest into live approval.

## Drafts in the live console

With [`CALLER_DRAFT_STORAGE`](configuration-guide.md#draft-storage) an editor of the v2 console works
on their own draft, and callers get a change only when it is published. It is off by default and
on in `int` since 2026-12-28, for tests of the maintainer with made-up data. The reviews by another person in
[#298](https://github.com/PerfectThymeTech/allegro/issues/298) are due before other people get access.

```mermaid
flowchart LR
    accTitle: Drafts in the live console
    accDescr: Editors work through the draft service and the guarded writer on their own draft in the configuration container. Publishing changes the draft and the live version in one transaction. The runtime reads the live version or the copy of a test, and a recovery task delivers waiting audit records.
    E[Editor] -->|save, discard, publish| S[Draft service<br/>owner and version checked]
    C[Colleague] -->|read only| S
    S --> G[Guarded writer]
    G --> P[DraftPartition<br/>limits and time limits]
    subgraph K["configuration, partition default"]
        D[(Draft, owner marker,<br/>receipts, test copies)]
        L[(Live pointer, marker,<br/>revisions)]
    end
    P -->|one transaction,<br/>ETags checked| D
    P --> L
    O[Direct request,<br/>default prompts] -->|as today| L
    R[Runtime] -->|live version, or the<br/>copy of a test| M[Read routes]
    M --> L
    M --> D
    V[Recovery task] -->|receipts to deliver| P
    V --> A[(configuration-audit)]
```

Drafts are items of the partition `default` beside the live version, so publishing ends the draft and
moves the live version in one transaction. Each write names the ETag that it read, so of two writers
exactly one wins. Queries replace what the test host keeps in memory, and the key of the page
versions comes from the console's signing key, so a restart changes nothing. Readers of revisions
never return a draft item. How long items stay is in the
[runbook](runbooks/platform.md#drafts-of-the-console).

## Test of a draft

An editor can test their own draft in Test Lab without publishing it. The runtime never reads the
draft: it reads a frozen copy that exists for one test session, or for one run of the
[Quality page](management-frontend.md#quality). Published revisions are tested the
same way, without the copy. Both need Console v2, which is on only in `int`, and
[drafts](#drafts-in-the-live-console) also need their own setting, which only
`int` has.

```mermaid
sequenceDiagram
    accTitle: Test of the editor's own draft
    accDescr: Management checks the draft, writes the audit record, stores a frozen copy and signs a permit that names it. The runtime reads the copy, compares its fingerprint and uses it for this session only. Management deletes the copy when the session ends.
    participant E as Editor in Test Lab
    participant M as Management
    participant S as Configuration store
    participant R as Conversation runtime
    E->>M: Ticket request with the choice "draft"
    M->>S: Read the caller's own draft and the live revision
    M->>M: Same checks as a publish
    M->>S: Audit record, then the frozen copy
    M-->>E: Single-use permit with the copy's id and fingerprint
    E->>M: Start the session with the permit
    M->>R: Permit
    R->>M: Read this id with its own identity
    M->>S: Read the copy, check hash and expiry
    M-->>R: Content
    R->>R: Compare id and fingerprint, pin for this session
    R-->>E: Conversation
    E->>M: Session ends or breaks
    M->>S: Delete the copy
```

If a step before the conversation fails, no test starts, and the live revision never takes the
draft's place. A copy for a session can't be read after 15 minutes: ten for the longest session and
five for its start and end. Storage then removes it, also after a crash. The threats and their
controls are in
[Tests of a draft or an earlier revision](security.md#tests-of-a-draft-or-an-earlier-revision).

## Text Conversation History

Text conversations are stored by the backend runtime so a follow-up turn can continue on any
instance (feature 003). The runtime is the
only reader and writer. The management service and the browser never read the container: the
console relays turns and conversation ids, and a stored conversation is addressed by the owner
key inside the signed start permit.

```mermaid
flowchart LR
    Browser[Browser] --> Console[Management console]
    Console -- "signed permit, text, conversationId" --> Runtime[Backend runtime]
    Runtime -- "read, create, replace (etag, item ttl)" --> History[(text-conversations)]
    Runtime -- "authority and slots" --> Authority[(call-sessions)]
    Management[Management service] -. "never reads" .-> History
    Runtime -- "stream" --> Model[Foundry text model]
```

Each item is keyed by owner (partition `/ownerKey`) and conversation id, holds the conversation's
shared history (history version 2: user text, agent answers, tool calls and results, handovers,
progress and condensed accounts) plus the agent position and a pending Routing destination, and
carries a 30-day `ttl` rewritten on every update. A voice session writes its history to this container
only when a person goes on by text. See
[conversation endpoints](conversation-endpoints.md), the
[text history runbook](runbooks/text-history.md) and the
[threat assessment](security.md#shared-conversation-history).

### From a call to text

In Test Lab, a person can go on by text where a call stopped. The runtime stores the shared
history of the call as a new text conversation and ends the call only when the store has confirmed it.

```mermaid
sequenceDiagram
    accTitle: A call goes on by text
    accDescr: The runtime stores the history of the call, compares it once more and then ends the call with the id of the text conversation. If storing fails, the call goes on.
    participant P as Test Lab
    participant R as Backend runtime
    participant H as text-conversations
    P->>R: switch
    R->>H: create with a new id
    H-->>R: confirmed
    opt Something new was said or done
        R->>H: replace with the newer history
        H-->>R: confirmed
    end
    alt Stored within 4 seconds
        R-->>P: ended with conversationId
        P->>R: text turn with conversationId
        R->>H: read
        R-->>P: answer of the same agent, without a greeting
    else Failed, unclear or too late
        R-->>P: switch.failed
        Note over P,R: The call goes on
    end
```

The agent, the version and the pending Routing destination stay the same. A request that was still
open is stored as not answered, so the next agent doesn't take it for done. The copy of a failed
try isn't deleted, but its id never leaves the runtime, and it expires like any other item. See
[what is stored](runbooks/text-history.md#words-of-a-call).

## Conversation records

Metadata is off by default, independently of test voice audio. Only `int` may switch it on, with made-up data.
One value creates the storage, a second one starts and stops recording. See
[the two values](runbooks/conversation-records.md#the-two-values).

With recording enabled, the runtime keeps one operational record per admitted conversation. It is
content-free, with one exception: the [short summary](#short-summary-after-a-conversation), if summaries are on. This is separate from both text history and the in-memory telemetry collector.
The runtime alone accesses `conversation-records` in Cosmos DB. Partitioning by `/id` keeps
updates and detail reads on one partition; range reads use indexed queries across partitions.
Management uses the [records API](conversation-endpoints.md#conversation-record-reads), not Cosmos.

```mermaid
sequenceDiagram
    accTitle: Recording without waiting for storage
    accDescr: The caller submits snapshots without waiting for record storage. Workers check text ordering before writing and report losses.
    participant C as Text or voice runtime
    participant R as In-memory recorder
    participant Q as Bounded queue
    participant W as Background workers
    participant D as Cosmos DB
    participant M as Metrics and events
    C->>R: Admit text or reach voice ready
    R->>Q: Submit create
    loop While active
        C->>R: Update position, event rows and counters
        R->>Q: Submit text transition or periodic checkpoint
    end
    R->>Q: Submit final snapshot on close
    alt Queue full
        Q-->>M: Count eviction or rejection, checkpoints first
    end
    Q-->>W: Dispatch retained snapshots in per-id order
    opt Unverified text continuation
        W->>D: Check history order on primary (no content)
    end
    opt Text goodbye
        W->>D: Confirm earlier turn completions before final
    end
    W->>D: Create or conditionally replace by ETag
    alt Committed
        D-->>W: Acknowledge version
    else Write budget exhausted
        W-->>M: Report failure and count loss
    end
```

Text reservations carry an opaque conversation key and ordered turn nonce. Conditional slot
removal keeps up to 100 releases eligible for 22 seconds (20 seconds queued plus two seconds
for dispatch), pruned on the next authority write. This includes failed turns that never save
history. A goodbye must see its pending predecessors among the record's 16 recent completions;
overflow or a persistent gap counts as unresolved loss, never a speculative final. This adds
no admission operation or record receipt.

The ordinary conditional history save carries the first successful goodbye marker forward.
If that save has not proved freshness, an isolated worker checks `textOrder` on the Cosmos
primary. Ordinary session reads can be stale. Later admissions leave even a pending goodbye
untouched. Once committed, no record replacement can move its expiry.

Events do not each trigger a write. A running turn or session checkpoints at most once per
ten seconds. Text also submits running/waiting transitions immediately. Workers share a
256-snapshot queue per replica, four in-flight slots and a two-second write budget including
at most one retry. They prioritize the nearest evidence expiry. A caller never waits for a
record commit. Readers may therefore see an earlier state, or no record yet.

```mermaid
stateDiagram-v2
    accTitle: Conversation record lifecycle
    accDescr: Running text and voice need fresh checkpoints. Waiting text lasts until idle expiry. Only text closed by idle or restart reopens. Goodbye is terminal.
    [*] --> Running: text open or first turn, voice ready
    state "active (running)" as Running
    state "active (waiting for text)" as Waiting
    state "ended (restart)" as Restart
    state "ended (idle)" as Idle
    state "ended (terminal)" as Closed
    Running --> Waiting: reply, failed turn or text disconnect
    Waiting --> Running: next turn before idle timeout
    Waiting --> Idle: idle
    Running --> Restart: runtime_restart after 30 s without evidence
    Idle --> Running: later text turn
    Restart --> Running: later text turn only
    Running --> Closed: text goodbye
    Running --> Closed: voice stopped, inactivity, time_limit, ended_by_server or service_unavailable
    Running --> Closed: voice lost_client or public error
    Closed --> [*]
```

Reads and same-turn updates apply the same deadlines as the background sweep, even before
a closing write commits. Evidence stamped before the 30-second deadline can arrive late;
evidence stamped at or beyond it cannot revive that running turn or session. The writer
retires that observer and counts one loss. An acknowledged duplicate is not a loss.
Restart ends at the last checkpoint; idle ends at the last reply, not when the idle timeout
is detected. A waiting text conversation uses its revision's idle timeout, not the 30-second
restart rule. A failed text turn retains its public code but does not end the conversation.
Reopening keeps the original start and bucket, clears the end fields and recalculates the
outcome at the next close. Length sums active intervals, excluding closed gaps and the final
idle wait. A text reopen retains the previous interval's boundary, even when detail rows
were truncated. A delayed checkpoint from that unfinished turn can extend its own
restart deadline only if stamped before the previous cutoff. It cannot change the
successor's live position, reply time or deadline. A failure or disconnect at or after
the applicable cutoff counts as one dropped turn, not a partial failure row or an
acknowledged completion. If the old turn finished in time, a delayed
completion replaces the restart with the reply's idle deadline. When that deadline covers
the newer admission, the two intervals count as one. The newer turn keeps its position
and last-turn facts. Turns after goodbye count only in a metric.

Only a new admission creates a record. A continuation queues behind a known create and
rechecks a miss off the caller path. Confirmed expiry, even at a periodic checkpoint,
retires the observer and counts as missing once for the turn. An
unconfirmed absence at the deadline counts as a drop. Neither imports history or creates
a replacement. See [record drops](runbooks/monitoring.md#conversation-record-drops).

### Short summary after a conversation

With `summaries_enabled`, the runtime asks the fast text model once after the end of a conversation and adds its
short answer to the record. This happens beside the conversation and has 30 seconds. Every way that fails ends in
"No summary" and changes nothing else.

```mermaid
flowchart TD
    accTitle: From the end of a conversation to its summary
    accDescr: After the end, the runtime waits for the stored end and a free place, asks the model once, checks the answer and stores it. Every other way ends without a summary.
    ended["The conversation ended: goodbye, or the waiting time is over"] --> stored{"Is the end stored, and has the conversation not gone on?"}
    stored -- "no" --> none["No summary"]
    stored -- "yes" --> said{"Did the person say or write something?"}
    said -- "no" --> none
    said -- "yes" --> place{"Is a place of the judges free, and could a conversation start too?"}
    place -- "not within 30 seconds" --> none
    place -- "yes" --> ask["One request to the fast text model"]
    ask -- "failed, or too late" --> none
    ask -- "answer" --> check{"Does the answer pass the check for secrets and personal data?"}
    check -- "no" --> none
    check -- "yes, digits replaced" --> write{"Is the record unchanged?"}
    write -- "no" --> none
    write -- "yes" --> summary["Summary stored with the record"]
    restart["Restart of the runtime at any point"] --> none
```

Only one summary runs at a time, and it uses the limits of the judges, so conversations go first. At most 256
conversations wait on a replica. What is kept and who can read it is in
[security](security.md#conversation-records-and-model-last-calls).

## Observability, Readiness and Local Mode

Each service owns its telemetry, metrics and readiness port. There are no cloud exporters in local
mode; each collector keeps at most 512 completed metadata spans and 512 events and clears them on
shutdown. OpenTelemetry providers are service-owned rather than a shared global provider.

```mermaid
flowchart LR
    Runtime[FastAPI runtime] --> RuntimeMemory[Bounded runtime metadata collector]
    Management[Reflex management] --> ManagementMemory[Bounded management metadata collector]
    Runtime -. W3C traceparent .-> Management
    Runtime --> RuntimeLogs[Structured runtime events]
    Management --> ManagementLogs[Structured management events]
```

Only fixed operation names and enumerated HTTP method, route and outcome attributes are accepted;
arbitrary attributes are rejected before a span starts. Credentials, prompts, audio, transcripts,
tool arguments and results, conversation text and raw exception messages are never recorded. Trace
context propagates only `traceparent`, never baggage or arbitrary tracestate. Correlation ids are
bounded opaque identifiers; invalid or credential-like values are replaced. Structured events carry
a UTC timestamp, severity, service, environment, allowlisted event and outcome, a correlation id and
available trace and span ids. Agents SDK tracing is off by default; its explicit in-memory opt-in
records fixed operation metadata without inspecting SDK payloads. Provider realtime tracing is
unavailable because no metadata-only destination exists. See [development setup](development-setup.md) and
[monitoring](runbooks/monitoring.md).

The runtime lifespan validates settings before creating telemetry or configuring the SDK.
`GET /healthz` is process liveness. `GET /readyz` returns 200 only when startup finished, the
injected readiness check answers within 250 ms and, when a conversation runtime is composed, the
text history store probe is fresh; otherwise it returns 503 with one fixed reason (`configuration_invalid`,
`dependency_unavailable` or `history_store_unavailable`). Shutdown clears readiness first. HTTP
middleware records only approved route categories and sanitized correlation ids; an unexpected
exception becomes a stable `internal_error`.

Local mode uses deterministic stand-ins behind the readiness port; live mode without reviewed
adapters is rejected at startup rather than falling back to them. Management passes its health API
through Reflex's `api_transformer` and applies mode validation and readiness in a public lifespan
task. Development uses ports 3000 and 8001 with loopback binding and disabled framework telemetry.

```mermaid
flowchart TD
    Local[CALLER_MODE local] --> Runtime[FastAPI runtime]
    Local --> Management[Reflex management]
    Runtime --> RuntimePort[Runtime readiness port]
    Management --> ManagementPort[Management readiness port]
    RuntimePort --> RuntimeLocal[Deterministic runtime stand-in]
    ManagementPort --> ManagementLocal[Deterministic management stand-in]
    Live[CALLER_MODE live] --> Rejected[Startup rejected without reviewed adapters]
    Browser[Manager browser] --> Management
```

Windows Granian can report an occupied port as OS error 10013 instead of 10048; the recovery tests
verify the original listener still accepts connections. See [testing](testing.md) for the suites
and [failure-gate evidence](acceptance/ci-failure-gate.md) for the recorded history.

## Service Status and Conversation Settings

The management Status and Settings pages read the runtime through one workload-authenticated call.
Management caches the answer for 60 seconds (a manual refresh skips it at most once per 10 seconds
per session) and records `status.check`; the runtime reuses its probe results for 60 seconds and
records `status.probe`. Neither side returns or logs a key, token or full URL.

```mermaid
sequenceDiagram
    participant B as Browser (Status or Settings)
    participant M as Management
    participant R as Runtime
    participant F as Foundry
    B->>M: GET /v1/status (session cookie, editor or tester)
    alt cached for under 60 s
        M-->>B: cached body
    else
        M->>R: GET /v1/status (workload token)
        R->>F: token for the Foundry scope and TLS connect (2 s, cached 60 s)
        R-->>M: hosts, deployments, reachability, voices, defaults, limits
        M-->>B: runtime reachable plus the runtime body
    end
    Note over M,R: Runtime unreachable: status null and the time of the last success
```

Schema 2.1.0 adds `routable` on communities and an optional `conversationSettings` object (voice,
reply length limit, idle timeout). The runtime reads both 2.0.0 and 2.1.0 revisions; an absent
`routable` means true and absent settings mean the environment defaults. Management writes 2.1.0
only, so deploy the runtime before the management app for any release that writes 2.1.0. The
runtime applies `conversationSettings` at admission and keeps them for the session's life.

## Removed Call-Era Components

Feature 003 removed the call lifecycle, per-call session repositories, capacity and owner-routing
services, provider callback and media routers, the development probe route and the Realtime model
adapter. Their design and evidence remain in the historical records under
[acceptance](acceptance/foundation.md) and `specs/`, which carry supersession notes.
