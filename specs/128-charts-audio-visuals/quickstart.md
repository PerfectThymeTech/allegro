# Verify the fixture gallery

After implementation, use the [prepared environments](../../docs/development-setup.md#locked-python-preparation)
and approved feeds. From the repository root run the existing tiers serially.
The runner isolates management; do not start pytest or Reflex in the tracked app.

```bash
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

Quick covers calculation, failure and fixture isolation cases. Frontend prepares
the export and Chromium. Full tests exercise the existing owned browser host.
Check repository policy, lint and types with the normal required checks.

For manual verification follow the [display gallery](../../docs/testing.md#display-gallery)
sign-in and open `/gallery` on the fixture origin, never a product screen.

1. Locate the new section. With the 24-point fixture, match header keys to
   voice below text and read **101 at 16:00** on the chart. Tab to **Show
   data**, toggle by keyboard, inspect all times, both counts and totals,
   then close it. Check the accessible name and header associations.
2. Verify flat and changing trends, routing shares, equality and over-target
   text. Compare the indented overlapping step and 850 ms elapsed time with
   the three consecutive phases totalling 1.6 s. Read zero coverage and
   diagonal/off-diagonal agreement without colour.
3. Check compact and 66-bar examples, duration and activity names. With
   reduced motion, verify static bars and fully visible dots. Do not record peaks.
4. Switch themes and resize repeatedly down to 320 CSS px and back. Check
   the final plot fits, text does not clip, tables scroll locally, focus
   remains visible and disclosure state survives without reload or refetch.
   Measure painted contrast per [the contract](contracts/visuals.md).
5. Check the same facts with a screen reader. Record browser, assistive
   technology, revision and results separately from automated assertions.
   No screenshot matrix, live media or timing baseline is required.
