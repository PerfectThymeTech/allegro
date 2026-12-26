# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root. Use synthetic content and fake media only.
Reuse the behavior and accessibility cases in the
[#132 check matrix](../132-test-lab-conversation/quickstart.md#test-lab-fixture-verification)
against the product page, without the historical fixture opt-in or its package
expectations. The recording-availability exception is documented in [FR-003](spec.md#functional-requirements).

1. `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick`
   passes, and so does the same command with `check`.
2. The same command with `test` passes, including `tests/browser/test_test_lab.py`
   against the product page and `tests/browser/test_test_page.py` unchanged.
3. Open `/test` in the v2 test host in dark and light, at 1440 px and 1180 px,
   and compare it with the images in #346. Save one screenshot per theme. Expected
   differences are the parts that later issues add: the other header buttons,
   agent names, turn details and the contents of both tabs.
4. Before merge, prove that the page is off. On the base, on this branch and
   after a trial revert:
   - no environment file, Terraform default or image selects v2;
   - with no selection, `/test` is today's test page;
   - an invalid selection stops the start;
   - compare the built management wheels, image inputs, routes and compiled
     assets. The candidate wheel contains the Lab code, but only its matched
     Console v2 export shows the Lab. The default and restored `/test` stay legacy.

   Also show that `management_app/api/`, `code/infra/` and the shared test
   console files have no changes. Record the revisions and results in the ledger.
