# Implementation Plan: Console v2 Overview: audible latency

**Branch**: `copilot/add-audible-latency-card` | **Date**: 2026-12-27 | **Spec**: [#149](spec.md)

## Summary

Calculate one more card from the two answers that the cards of #148 already read, and show
one more value from each record that the Conversations page already reads.

Rationale: both answers and every record already hold the latency of #350, so no read,
endpoint or setting is added. Calculating on the server gives the browser finished texts
only; [rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright. No new dependency,
setting, endpoint, storage or Terraform. The runtime and its contract stay as they are.
The design builds on #417 (#161), which lands first.

Flow: open `/`, choose a range, or reach the refresh time → `OverviewKpiState` reads the
range once → the latency card shows together with the figures of #148 → **Retry** on any
card loads all of them. On Conversations the value arrives with its row.

Layout: the card takes the fourth column of the second row, after the two cards of #161
and before Service health. The column follows Length. The grid's own breakpoints and the
table's own scrolling apply on narrow screens.

Reading order: label, p95, change with its comparison, "Caller stops → first audio", the
percentiles from p50 to p99, then "Marker shows the 2.0 s target". In a row: the value,
then "above target".

Accessible use: the change is read as "down 0.3 s, better", and a percentile as "p99 2.6 s ·
above target". After a range change or **Retry** the polite status of the page also names
the p95 and its change; the automatic refresh says nothing and moves focus only to the card
whose focused **Retry** it removes. Failure is an alert, and **Retry** moves focus to its
card. Bars and marker only decorate the text.

Checks: unit tests for the texts and limits, state tests for a failed and a refused read,
and the existing keyboard journeys of the Overview and of Conversations in both themes,
extended. See [validation](quickstart.md).

## Decisions left to the plan

- **The latency is a third entry of the kept figures.** `figures` already gets both answers,
  so it calculates the card with them. `read` keeps its signature. The result is kept, shared
  and refreshed like the others, and the role check before and after the read covers it.
- **Missing latency fails alone.** If either answer has no `latency` field, the entry is empty
  and only this card says "Latency data unavailable". The other cards stay (FR-006).
- **Its own judgement.** `_change` of #148 counts "up" as better. Waiting less is better, so
  the new module judges its change itself.
- **Page state in `OverviewKpiState`.** Two values are written under the lock that writes the
  figures, so a late result or another range can't show old latency (US2.4).
- **`percentile_meters` takes rows from page state**, as `percentage_bars` does since #161. It
  says "above target" instead of "over target", and its note about the marker follows the
  rows, as in the issue. Only the component gallery uses it today.
- **The large p95 has no color of its own.** Its row in the percentiles is marked by color and
  in words directly below, so the color of the change keeps one meaning.
- **One target.** `VOICE_ANSWER_TARGET_SECONDS` in `targets.py` stays the only place.

## Access change

Impact: in the v2 shell, editors and testers can see p50, p95 and p99 of the waiting time per
range, its change, and the p95 of each conversation. No role, endpoint or contract changes.

Rollout: the change ships with the v2 shell, which is off by default everywhere. Nothing
here turns it on. The legacy shell gets neither the card nor the column.

Success and failure checks: both roles get the values; a session without a role, or one that
loses it during the read, gets none; a failed read or a missing value never shows as zero or
under another range; the Overview makes as many record reads as before.

Recovery: turn the v2 shell off, or revert the commits. Nothing is stored, so there is no
data to restore. If only the card causes trouble, removing it from `pages/overview.py`
leaves the other cards as they are.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Threats, failures and cost

| Risk | Control |
| --- | --- |
| A user without a role gets values | The Overview checks the role before and after the read; Conversations checks it before, and with this change also after the read of its rows; a refusal shows no value |
| A slow answer is hidden, or an old one shown | Unrounded comparison with the target; no value from another range; minimums of 20 and 100 turns |
| Usage leaks through counts | The numbers of turns stay on the server; the browser gets texts and bar widths |
| More load on the runtime | No additional read |

No new Azure resource, model call or log event. `overview.kpis` already records each read.

## Constitution Check

Passes before and after design, with one deferral that needs approval:

- **Disabled increment exception (X).** Editors and testers newly see waiting times, so the
  access design needs an independent security review. It is deferred to the activation issue
  #297, owner @marvinbuss, and is due before Console v2 is switched on or any affected live
  operation, whichever comes first. The increment stays inactive because both pages and the
  reader exist only in the v2 shell. Undo it by reverting the commits. Proof before merge: the
  [existing tests](quickstart.md) that keep v2 off by default pass unchanged.
- The role is checked on the server for every read, and least data leaves it (II). Docs change
  with the code (III). Tests come first (IX), approval precedes code (XI), nothing new is
  stored or served (XVI), and the journeys meet WCAG 2.2 AA in both themes (XVII).

## Project Structure

All paths are under `code/management/` unless they start with `docs/`.

- `management_app/services/audible_latency.py` (new): the texts, minimums, change and marks
  of the card, and the text and mark of one conversation.
- `management_app/services/overview_kpis.py`: the third entry of `Figures`.
- `management_app/state/overview_kpis.py`: show it, or its failure.
- `management_app/components/audible_latency.py` (new): the card.
- `management_app/components/audible_column.py` (new): the column and its cell.
- `management_app/components/charts.py`: `percentile_meters` as described above.
- `management_app/state/conversations.py`: two fields of `Row`, and the role check after
  the read of the rows.
- `management_app/pages/overview.py` and `pages/conversations.py`: only the lines that place
  the card and the column, because #143 edits the Conversations page at the same time.
- `tests/editor_app.py` and `tests/conversation_records.py`: latency in the controlled answers.
- `docs/management-frontend.md`, `docs/security.md` and `docs/testing.md`: the card, the
  column, the target, the minimums, the accuracy and who sees what.

Merge `main`, with #417 in it, before the first code change, and again before the last push.
