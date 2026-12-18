# Checking full validation diagnostics

For **after** renewed approval, #235 integration and implementation. Use the
[prepared environment](../../docs/development-setup.md) and existing approved feed,
Node and sandboxed browser. Run from the repository root, apart from editor-host suites.
Use `--no-sync` for the outer tools command on a prepared mirror workstation.

```text
uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_verify_docs.py code/tools/tests/test_static_checks.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

1. Use the fixtures to compare identical inputs with the setting absent, empty, invalid
   and enabled, including obsolete pilot state. Expect identical full results, order,
   counts, isolation and deadlines. Only enabled diagnostics add [events](contracts/validation.md).
2. For one ordinary local full verification with diagnostics, set
   `$env:MERMAID_DIAGNOSTICS='1'` in PowerShell or `export MERMAID_DIAGNOSTICS=1` in
   Bash before the last command. Check four run observations and four per fence,
   including explicit gaps if readiness is unobserved. Remove the setting with
   `Remove-Item Env:MERMAID_DIAGNOSTICS` or `unset MERMAID_DIAGNOSTICS`.
3. Use disposable negative fixtures, not edits to maintained documents. Check failures,
   cleanup, redaction and absence of a success summary. Correct the indicated input
   or restore the normal prepared environment; do not skip checks or switch renderer.
4. Compare the net diff with integrated `main`: neither workflow, dependency audit
   nor renderer packages may differ. Inspect normal required CI, not a dispatch.
   Windows remains [separate](../../docs/testing.md#windows-validation). Record actual
   evidence by revision, including any unobserved platform; do not claim qualification.
