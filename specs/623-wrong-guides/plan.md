# Implementation Plan: Correct the guides that are wrong today, security pages first

**Branch**: `copilot/fix-wrong-guides-and-security-pages` | **Date**: 2026-12-30 | **Spec**: [#623](spec.md)

## Summary

Eight guides get true sentences in one commit. Nothing but Markdown changes. See
[decisions](research.md), [data](data-model.md) and [how to verify](quickstart.md).

Rationale: Each wrong sentence is replaced or deleted where it stands, because that is the smallest change that makes the pages true. A new section or a page about the state of `int` would need upkeep and is ruled out by the issue.

Checks: The search in the quickstart finds every wrong statement before the change and none after it. `ci.py check` runs the linters and the documentation checks, and Project checks runs the complete suite in CI.

Evidence: {"track":"standard","reason":"No proven internal repair","required":["spec","ledger","scope","expected outcome","plan","rationale","checks","research","data model","quickstart","tasks","current scope"]}

## Technical Context

Markdown and one existing Mermaid diagram. Python, Terraform, hosting, storage, workflows and
dependencies stay as they are. Tools: `code/tools/scripts/ci.py check` (linters, type checks,
documentation and repository checks) and, in CI, `Project checks`.

## Constitution Check

Before design: no violation. Principle III asks for true documentation. Principle IX asks for a
regression test with a bug fix; no executable behavior changes here, so the search before and
after the change takes its place (agent decision Q4). Principle XIII: no shared asset changes.

After design: no violation, for the same reasons.

## New texts

Line numbers are those of `c5509773`.

### Security pages first

1. **`docs/security.md:569`** (FR-001). "which no environment sets before the reviews in #298" becomes:
   "which is on in `int`. Its reviews by another person are still due
   ([#297](https://github.com/PerfectThymeTech/allegro/issues/297))". "It binds" becomes "The contract binds".
2. **`docs/security.md:852`** (FR-002). "none has it yet. The independent … switched on" becomes:
   "`int` has it as `GlobalStandard`, so the sound can be processed outside the EU. A review agent has
   reviewed it for `int`; the security and privacy reviews by another person are still due
   ([#273](https://github.com/PerfectThymeTech/allegro/issues/273))."
3. **`docs/security.md:436`** (FR-003). "required reviewers before plan and apply" becomes "a review before
   plan and apply", and the cell ends with: "The rule asks for another person, and while one person
   maintains the repository, that person starts the run and approves it as administrator (reviews by
   other people: [#297](https://github.com/PerfectThymeTech/allegro/issues/297))".
4. **`docs/runbooks/platform-security.md`**, *Roles* (FR-004):
   - Diagram: a new arrow from the runtime to Cosmos DB says "Conversation records: read, create,
     replace". A new node "Recordings" gets an arrow from the runtime ("Create and extend") and from
     management ("List, read and delete").
   - Row *Management*, holds: "where recordings are set up, list, read and delete in the container
     `recordings`". Doesn't hold: "any direct access to conversation records".
   - Row *Runtime*, holds: "where recordings are set up, create and extend them in the container
     `recordings`; where conversation records are stored, read, create and replace them". Doesn't hold:
     "read, replace or delete of recordings; delete of conversation records".

### Other guides

5. **`docs/runbooks/terraform-delivery.md:98`** (FR-003). "The environment requires reviewers … the apply
   job." becomes: "The rule asks for another person to approve the plan job and, after reading the job
   summary and the plan, the apply job, and while one person maintains the repository, that person starts
   the run and approves both as administrator (reviews by other people:
   [#297](https://github.com/PerfectThymeTech/allegro/issues/297))."
6. **`docs/runbooks/terraform-delivery.md:16`** (FR-005). After the inputs: "`apply_changes` is off by
   default: without it, nothing is deployed and the run is still green."
7. **`docs/runbooks/scaling.md:32`** (FR-006). The sentence with "After 5 s" becomes: "After 2.5 s, or 4 s
   after words of GPT-Live, a speech caller hears a short remark in the language of the conversation."
   Row 34 (FR-007) belongs to #594. It's edited here only if #594 is closed without it.
8. **`README.md:34`** (FR-008). "Review triage handles the review comments." becomes: "The label
   `sdd:re-triage` starts review triage, which handles the review comments." After the three replies:
   "Then add the label again, so that triage carries them out."
9. **`docs/conversation-endpoints.md:722`** (FR-010). The sentence about the check is deleted.
10. **`docs/development-setup.md:747`** (FR-010). "live startup is unavailable until …" becomes "`int` runs in
    live mode". Line 762: "Both services reject live startup rather than falling back to local adapters."
    becomes "In live mode, both services refuse to start when a required setting is missing or invalid,
    and never fall back to local adapters."
11. **`docs/configuration-guide.md:454`** (FR-010). The half sentence about the console is deleted.

No heading is added (FR-009). #594 changes five of these files on other lines, so either pull
request can merge first.
