# Tasks: Validation catalog and revision-bound evidence

After approval, work in order: T001 → T002. Both edit the same guide; no parallel
edits or new setup. For each push, run the indicated [walkthrough](quickstart.md)
before and after editing. Check links with `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
(Foundation CI, native job): expect `documentation_verified`. Record results and
limitations in ledger history, not here.

## Phase 1: Select a check (P1)

- [X] T001 [US1] Add the lookup beside the tiers in `docs/testing.md` (FR-001, SC-001).
  Verify the commands against [their sources](research.md), not by running guide text.
  Walkthrough step 1 must find a supported command, prerequisites and working suite
  link for the browser fixture, recording fault and image verifier. Explain limits,
  full applicable validation for unknown impact and unchanged required checks.

## Phase 2: Hand off the result (P1)

- [X] T002 [US2] Add one short, copyable synthetic example and reuse rules in
  `docs/testing.md` (FR-002–004, SC-002–003). Check [all fields](data-model.md)
  and [fallbacks](contracts/handoff.md) with walkthrough steps 2–3. Expect success
  and a reasoned block, distinct failure/skip/unavailable/denied outcomes, and clear
  human and protected follow-up. Reuse equivalent evidence only; another revision
  cannot satisfy a required check. No forced denials, sensitive inputs or sign-off.
