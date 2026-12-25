---
feature: 135-console-overview
gate: clarify
round: 1
status: answered
presentation_id: P135-1
---

# Open questions: clarify round 1

[Answered](https://github.com/PerfectThymeTech/allegro/pull/324#issuecomment-8075458629) with option A for Q1 to Q5 under
@marvinbuss's standing delegation. Integrated in [spec.md](spec.md#clarifications).

## Q1: Visual structure

**Question:** Does the Overview follow the structure and reading order in the issue's images?

Why it matters: it fixes what is built and checked in both themes.

**Recommended:** Option A: the issue already shows the wanted layout and character.

| Option | Description |
| --- | --- |
| A | Header with "Live on revision R13"; then a Service health card with "Checked", Refresh and three divided rows (icon, title, detail, time, state). Order: header, card heading, Refresh, conversation service, text model, voice model |
| B | A separate card per service |

Depends on: none. Covers: FR-002, FR-003, FR-005.

Scope, premises and consequences: v2 page only. The images show layout, not
measurements. The "Illustrative data" chip and other cards stay out.

## Q2: Diagram

**Question:** Does this page need a new documentation diagram?

Why it matters: a diagram must be maintained with every later card.

**Recommended:** Option A: one page reads two existing endpoints; text is clearer.

| Option | Description |
| --- | --- |
| A | Not required |
| B | Add a data-flow diagram |

Depends on: none. Covers: FR-002, FR-003.

Scope, premises and consequences: documentation only; the page is described in
`docs/management-frontend.md`.

## Q3: Nothing live yet

**Question:** When does the header say that nothing is live yet?

Why it matters: a new environment starts with a revision that has no community,
and calls are refused until one is enabled.

**Recommended:** Option A: it matches when calls can be answered and needs no contract change.

| Option | Description |
| --- | --- |
| A | When the active revision has no enabled community; every failed read says it can't be read |
| B | Only when no revision exists, with a new backend problem code |

Depends on: none. Covers: FR-002.

Scope, premises and consequences: header text only. Option B changes the
versioned contract, which the issue rules out.

## Q4: Retry while loading

**Question:** How does a user get Retry when loading takes too long?

Why it matters: the issue asks for Retry in loading and failure states, but a
second request can't start until the first ends.

**Recommended:** Option A: Retry appears exactly when it can work.

| Option | Description |
| --- | --- |
| A | Loading shows progress; after at most ten seconds it becomes a failure with Retry |
| B | Show Retry during loading and cancel the running read |

Depends on: none. Covers: FR-004.

Scope, premises and consequences: departs from the issue's literal wording. The
existing request limit and shared loading state are reused.

## Q5: No recorded call

**Question:** Which state does a reachable model with no recorded call show?

Why it matters: call times clear when the service restarts, so the elapsed time
is unknown.

**Recommended:** Option A: calling it Idle would claim 72 quiet hours nobody measured.

| Option | Description |
| --- | --- |
| A | Healthy, with "no call yet" as the time |
| B | Idle |

Depends on: none. Covers: FR-003.

Scope, premises and consequences: v2 card only; #118 later stores call times.
