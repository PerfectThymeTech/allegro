# Validate the controls after implementation

Run from the repository root with `uv` and the prerequisites in
`docs/development-setup.md`. Use the locked management environment and
prepared Chromium. The gallery is not part of a normal production build.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --directory code/management --locked python -m pytest tests/unit/test_controls.py tests/unit/test_theme.py tests/unit/test_theme_css.py
uv run --directory code/management --locked python -m pytest -m browser tests/browser/test_controls.py
```

The browser suite starts the owned `tests/editor_app.py` host, signs in
with a fixture identity and opens `/gallery` on the host's UI origin. To
inspect it manually, run the browser command with `--headed --tracing=off`
and `PWDEBUG=1` in a graphical session. Step to the gallery navigation
and pause before teardown. Do not point the tests at a deployed console.

Repeat in light and dark using the existing theme button:

1. Check all six families and labelled states, then the run setup, timeout
   and agent editor against US5. Verify that switching does not reset values.
   Confirm the three cards use shared tiles and design icons. In **Layout
   and data display**, check chips, Copy, Refresh, View metrics and the
   small Retry button in each area. Both sections share a single header
   and theme toggle. No gallery should appear in the product build.
2. Tab to the icon button. Verify its name and tooltip, Escape, hover and
   focus. Activate the sample busy action twice: expect one action, stable
   width, retained focus and “Working”. Disabled examples must not activate.
3. Type `é中😀` (9 bytes), append a line break (10), then paste the
   [boundary cases](data-model.md#byte-feedback-fr-014019). Compare with
   Python UTF-8 counts. Expect ≤100 ms from input to updated counter, no
   truncation, one announcement per overflow crossing and linked inline
   errors, including an owner rejection below the limit.
4. Follow the [keyboard contract](contracts/controls.md). Check Tab and
   reverse Tab, wrapped tabs, single pressed choice, popup cancel/commit,
   switch text, stepper focus and click/drag on the slider. Reset to 47 s
   before testing each directional key against the model.
5. With a screen reader check control names, roles and states, field and
   stepper updates. Listen for speech separately from T027's live-region
   checks. Focus must stay on the trigger in both cases:
   - **Before display:** activate **Complete two actions**. Only “Sample
     preferences saved.” should appear and be spoken, once. The earlier
     checks confirmation must not be queued for later.
   - **After display:** activate **Run checks again**, wait for the visible
     toast to be spoken, then activate **Save preferences** while it is still
     visible. Hear the replacement once. Repeat **Save preferences** with a new
     result carrying identical text: expect one announcement per display.
     Hover through replacement, wait past the old deadline, then leave:
     expect a full new 3.4 s without another announcement. The result stays
     visible elsewhere. **Simulate failure** must show an inline error, not
     a toast.
6. Check a narrow viewport, forced colours and reduced motion. Expect
   readable labels, target sizes, visible focus and selection, no movement
   under reduced motion, and passing text (4.5:1) and graphic (3:1) checks.
   Record browser and assistive technology results without field content.

Finish with the existing regression gates; no skipped or weakened suites:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```
