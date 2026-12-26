# Decisions

- **Move the files, don't rebuild.** The page already runs on the product's
  state and `LiveAudio`. Only imports, module descriptions and the types of
  four return values change, because product code is type-checked and tests are
  not. Rejected: rebuilding the page, or importing it from the tests.
- **Choose the page in `_test`.** Overview and Agent Studio switch on
  `registry.v2` the same way. Rejected: a separate setting for this page,
  which would add a second switch to review and keep in step.
- **Remove the `test_lab` switch from the test host.** It existed to swap the
  page in. With v2 showing the page, keeping it would let a test pass on
  something the product doesn't do.
- **Is recording available?** `GET /v1/console/recording-availability` checks
  the tester role only, and `tests/contract/test_browser_tests.py` and
  `test_status_api.py` pin that. The test host added a stricter check, so
  `test_lab_denies_tester_only_including_availability` proves the test host,
  not the product. The answer is one yes or no; it gives no page, permit,
  session or content, and no checked-in environment has recording set up. The
  plan keeps the product's rule and corrects that test
  ([Q4](spec.md#clarifications)). Rejected here: tightening the endpoint, which
  also changes today's console. #299 [asks for that](https://github.com/PerfectThymeTech/allegro/issues/299#issuecomment-7907602708)
  separately before activation.
- **Tests that expect the old page in v2** are updated, not removed. They
  still prove the menu, roles, bookmark and leaving notice.
- **Overlap.** [#320](https://github.com/PerfectThymeTech/allegro/pull/320)
  changes the neighboring `_channels` function, `test_frame.py` and the same
  guide. Whichever merges second resolves a small text conflict.
