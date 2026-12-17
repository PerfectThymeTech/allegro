# Research: int copy workstation failures

## Which environment runs the copy? (FR-001, FR-002)

**Decision:** Follow [Public and Local Feeds](../../docs/development-setup.md#public-and-local-feeds) and
[Locked Python Preparation](../../docs/development-setup.md#locked-python-preparation). Outside CI a valid,
ignored `code/.local/feeds.toml` selects local preparation. Explicit environment values override file values;
`UV_DEFAULT_INDEX` alone does **not** select this path. Prepare after checkout or lock changes, before login.

**Evidence:** [ci.py](../../code/tools/scripts/ci.py) `local_feed_settings`, `environment`, `run` and
`prepare_local` separate public lock identity (`uv export --locked`) from mirror installation
(`uv pip sync --require-hashes`). `prepare` also prepares the applications and invokes
[Terraform preparation](../../code/tools/scripts/verify_terraform.py). A fresh Terraform download supports
x86-64 Windows and Linux (including Linux under WSL), not native macOS. Document that prerequisite and
stop on any preparation failure. The macOS Docker steps do not imply a new bootstrap platform.

**Rejected:** A plain project sync with a mirror reproduces #113. A one-off `--with` duplicates a version
without the lock's checks. `--no-sync` alone cannot establish that the environment is current.

## What survives a Docker configuration switch? (FR-003, FR-004, FR-006)

**Decision:** Build an allowlisted temporary client configuration, not a copy of the home directory.
Capture the effective context and endpoint before switching. Keep existing endpoint/TLS overrides intact,
reference the original named context store and expose trusted user plugin directories through
`cliPluginsExtraDirs`. Confirm the same context and endpoint afterwards; stop on mismatch.

**Evidence:** Docker uses the [configuration directory](https://github.com/docker/cli/blob/v28.0.4/cli/config/config.go)
for the context store. [Context resolution](https://github.com/docker/cli/blob/v28.0.4/cli/command/cli.go)
and [plugin discovery](https://github.com/docker/cli/blob/v28.0.4/cli-plugins/manager/manager.go)
are separate. A context name cannot restore missing metadata, and system plugin discovery alone
misses per-user installations. A temporary client directory does not clear the daemon's layer cache.

**Rejected:** Copying all settings risks copying registry secrets and context keys. Replacing a named
context with just `DOCKER_HOST` can lose TLS and context identity. Do not change the user's selected context.

## Why not just leave the anonymous directory empty? (FR-003, FR-006)

**Decision:** Use separate fresh directories for signed and anonymous commands. For anonymous pulls and
Linux/WSL memory-only login, set `credHelpers` to `{"ghcr.io":""}` with no `credsStore` or initial
auth entries. For Windows/macOS login explicitly select the available OS helper instead. Exclude inherited
auth overrides in both cases. Require readable, validated configuration before invoking Docker.

**Evidence:** In Docker CLI v28.0.4, `LoadDefaultConfigFile` can detect a native store when
[`ContainsAuth`](https://github.com/docker/cli/blob/v28.0.4/cli/config/configfile/file.go) is false.
A nonempty helper map suppresses detection; `GetCredentialsStore` uses the file store for the empty
helper suffix. The new file store has no GHCR entry until login. Treat this as version-sensitive behavior,
not a guarantee about unknown clients. [Logout](https://github.com/docker/cli/blob/v28.0.4/cli/command/registry/logout.go)
can warn even on a zero exit. Check removal without displaying secrets.

**Rejected:** Empty `auths` alone still permits helper discovery. Reusing the signed directory after
logout cannot independently establish anonymous access. A manifest request alone does not pull layers.

## Which failure is local? (FR-005, FR-008)

**Decision:** Probe once through the existing injected subprocess runner before the first inspection.
Only probe failure maps to `buildx_unavailable`. Keep the existing two-image preflight and verifier.

**Evidence:** [The copier](../../code/tools/scripts/copy_int_images.py) currently goes straight to
`imagetools inspect`. [Its tests](../../code/tools/tests/test_copy_int_images.py) inject both Docker
and HTTP, so absence, command order and zero registry activity can be checked offline.

**Rejected:** Parsing localized stderr or reclassifying all inspection failures would conflate registry
errors with a missing plugin. Checking only the runbook would leave direct callers without a diagnosis.
