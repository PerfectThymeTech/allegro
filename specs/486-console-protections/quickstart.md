# Quickstart: Three protections of the console

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). No Azure access.

## Tests

```bash
cd code/management
uv run --locked pytest -q tests/integration/test_console_protections.py tests/integration/test_live_composition.py tests/contract/test_entrypoint.py
uv run --locked pytest -q tests/unit/test_formatted_text.py tests/unit/test_test_console.py tests/browser/test_test_console_formatting.py
uv run --locked pytest -q tests/unit/test_observability.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

| Expect | Proves |
| --- | --- |
| One test with a row for a page, an API answer, a static file, an error and a redirect: all have both headers. A response with its own policy keeps it | FR-001, FR-002, SC-001 |
| A reply with images in both consoles: links with the right text, no image element, no request to any address | FR-003, FR-004, FR-005, SC-002 |
| A browser error with line breaks, sent in both ways that Reflex has: one event each, none of the text in any logger | FR-006, SC-003 |
| The other tests of both consoles pass and expect the same as before | FR-007, SC-004 |

`code/tools/tests/test_management_image.py` checks the released image. It needs Docker and runs in CI.

## By hand

1. Start the console with the test host and send a message whose reply has `![Plan](https://example.com/plan.png)`.
2. The reply shows the link "Plan". The network view of the browser has no request to `example.com`.
3. Open the link with the keyboard. It opens in a new tab.
4. `curl -I` on any address of the console shows `content-security-policy: frame-ancestors 'none'` and
   `x-frame-options: DENY`.

## Undo

Revert the commits or deploy the previous image.
