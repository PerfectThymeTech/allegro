# Feature Specification: Correct the guides that are wrong today, security pages first

**Issue**: [#623](https://github.com/PerfectThymeTech/allegro/issues/623)

**Observed behavior**: Several guides say something that isn't true. The two security pages
matter most: they say that no environment stores drafts or has the speech model, although
`int` has both, that another person approves deployments, and they leave out who can
reach the recordings. Other guides describe the wrong start of review triage, a remark that
callers no longer hear, and a deployment input without its effect.

**Expected behavior**: Each named place says what the code, the environment file and the
settings on GitHub show today, or is deleted. No new section is added.

```sdd-scope
{
  "repair": false,
  "expected": "Each place named in issue 623 says what the code, the environment file of int and the GitHub settings show today, or is deleted. Nothing but documentation changes.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Operators, reviewers and contributors read these guides."},
    "intentChanged": {"value": "no", "fact": "The guides are corrected to match what already runs; no intended behavior changes."},
    "interaction": {"value": "no", "fact": "No page, call or command changes."},
    "interface": {"value": "no", "fact": "No route, setting, event or workflow input changes."},
    "data": {"value": "no", "fact": "Nothing stored changes."},
    "access": {"value": "no", "fact": "The rights of both apps are described, not changed."},
    "security": {"value": "no", "fact": "Two security pages are corrected; no control is added, removed or weakened."},
    "privacy": {"value": "no", "fact": "The pages say where sound can be processed; the processing itself stays as it is."},
    "breaking": {"value": "no", "fact": "Nothing that runs depends on these texts."},
    "destructive": {"value": "no", "fact": "Only wrong sentences are replaced or deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the earlier texts."}
  }
}
```

**Feature Branch**: `copilot/fix-wrong-guides-and-security-pages` | **Created**: 2026-12-30 | **Status**: Draft

**Input**: "Several guides are wrong today, including two security pages"

**Visual decision:** No visual. Only sentences and table cells change; no page of the console does.

**Diagram decision:** Add the missing access to the existing diagram of roles. The diagram of a
delivery run doesn't say who the reviewer is, so it stays. No new diagram.

## What was checked

| Place | Says | Shown by |
| --- | --- | --- |
| `docs/security.md`, *Personal draft isolation* | No environment stores drafts | `int` has `drafts_enabled: true` since 2026-12-28. The reviews by another person are still due ([#298](https://github.com/PerfectThymeTech/allegro/issues/298), [#297](https://github.com/PerfectThymeTech/allegro/issues/297)) |
| `docs/security.md`, *Generated speech for test cases* | No environment has the speech model | `int` has `gpt-audio-1.5` as `GlobalStandard` since 2026-12-29. A review agent has reviewed it for `int`; the reviews by another person are still due ([#273](https://github.com/PerfectThymeTech/allegro/issues/273)) |
| `docs/security.md`, *Deployment identity abused*, and `docs/runbooks/terraform-delivery.md`, *Protection* | Another person approves plan and apply | The `int` environment on GitHub requires a reviewer and prevents self-review, but its only reviewer also starts the runs. In the last four runs of the app environment, the same administrator started the run and skipped both reviews ([latest](https://github.com/PerfectThymeTech/allegro/actions/runs/52639878297)) |
| `docs/runbooks/platform-security.md`, *Roles* | Lists the rights of both apps without the recordings and the conversation records | Recordings: the runtime can create and extend them; management can list, read and delete them. Both rights cover only the `recordings` container and exist only where recordings are set up. Conversation records: the runtime can read, create and replace them, but not delete them; management has no direct access. `int` has both |
| `docs/runbooks/terraform-delivery.md`, *Roots* | Names `apply_changes` without its effect | It's off by default. Without it the apply job is skipped and the run is still green |
| `docs/runbooks/scaling.md`, *Work item budget* | "One moment, I'm checking that." after 5 s | The first remark comes after 2.5 s, or 4 s after words of the voice model, in the language of the conversation |
| `README.md`, step 3 | Review triage starts by itself, and `triage: apply` works | With `SDD_TRIAGE` set to `on-request`, only the label `sdd:re-triage` starts a round. The issue is the source for the current value |
| `docs/runbooks/scaling.md`, *Session lifetime and idle time* | The session ends | Only a voice call ends; a text conversation pauses. [#594](https://github.com/PerfectThymeTech/allegro/pull/594) already corrects this |
| `docs/conversation-endpoints.md`, `limits` in the turn timing table | The check of a request is a step | [#552](https://github.com/PerfectThymeTech/allegro/pull/552) removed the check. #594 doesn't correct this line |
| `docs/development-setup.md`, *Mode and Tracing*, in two sentences | Live startup is unavailable, and both services reject it | `int` runs in live mode. A service stops only when a live setting is missing or invalid. #594 doesn't correct this line |
| `docs/configuration-guide.md`, before *Identity and Permissions* | The management console isn't implemented | It runs in `int`. #594 doesn't correct this line |

#594 was read at `fad4d5cd`.

## Clarifications

### Session 2026-12-30

[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/630#issuecomment-8219140463)
round 1 (P623-1):

- Q1: Should this pull request also correct the three places left to #594? → A: Yes, all three.
  #594 is ready and doesn't change them any more.
- Q2: What should the two guides say about who approves a deployment to `int`? → A: Both, in one
  short, neutral sentence each: the rule asks for another person, and while one person maintains
  the repository, that person starts the run and approves it as administrator. Link #297.
- Q3: Should `docs/runbooks/platform-security.md` also list the runtime's access to conversation
  records? → A: Yes. Both stores go in the same row, each with what the runtime may and may not do.

Settled by the agent:

- Q4: Is this a repair that needs a failing test first? → A: No. Nothing that runs is broken and no
  requirement is restored, so searches for the old and the new wording are the proof
  (agent decision Q4).

## User Scenarios & Testing

### User Story 1 - A security reviewer starts from true pages (Priority: P1)

Someone who does the reviews that are still due reads the two security pages and learns what
is switched on in `int`, who can reach which data and who approves a deployment.

**Why this priority**: The open reviews start on these pages. A wrong page hides what needs review.

**Independent Test**: Compare each corrected statement with the environment file, the access
rules in the infrastructure code and the settings of the `int` environment on GitHub.

**Acceptance Scenarios**:

1. **Given** `docs/security.md`, **When** the reviewer reads about drafts and generated speech,
   **Then** it says that `int` has both, which reviews are still due, and that the sound can be
   processed outside the EU.
2. **Given** `docs/runbooks/platform-security.md`, **When** the reviewer looks up the rights of
   both apps, **Then** the access to recordings and conversation records is there with its limits.
3. **Given** both pages about deployments, **When** the reviewer reads who approves,
   **Then** they agree with each other and with what happens in `int`.

### User Story 2 - An operator or contributor isn't misled (Priority: P2)

**Why this priority**: These mistakes cost time but hide no risk.

**Independent Test**: Follow each corrected sentence and compare it with the workflow or the code.

**Acceptance Scenarios**:

1. **Given** a deployment started without `apply_changes`, **When** the run is green, **Then** the
   runbook has said that nothing was deployed.
2. **Given** `docs/runbooks/scaling.md`, **When** an operator looks up a slow answer, **Then** it
   gives the real time and language of the first remark.
3. **Given** `README.md`, **When** a contributor has open review findings, **Then** step 3 says how
   a triage round starts.
4. **Given** the three guides that #594 leaves wrong, **When** a contributor reads them, **Then** none
   says that a voice request is checked first, that live mode is unavailable or that the console
   isn't built.

### Edge Cases

- #594 merges first: its texts stay, and only what is still wrong is corrected.
- A statement is true for `int` but not for a new environment: the page names `int`.
- The same wrong statement stands elsewhere on a page that is corrected: it's corrected there too.

## Requirements

- **FR-001**: `docs/security.md` MUST say that `int` stores drafts and which reviews are still due.
- **FR-002**: `docs/security.md` MUST say that `int` has the speech model, that its sound can be
  processed outside the EU, and which reviews are still due.
- **FR-003**: `docs/security.md` and `docs/runbooks/terraform-delivery.md` MUST each say in one
  neutral sentence that the rule asks for another person and that, while one person maintains the
  repository, that person starts the run and approves it as administrator. Both MUST link #297.
- **FR-004**: `docs/runbooks/platform-security.md` MUST list the access of both apps to recordings
  and of the runtime to conversation records, in the table and the diagram, and when it exists. The
  row of the runtime MUST say for each store what it may and may not do.
- **FR-005**: `docs/runbooks/terraform-delivery.md` MUST say that without `apply_changes` nothing is
  deployed and the run is still green.
- **FR-006**: `docs/runbooks/scaling.md` MUST give the real time and language of the first remark.
- **FR-007**: `docs/runbooks/scaling.md` MUST say that only a voice call ends after the idle time.
  The text of #594 counts.
- **FR-008**: `README.md`, step 3, MUST say that the label `sdd:re-triage` starts review triage.
- **FR-009**: The change MUST correct or delete existing text only: no new section, and nothing
  outside documentation that changes how Allegro behaves.
- **FR-010**: `docs/conversation-endpoints.md`, `docs/development-setup.md` and
  `docs/configuration-guide.md` MUST NOT say that the check of a request is a step, that live mode is
  unavailable or that the management console isn't implemented.

## Success Criteria

- **SC-001**: Every place in scope matches its proof in *What was checked*; none of the wrong
  statements is left on the corrected pages.
- **SC-002**: The two pages that describe who approves a deployment don't contradict each other.
- **SC-003**: The change adds no heading to any guide.

## Assumptions

- `docs/process.md` and the other harness pages describe the default of review triage and stay
  as they are; `docs/setup.md` already explains `on-request`.
- Changing the protection of the `int` environment or the check of the delivery script isn't
  part of this issue.
