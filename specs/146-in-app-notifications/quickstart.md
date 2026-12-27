# Validation — #146

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium, see
[testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_notifications.py tests/unit/test_notifications_state.py tests/unit/test_releases_state.py tests/unit/test_session_profile.py tests/unit/test_live_settings.py tests/unit/test_azure_clients.py tests/unit/test_frame_components.py tests/unit/test_observability.py
uv run --no-sync python -m pytest -q tests/contract/test_notifications.py tests/contract/test_entrypoint.py tests/contract/test_drafts.py tests/integration/test_configuration_publication.py tests/integration/test_live_composition.py tests/integration/test_management_composition.py
uv run --no-sync python -m pytest -q tests/browser/test_notifications.py tests/browser/test_releases.py tests/browser/test_shell.py
```

`ci.py check` also runs the Terraform tests and the settings contract tests.

- [Requests](contracts/notifications.md): two people, both roles, a role lost in
  between, IDs of others, 101 events, an event older than 30 days, and a request
  without sign-in, role, origin or CSRF token.
- Two tabs mark different rows at the same time: both stay read.
- Sending: twice, at the same time, with a store that fails and one that hangs. The
  publish answers at once and as before; the log has no name, revision or ID.
- Who sends: publishes in the browser, with an access token (without a name) and of
  a draft do; the default prompts script doesn't.
- Selected revision: on the first page, on a later one, replaced since, unknown.
- Off: absent setting, older console and Terraform without the value give no bell,
  route, event, container, access or setting, and the same fingerprint.
- Page: one keyboard journey in both themes, at 320 px too: hear the number, open the
  panel, open a row, mark the rest as read. Browser tests wait for what the page
  shows, never for a time.
