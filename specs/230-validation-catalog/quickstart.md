# Acceptance walkthrough

Start at [Testing](../../docs/testing.md) with the [prepared environments](../../docs/development-setup.md#locked-python-preparation).
Check the guide as text; never extract or run Markdown fences.

1. **FR-001**: Find the three changes from the tier list. Compare commands, working
   directories, prerequisites and links with [the runner and test references](research.md).
   Confirm `ci.py test` covers the browser fixture, not just quick tests. Unknown impact
   must lead to full applicable validation. A missing or unsupported selector fails this check.
2. **FR-002/003**: Copy the single example. Identify every [field](data-model.md),
   the success and the block. Classify an assertion mismatch, skipped case, missing
   browser and refused execution separately. Confirm a safe next step and no implied
   human or protected sign-off. Use scenarios only; do not force a failure.
3. **FR-004**: Keep inputs and scope fixed, then vary the fixture, platform, scope
   and commit separately. Expect reuse only for equivalent coverage, never transfer
   of a required check between commits. Follow the [handoff rules](contracts/handoff.md).
4. Check titles and links with the existing [documentation validator](../../code/tools/scripts/verify_docs.py).
   Record the tested revision and any limitations in the ledger, not the example.
