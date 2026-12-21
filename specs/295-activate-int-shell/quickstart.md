# Synthetic validation after intent approval

From the repository root use [prepared environments](../../docs/development-setup.md),
Chromium, mocked Terraform providers and Linux Docker. Use only synthetic fixtures.
Do not edit environment files, run live checks or start Reflex in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_application_settings_contract.py code/tools/tests/test_validate_environment.py code/tools/tests/test_check_environment.py
uv run --project code/tools --no-sync python code/tools/scripts/validate_environment.py
uv run --project code/tools --no-sync python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/test_images.py
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick and tooling checks: compare [release states](data-model.md), fixed
  failures, fingerprints, management-only projection and deployed drift.
  Existing environment files must stay unselected.
- Full suite: verify five routes, all aliases, sign-in returns, role denial,
  Profile, expiry, sign-out, keyboard focus and both themes at 360 px and
  around 768/1180 px. Check display privacy in login, HTML, URLs and events.
- Image smoke: exercise the same image legacy → v2 → legacy using isolated
  containers and synthetic dependencies. Check positive active responses
  alongside direct inactive asset and page requests, including compressed
  variants and signed-in sessions. Compare returned content, not just status.
  A damaged or mismatched candidate must fail while the baseline still works.

See [testing](../../docs/testing.md) and [release handoff](contracts/release.md#handoff).
Missing required proof blocks merge. No synthetic result counts as live evidence.
