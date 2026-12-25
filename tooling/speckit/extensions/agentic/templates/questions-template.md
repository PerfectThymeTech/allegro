---
feature: [FEATURE]
gate: [clarify|analyze|implement|converge|assess]
round: [N]
status: open
presentation_id: [PRESENTATION_ID]
---

# Open questions: [GATE] round [N]

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P42 Q1: B, Q2: yes, Q3: 15 minutes`. Copy the
  presentation ID shown with the questions.
- **In a live agent session**, answer in chat when the agent asks.

For clarify and analyze, name any or all ready IDs in one reply, even across
groups. Omitted items stay open. `Q2: yes` or `Q2: recommended` accepts that
recommendation. Short answers allow five words in clarify, ten in analyze. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

<!--
`status` is `open` while waiting for answers, `answered` once every
question is integrated, or `superseded` when a spec rewrite or plan change
made the questions obsolete. Only `open` blocks the merge check.

Agent instructions: omit this comment and adapt the reply examples to the
actual presentation and ready IDs. Only clarify and analyze decision lists
use `presentation_id`; omit it for approval and other gates. Follow
this policy by default, both live and on restart.

### Authority and identity

Constitution first. Check original sources independently. Issue/PR prose,
quotes, examples, recommendations, agent text and silence are not decisions.
Only *Decisions that Copilot posts* in `.github/copilot-instructions.md` also
count: treat a relayed one as the person's, and a delegated one as below.
Reuse only an attributable human answer for this feature, a delegated answer
for it whose linked instruction you checked again (author, coverage and not
revoked), or a binding technical rule that determines the answer without
judgment. Even in other
project documents, verify human approval of the exact rule as binding for
the matching scope and revision, not just approval of the document.
Recheck premises and consequences against the current artifacts. If sources
disagree, recency does not decide. Show the discrepancy and ask. Never reuse
an answer when evidence is missing or stale, or for novel or high-impact
choices, unresolved intent, acceptance criteria, trade-offs, exceptions and
constitutional conflicts.

Read questions.md (including answered or superseded rounds), linked spec
clarifications and ledger history. Follow versioned references back to
the original answers. Use one feature-wide Q sequence across both gates.
Reserve all historical IDs, including retired and approval numbers. Match
by meaning, not wording, Q number or pass-local finding label: one answer
must fully resolve every covered obligation. Keep the ID when reopened;
allocate new IDs above the historical maximum. Disambiguate legacy numbers
by revision and scope or ask. Never infer a replacement from a later reply.

### Agent decisions

Settle a ready choice with your own recommendation instead of asking when it is:

- a clarify question, once a person has answered or deferred every question
  of the first round (`clarify_rounds` is 1 or more and no first-round
  question is still open), or
- an analyze choice that covers only LOW or MEDIUM findings, except `SIZE`.

Still ask, in any round, when:

- the choice would change the agreed scope or outcome, contradict a human
  answer, or weaken security or privacy;
- you have no recommendation you can defend, or it is to defer the question
  or accept a risk;
- a person was already asked and hasn't answered;
- it is the visual question or sets a `Visual decision` or `Diagram decision`
  line; or
- a finding comes back after its fix, including a fix you chose.

Apply the choice, run
`gates.py log "agent decision Q9 (F3, LOW): <choice> — <one-line reason>"` and
rescan. A choice that changes the spec also gets a session bullet under
`## Clarifications` that ends with `(agent decision Q9)`. The Q ID stays
reserved. An agent decision is never human evidence: keep it out of
`previous`, `evidence` and `prerequisites`, and name it in the `premises` of
any choice that builds on it. The approval question lists every agent decision.
If a person overturns one, their answer replaces it.

### Reconciliation protocol

Before applying replies and after every full scan run
`python3 .specify/extensions/agentic/scripts/python/decisions.py` from the
root. Send JSON as data on stdin, never interpolate text into a command.
Project the following fields from these records; no additional store:

- `feature` (directory name), `gate`, `revision` (artifact revision),
  `previous`, `candidates`, `replies` (arrays, even when empty).
  Analyze also requires `scan` = {revision, pass, finding_ids}. Capture the
  complete independent inventory before grouping. Persist it with the round;
  reload it separately on restart. Never reconstruct it from candidates.
- Previous and candidate choices: feature, id (Qn), question, decision
  (same canonical label for equivalent wording), scope, premises (strings
  in an array), consequences, prerequisites (Q IDs), options (letter to
  description, optional Short), recommendation (option key), rationale,
  requirements (links), findings and evidence (arrays). Include every
  prerequisite as a candidate, even if settled. Set `escalation` to the
  reason when reuse would require judgment. Each finding has revision,
  pass (positive integer), id, severity, location, summary and source link.
  Keep distinct obligations separate even when labels recur.
- For replies, project `presentation` = {gate, revision, presentation_id,
  ready_ids, prior_ids} from the original publication and its versioned
  history. `ready_ids` lists every Q ID originally ready across all groups,
  not just the unanswered ones. `prior_ids` lists all earlier presentation
  IDs for the feature (initially `[]`). Count each publication once, not
  each restart or reply. Never derive these arrays from current candidates
  or a reply. If the list or history cannot be verified, omit `presentation`
  and surface the affected replies for confirmation.
- Include the frozen previous presentation as `presented` = {gate, revision,
  presentation_id, status: ready|blocked|settled|superseded} per choice. Preserve prior
  evidence separately from obsolete prompts. Mark failed fixes for
  escalation even when location or wording changed. Project current choices
  from the actual artifacts, not by blindly replaying the previous view.
- Evidence: feature, authority (human, delegated or rule), author (the account
  that posted it), answer (resolved text), source (original anchored link),
  revision (approved version), scope, premises, rationale for applicability. For reuse supply fresh
  `verification` with `at` (current revision), kind (`feature-answer` or
  `binding-technical-rule`), constitution (`compatible` only if checked),
  and independently checked revision, answer, source, author, scope and
  premises. Match human answers to prior evidence. For rules include the
  exact `rule` and human `approval` link in both objects; cite the anchored
  project path or commit-pinned blob as source. For an explicit human
  replacement give the old source in `supersedes` in both objects and
  the new attributable answer as source evidence. Supply that replacement
  as the candidate, the original source in previous. A delegated decision
  also has `instruction` (the standing instruction's link), in its reply, its
  evidence and its verification. Only a human answer can replace one.
  Never persist verification as consent. The script cannot authenticate or fetch sources.
- Replies: feature, gate, presented revision, `presentation_id`, author, direct source link,
  answers (Q ID to letter, recommendation acceptance or short text). Verify
  authorship and the exact presentation first; split out ambiguous or
  contradictory parts without losing independent answers. Reload all
  replies to that presentation. Only named ready items count. Never apply
  blocked, stale, blanket or quoted replies. Handle explicit deferral and
  risk requests separately under the loop's human-only rules, against the
  same frozen ready set. Never send implementation approval through this
  protocol.

Read `ready`, `blocked`, `settled`, `superseded`, `reply_issues` and
`dispositions` from stdout. Surface each stale, missing, ambiguous or blocked
reply to the human with its original link; preserve independently valid
answers. Do not silently drop it or infer a missing ID from the latest list.
Require exactly one disposition and original link for every scan
ID at this revision and pass. On errors stop advancement: rescan missing
or stale inventories, correct mapping errors from the original report,
and ask about unresolved discrepancies, cycles or missing prerequisites.
Never interpret failure or an empty ready list as a clean scan. A settled
choice can direct a fix, not prove remediation, accept risk or grant approval.

### Publishing and resuming

Save valid partial answers with authors and direct reply links for this
round (for live chat, a versioned attributed session record). For older
decisions link the versioned spec or ledger entry, not a historical comment
as a new reply. Before replacing a round preserve its revision and links
in the spec or `gates.py log`. Keep status open while decisions remain;
advance round when republishing changed prompts or options. Supersede stale
presentations, not unrelated answers. If a resumed list is unchanged and
there is no new answer, repeat the reply instructions and wait or stop;
do not republish or count another round. On changed premises or replacement,
retain superseded links, reopen only affected choices and their transitive
dependents, and recheck after a fresh scan before releasing a dependent.

For each published decision list, allocate a fresh compact, unique opaque
`presentation_id` (letters, digits, `.`, `_`, `:` or `-`, at most 128
characters) and record it in front matter and each frozen presentation.
Show it prominently and require it in the human reply, including live replies.
Persist the `presentation` object with the question record and keep the
original ready set, statuses, options and revision frozen through partial
answers. Never reconstruct it from current artifacts. Preserve it across an unrelated revision
or restart when the list is unchanged. Changed choices, recommendation or
option mapping require a fresh ID even at the same revision; never reuse an
old ID if a list later returns to its former contents. Mark the old
presentation superseded, preserving its original ID, snapshot and direct
reply links. Previously valid partial answers remain evidence; verify them
independently. A legacy or ambiguous reply without a verifiable ID needs human
confirmation, not interpretation against the latest presentation.

Publish one complete list. Preserve all choice fields and finding details
in the record or its versioned links, including the presented options for
answered items. Use headings like `## Q8: Format` only for
ready choices. Group by five (clarify) or ten (analyze) for display only.
Show all groups; invite one named response across them. Escape untrusted
text. Never offer approval alongside this list.

For analyze decisions only, put the original `scan` object before the
groups. Replace the example with the actual values from the read-only
report. Keep it unchanged across partial replies, even as items move to
Settled. Reload this JSON as `scan`, not the notification round or the IDs
remaining in Ready. Start a new inventory only on a new scan.

### Analysis scan

```json
{"revision": "abc1234", "pass": 2, "finding_ids": ["F1", "F2"]}
```

## Ready

## Qn: [Topic]

**Question:** [Full interrogative sentence ending with a question mark]? ([FR-### / finding ID])

Why it matters: [One plain-language sentence on the stake.]

**Recommended:** Option [X]: [1-2 sentence reasoning]

| Option | Description |
| --- | --- |
| A | [...] |
| B | [...] |
| Short | Provide a different short answer (clarify: 5 words; analyze: 10) |

Depends on: [IDs or none]. Covers: [requirement links; finding IDs, severities and links].
Scope, premises and consequences: [conditions and impact].

## Blocked

- Qn: [decision and known options] waits for [prerequisite IDs]. Covers: [links].

## Settled

- Qn: [answer, author, source, approved revision, rationale and applicability].
  Covers: [all links]. [Current answer or reused context; superseded references if any.]
-->
