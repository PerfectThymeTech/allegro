# Validation — #168

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic fixtures only. Browser tests need Chromium, as
[testing](../../docs/testing.md) describes.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit
uv run --no-sync python -m pytest -q tests/browser/test_preferences.py
uv run --no-sync python -m pytest -q tests/browser
```

`tests/browser/test_preferences.py` covers:

- Storage: a reload keeps all three choices, a damaged entry falls back alone, and with
  refused or full storage the page opens and a choice works until the reload; with full
  storage the saved choices still apply.
- First paint: the choices are on the `html` element before the page's own code runs.
- Theme: Match system follows a change of the system, and the top-bar button and the
  menu agree.
- Zones: summer and winter time, and a zone that is half an hour off.
- Unsaved work: a change of zone and density keeps typed text.
- Privacy: no request or socket message contains the chosen zone.
- One keyboard journey through the three choices, in both themes, from a narrow window.
- Compact: a long table shows more rows at the same width, and at 320 px no v2 page
  overlaps or has a target below 24 px.

One unit test searches the source for v2 times that bypass the shared component. The
existing tests of the legacy shell stay unchanged and pass.

Look at the menu, the Overview and Conversations in both themes and densities next to
the issue's images.
