# Research: Remove the dead tools

## 1. Which behavior only the removed tests protect

- **Decision**: Compare the tests that stay with the tests that go by mutation, and keep or add a
  test for each behavior that only the removed tests notice or run. One new test is needed; see
  [the result](#result-of-the-comparison).
- **Rationale**: `test_rollout_report.py` and four tests in `test_check_environment.py` run real code
  of `check_environment.py`. Branch coverage shows which code would no longer run, but not whether a
  test would notice a wrong result, so both were measured.
- **Alternatives considered**: Moving all rollout tests was rejected, because they need the replay and
  its invented cases. Relying on coverage alone was rejected for the reason above.

### Result of the comparison

Measured on `2a888961`. "Staying" is `test_check_environment.py` without its four
`test_rollout_capture_*` tests.

| Measurement | Result |
| --- | --- |
| 477 small changes to lines 385 to 830 of `check_environment.py`, one at a time | Only the removed tests notice 13 of them. All 13 are in the recording, which goes, too |
| Branch coverage of `check_environment.py` | Outside the recording, only the removed tests run one branch: line 578, when the condition is false. A failing revision keeps the reason from the list although the read by name gives another one. No test checks this result today, so the change adds one |
| Coverage of `ci.py`, `smoke.py`, `validate_environment.py` and `verify_published_images.py` | The staying tests run every line and branch that the removed tests run |

So the four `test_rollout_capture_*` tests are deleted and not rewritten.

## 2. How the docs check treats links in specs

- **Decision**: One rule in `validate_documents`: a broken link stops the check, unless the document is
  under `specs/` and the target is inside the repository but outside `specs/`. For such a link the
  check prints one JSON line with the document and the link, and goes on.
- **Rationale**: Finished specs are history, and their directories may not be edited by another feature.
  A single `print` in the format of the other output is as cheap as the maintainer asked (Q1).
- **Alternatives considered**: A list of allowed links needs upkeep with each deletion. A check that
  tells finished from open specs needs the ledger, and specs 001 to 008 have none. Stubs at the old
  places would keep the names in the search.

## 3. How the rollback pulls without the copy section

- **Decision**: `docker logout ghcr.io`, then `docker pull` for each app, in one block that works in
  Bash and PowerShell. The old steps with a temporary Docker configuration go.
- **Rationale**: `int` pulls without a sign-in. After the sign-out, a private or missing image fails for
  the maintainer as it would for `int` (Q4).
- **Alternatives considered**: Keeping the shared pull recipe keeps about 100 lines for two commands.

## 4. What else would be left without a use

- **Decision**: Nothing more is deleted. `psutil`, `httpx` and the other packages in
  `code/tools/pyproject.toml` are still used by tools that stay, and so are the functions of
  `verify_published_images.py`, `ci.py` and `smoke.py` that the removed tools imported.
- **Rationale**: The locks stay unchanged, so CI installs the same packages as before.
- **Alternatives considered**: None. This was a check with one possible answer.

## 5. The persistence profile in the management tests

- **Decision**: `US2_REAL_COSMOS_PROFILE` in
  `code/management/tests/integration/test_configuration_persistence.py` loses the keys `runner` and
  `runnerImplementedBy`. The other fields stay.
- **Rationale**: They name `verify_release.py` as a future runner, no test reads them, and the search
  must not find the name (SC-001).
- **Alternatives considered**: Deleting the profile was rejected: it describes the live test of the
  store, which isn't part of this issue.
