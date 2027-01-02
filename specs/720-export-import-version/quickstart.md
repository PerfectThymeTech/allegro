# Validation — #720

From the repository root with [prepared environments](../../docs/development-setup.md) and
synthetic data only. Browser tests need Chromium, see [testing](../../docs/testing.md).

```sh
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_version_file.py tests/unit/test_version_transfer_state.py
uv run --no-sync python -m pytest -q tests/contract/test_version_transfer.py tests/integration/test_version_transfer.py
uv run --no-sync python -m pytest -q tests/browser/test_version_transfer.py
```

- **File** (US1): the same version twice, also by two editors, gives the same bytes. One
  changed prompt line changes one line. The first version and one without newer fields
  can be exported. No name from the record, secret, name of an address or secret, or name of a
  deployed model is in a file.
- **Format document**: the test takes example and commands from the document and runs
  them: the checksum fits, a hand change doesn't, and the same content from two
  environments compares as equal.
- **Import** (US2): live gives "nothing would change"; an older version gives the changes
  of its comparison with live; a check leaves store and audit untouched; a confirm
  replaces only the own draft; a cancelled question keeps it; a changed live, draft or
  result stores nothing; an approval ends, also with the same content.
- **Missing here** (US2, US4): voice, language, tool, action and server are named and left
  out. A foreign address or sign-in never reaches the draft, also if it is
  approved here for another server. Without known voices nothing counts as missing.
- **Origin** (US3): set, kept and dropped as in the [data model](data-model.md); "changed"
  after an edit, a part left out, a hand change and an **Update draft** that brings other
  content, but not after an undone edit, or with other values of the environment or another
  order.
- **Refused files** (US4): damaged, cut off, duplicate key, unknown field, wrong number or
  environment, too deep, a line with a line feed in it, not UTF-8, too large and newer. Input
  constraints that refer to another document are refused here and by every publish.
- **Access and audit**: no role, and a role that ends between check and confirm. Without
  the audit log there is no file; a draft and its record are stored together or not at all,
  and the record is delivered later.
- **Page**: one keyboard journey in both themes: export, import, question, draft, publish,
  origin; narrow window at the end.

**In `int` after the merge**: export live and import the file ("nothing would change").
Export an older version, import it and compare the list with **Compare revisions**.
