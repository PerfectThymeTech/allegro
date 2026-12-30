# Implementation Plan: Answer sooner in voice

**Branch**: `copilot/feature-answer-sooner-in-voice` | **Date**: 2026-12-30 | **Spec**: [#587](spec.md)

## Summary

Two parts that work on their own. First, Routing is offered every enabled agent of the
communities it can reach, so one handover is enough. Then, in voice, the first sentence is
spoken while the agent still writes, and the log shows the times. Decisions are in the
[research](research.md), states in the [data model](data-model.md), log fields in the
[contract](contracts/turn-log-fields.md) and the checks in the [quickstart](quickstart.md).

Rationale: Both parts extend code that exists: the list of allowed handovers, the delivery of answers in parts and the event for each turn. No new service, dependency, setting or message is needed. Sentence by sentence, a fixed number of agents and a second log event were rejected, see the research.

Checks: Tests come first and fail before each part. pytest for the runtime and the console, the repository check with its linters, the browser test of the Handovers tab, and Project checks in CI. Before a release, a Test Lab check in int as constitution XVIII requires.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Technical Context

Python 3.15 and asyncio in `code/backend` (FastAPI, OpenAI Agents SDK) and `code/management`
(Reflex); pytest. No new dependency, storage, permission or Terraform change. Paths without a
folder are below `code/backend/src/caller_runtime/`.

## Design

### Part 1: direct handovers

1. **Allowed (FR-008, FR-010).** `services/handover_rules.py`: for Routing, `destinations` also
   returns the other enabled agents of each routable community, with the path `routing`, their
   community and `optional`. They come after today's list, by name, and are numbered on, so
   today's destinations keep their order and their names `handover_<n>`. A transfer to one
   community already allows only destinations of that community, so all its agents are offered
   then. `ConversationPolicy.handover` checks against this complete list and needs no
   change. What other agents may do stays as it is.
2. **Fallback (FR-009).** The first agent's description gets the sentence from the research if
   further agents of its community are offered in this step. The rules for asking one short
   question stay.
3. **Fit (FR-011).** `services/conversation.py`, `_handoffs`: before each step, optional
   destinations are left out from the end until the request fits into `max_input_tokens`.
   Without any of them it is exactly today's request. One function computes the size, and
   `adapters/foundry_text.py` uses it for its own check too, so both always agree. The 128 tools
   of the model service need no check: this limit counts 1,024 for each and is always lower.
   `composition.py` passes the limit on. The event `test.routing.offer` says how many are left
   out.
4. **Same rule everywhere.** `domain/visibility.py`, `resolve_handover`, still has the old rule
   and is used only by tests. It gets the new rule.
5. **Console (FR-014).** `management_app/pages/studio_inspector/handovers.py`: one sentence for
   Routing. The rows stay one for each community. `code/contracts/handover_vectors.py` gets the
   second agent, and the console's test compares its rows by community.

### Part 2: the first sentence

6. **Find it (FR-003, FR-004).** `services/speech_parts.py`: `first_sentence(text)` returns the
   text up to the first sentence end that counts, or nothing.
7. **Speak it (FR-001, FR-007).** `services/conversation.py`, `_execute`: in voice, as soon as
   `first_sentence` finds one, a task gives it to the voice with the new note. It uses today's
   delivery, with the wait for silence and the second attempt. A long sentence is split by size
   as today. Text conversations never enter this path (FR-013).
8. **Settle it (FR-002, FR-005, FR-006).** One method ends this task and is called on every way
   out. It withdraws a sentence only at the last check before the write to the voice
   (`still` of `append_context`), which also ends the waits before it. A write that has begun is
   never cancelled: the sentence counts as sent, and its result is awaited. A withdrawn sentence
   ends its delivery at once, without the wait for its first word and without a second attempt.
   - *The answer is complete*: if it was withdrawn, the whole answer is spoken as today.
     Otherwise the rest follows as a later part does today: after the acknowledgement of the
     first sentence or 2 seconds, and without the wait for silence.
   - *A tool is about to start, or a handover to be applied*: a sentence that was heard is
     recorded, the next step gets the line that says so, and a new wait begins. A withdrawn
     sentence stays unheard. The tool or the handover goes on only after this.
   - *Failure or time limit*: a heard sentence is recorded, then comes today's failure sentence.
   - *Goodbye*: as for a failure, but without a further sentence.
   - *End of the call*: the task is cancelled with the work, as today.
9. **Interruptions.** The conversation counts as speaking from the first sentence until the rest
   is given. An interruption in between is therefore seen, and the rest is dropped into the
   quiet note of today. If nobody heard the first sentence, the whole answer is dropped, as today.
10. **Remarks (FR-006).** Giving the first sentence ends the wait of this request before
    anything is sent, so a remark that waits is dropped at its last check. That check also
    refuses remarks of other open requests while the conversation counts as speaking. This
    builds on the waits of #590.
11. **Times (FR-012).** `services/turn_timing.py`: `test.turn` gets the fields of the contract.
    For an early sentence the end of the turn is only noted. A tool or a handover takes it back.
    It counts once the agent has finished the answer and the first word was spoken, and is
    reported when the rest begins or the turn ends in another way. Until both are true, the turn
    has no answer: an interruption, a failure or the end of the call ends it as today. The live
    `turn.timing` of the Studio comes at the same moment and always before the next turn, as the
    Studio needs. `observability.py` allows the new names.

### Points of the independent review

@marvinbuss decided these in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8220144192),
after the review of T001 to T006. Where they differ from a step above, they count. The spec
stays as it is: a listening sound isn't an interruption, and what nobody heard wasn't said.

13. **Sentence end (point 7).** A full stop in front of a digit doesn't end a first sentence
    ("Bestellung Nr. 4711", "ca. 3 Tage").
14. **Heard sentence (points 2 and 5).** The next step gets the heard sentence as an `assistant`
    item, and right after it a `developer` message with fixed text only: the caller has heard it,
    don't repeat it, and if it turns out to be wrong, say so and correct it.
15. **Community name (point 4).** At Routing, the descriptions of the first agents and the further
    agents start with the name of their community. This applies when a step offers at least one
    further agent. Without any, the request stays exactly today's (step 3). Name, description
    and the sentence for the first agent stay within 1,000 characters together.
16. **Destinations that aren't enabled (point 6).** `_handoffs` leaves out every one of them, not
    only optional ones, before anything is counted against the 128 names.
17. **No first sentence after an action (point 9).** `_execute` starts none once an action of the
    step was called, and settles one that was started also where it goes on after a tool or a
    handover.
18. **Listening sounds (point 3).** One or two words from the console's list, within 1 s, don't
    drop what is left of an answer. The runtime has its own copy of the list and the limits.
    `code/contracts/listening_vectors.py` holds them with examples, and a contract test on each
    side compares both. The transcript comes in pieces, so the pieces of one stretch of the caller
    are judged together: "Okay, stop" drops the rest. A new request drops it as before.
19. **The rest is checked (point 1).** After the rest of an early answer was sent, the runtime
    watches whether GPT-Live begins it. This holds back nothing that is spoken.
    - *Begun*: GPT-Live has said more words than the first sentence has, or the first words of the
      rest. In doubt it counts as begun, so that nothing is said twice.
    - *Lost*: the caller was heard after the rest was sent and before it began, and then neither
      side says a word for 4 seconds. The rest is given once more through the second half of
      `_deliver`. If it stays unheard, it is recorded as not delivered and `test.delivery` logs
      the failure.
    - *A real word such as "Stop"* drops the rest, as in step 18. It isn't given again, only
      recorded and logged as not delivered if GPT-Live stays silent.
    - *Without a sound of the caller* the answer counts as given, as before. The same applies
      when the time for the request is nearly over. A newer request ends the watch, and the
      conversation doesn't count as working during it, so the outcome of a call that ends then
      stays the same.

### Second look of the independent review

@marvinbuss decided these in
[this comment](https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8222423593),
after the review of T007 to T012. They change step 19 and nothing else.

20. **A new stretch of words begins the rest (N1).** GPT-Live uses its own words, so it can say the
    whole answer with fewer words than the first sentence has. The rest therefore also counts as
    begun when GPT-Live starts to speak again after a pause (`SPEAKING_SECONDS`, 0.5 s) once the
    rest was sent. The pause may have begun before that. The comparison of words in step 19 stays
    for a rest that follows without a pause.
21. **No watch for a request that already waits (N2).** When the newest request is another one as
    the rest is sent, the runtime doesn't watch: a second attempt would be refused, and the next
    request would only start later. The answer then counts as given, as before step 19. A request
    that arrives during the watch still ends it.
22. **Meaning of `work_seconds` (N3).** It includes the watch, so it can be longer than before
    although nobody waited. The runbook says so, and names `turn_seconds` as the value to compare
    with earlier calls. No field changes.

### Both parts

12. **Documents (constitution III).** Each part changes its own:
    - Part 1: `docs/configuration-guide.md` (communities, the Handovers tab and the notice for
      editors in *Handovers*), `docs/conversation-endpoints.md` (handovers),
      `docs/runbooks/communities.md`, `docs/runbooks/monitoring.md` (the new event), and
      `docs/capacity.md` and `docs/management-frontend.md` where they name the old rule.
    - Part 2: `docs/conversation-endpoints.md` (speaking, waits, turn timing) and
      `docs/runbooks/monitoring.md` (fields and query).

Flow: The caller asks. Routing hands over once. The agent writes, the first sentence is spoken, and the rest follows when it is complete. An editor opens Routing in the Studio, selects Handovers and reads the sentence above the list of communities.

Layout: One paragraph above the list of communities in the Handovers tab of Routing, in the style of the text around it: "Routing can hand over to any enabled agent of these communities, even without a link. If no other agent fits better, the entry agent gets the request." Rows, buttons and all other agents stay the same.

Reading order: The paragraph comes after the heading of the group and before its first row, in the page and for screen readers.

Accessible use: Plain text in the page. Neither color, an icon nor a tooltip carries its meaning alone. It takes no focus, needs no new control and wraps at 320 px and 200 % zoom.

Impact: Callers can reach every enabled agent of a routable community from Routing, also one without a link, and with it that agent's tools. Tools, sign-in, roles and the other agents' handovers stay. Every handover is still checked when it is applied, and an editor keeps an agent away by disabling it. Callers may hear a sentence of an answer that then fails or changes direction.

Rollout: One release of the runtime and the console, with no setting, migration or new publication. New conversations use it at once with the published configuration. Editors are told by the notice before the release. Only int, with made-up data and one person, until the Test Lab check has passed and the affected owners have reviewed it.

Success and failure checks: Success is a lower turn_seconds than on 30 December and mostly one handover for a first request. Failure is a sentence said twice, a remark after the first sentence, more failed requests, a worse Test Lab result for the right agent, or a large pause_seconds.

Recovery: Deploy the previous images of the runtime and the console. Nothing is stored, so nothing has to be migrated back. Running conversations end with their replica, as in every release. Each part is in commits of its own and can be reverted alone.

## Known limits

- **Pause before the rest**: if the agent writes for longer than the first sentence is spoken,
  the caller hears silence. `pause_seconds` shows it. Nothing is prepared for it (Q3).
- **Wrong sentence end**: an abbreviation such as "Dr." after five words can cause a pause at
  the wrong place. No word is lost.
- **Tool or handover after a spoken sentence**: it waits until the first word of the sentence is
  heard. If the voice loses the sentence, this takes about 4 seconds and the second attempt. It
  happens only if the agent wrote more than one sentence first.
- **Interruption while the agent still writes**: the log has no time to the answer for this
  turn. It counts as interrupted, also if the caller heard the first sentence of an answer.
- **Wrong first sentence**: the agent can say something that its tool then contradicts, for
  example Friday instead of Monday. The caller has heard it. The next step is told to correct it,
  but nothing guarantees that the model does.
- **Listening sounds**: only the list counts. A sound that the transcript gives in pieces smaller
  than a word can still drop the rest, and the log can still count such a turn as interrupted.
- **Check of the rest**: it compares words and pauses, not the meaning. If GPT-Live pauses within
  the first sentence, says it in more words, or reacts to the caller, a lost rest can count as
  spoken. The other way round, a rest that follows without a pause, in few and other words, isn't
  recognized: if the caller is heard and then waits, it is said twice. Only the rest after an
  early first sentence is checked, not the later parts of an answer that was given as a whole.
- **Time limit**: if the time for a request is nearly over when the answer is complete, the rest
  is dropped, as later parts are today.
- **Very many agents**: one that is left out and has no link stays out of reach, as today. The
  event says how many are left out, and a link from the first agent makes them reachable.
- **Very many communities**: the first agents and Goodbye are never left out. If they alone
  don't fit, for example with 50 very long descriptions, the request fails as it does today.

## Constitution Check

Before design: no violation. After design: no violation.

- **II, Security-First**: no new right or secret. The published configuration still decides, and
  the log holds times, yes or no, and a number.
- **III, Documentation**: each part changes its documents.
- **VI, Real-Time Call Handling**: the stream is read on while the voice speaks. There is at
  most one task for each step, and it is always settled.
- **VII, Logging**: fixed fields through the existing list of allowed names.
- **IX, Test-First**: every task that changes behavior starts with a failing test.
- **X, Specification**: Enhanced track, because callers reach more agents. Threats and failures
  are under Impact, Recovery and Known limits. The cost is a longer request at Routing: up to
  about 1,024 counted tokens for each offered agent, against one saved step. The affected
  owners' review is due before anybody else gets access, before real callers and before any
  other environment.
- **XVI, Simplicity**: no setting and no preparation for sentence by sentence.
- **XVII, Accessible Frontends**: plain text in the reading order.
- **XVIII, Evaluated Agent Behavior**: a recorded Test Lab check in `int` before the release.

## Project Structure

```text
code/backend/src/caller_runtime/
  services/{handover_rules,conversation,conversation_agents,speech_parts,turn_timing}.py
  domain/visibility.py  adapters/foundry_text.py  composition.py  observability.py
code/backend/tests/{unit,integration,load}/   new: integration/test_early_answer.py
  services/listening_sounds.py   new, for step 18
code/contracts/{handover_vectors,listening_vectors}.py
code/management/management_app/pages/studio_inspector/handovers.py
code/management/tests/{unit/test_handover_rows.py,browser/test_studio_inspector.py}
docs/
```

## Rollback

See Recovery. Reverting part 2 leaves the direct handovers in place, and the other way round.
