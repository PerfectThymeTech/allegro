# Foundation Containers

Both images have been built and exercised on Docker Desktop 29.9.2's Linux x86-64 engine.
Actual offline startup, published health/readiness, non-root execution, responsive Chromium
shell/event connection and owned-container cleanup pass. This is Linux-container evidence
on Windows, not a native Ubuntu or remote CI result.

Docker Desktop 29.9.2 is now available with a Linux x86-64 engine. The original runtime
candidate built, but its actual image scan identified high-severity `CVE-2026-85091` in
Debian zlib with no listed Debian fix. Both services then moved to the same Python release
on digest-pinned Alpine (3.12.15 on Alpine 3.23 at that time). Those runtime images and the
management build stage passed Docker Scout 1.27.0 with no detected vulnerabilities; no findings
were suppressed.

Both Dockerfiles resolve Python 3.15.2 on Alpine 3.24 and uv 0.13.10 from official digest-pinned
images. Management also uses digest-pinned Node 24.22.3 and Bun 1.4.4 during build; without that Bun,
Reflex downloads its own and one failed request stops the build. Digests were resolved from
official registries on 2026-11-30 (Bun on 2026-12-25). Python dependencies use independent locks and the approved
Python feed; frontend packages use the approved npm feed with normal certificate validation.

Initial Bookworm candidates were rejected after editor image diagnostics reported nine high
vulnerabilities in Python and twelve in Node. Trixie still had the unfixed zlib issue.
The final images use Alpine, and only the Node executable is copied from its source image.
Bundled npm packages flagged in the Node source image are absent from the actual builder;
the complete builder, including installed frontend dependencies, was scanned separately.

Build-stage scanning identified `CVE-2026-112942` in Vite 8.3.2 and `CVE-2008-0888` in
standalone unzip. A frontend lock override then selected Vite 8.3.3. Reflex 0.11.0 pins Vite
8.3.4 itself, so feature 008 removed the override; BusyBox's existing unzip applet replaces the
unnecessary standalone package.
The pinned Python base still ships `krb5-libs` 1.22.1-r0, `sqlite-libs` 3.53.4-r0 and BusyBox 1.37.0-r31
with HIGH CVEs, so every scanned Python stage upgrades `krb5-libs`, `sqlite-libs` (to 3.54.1-r0), `busybox`,
`busybox-binsh` and `ssl_client` from the Alpine repository and removes the unused base `pip`. Drop the
other upgrades once a rebuilt base digest is pinned. Remove the `sqlite-libs` upgrade only after verifying
that a newly pinned base already contains `sqlite-libs` 3.54.1-r0 or later.
Advisory data can change, so rerun the security gate rather than treating this result as permanent.

Build contexts are each service directory. Host environments, generated frontend output,
credentials, private keys, local test artifacts and Terraform state are excluded. Build stages
prepare non-editable runtime dependencies. Management builds the actual Reflex frontend,
using an absolute browser-visible API URL. Runtime stages omit uv, Node,
Bun and startup package-install commands, and run as UID/GID 10001.

Runtime listens internally on port 8000. Management's candidate entry point is the locked
Granian ASGI server on port 3000, with Reflex compilation skipped and compiled frontend
mounting enabled. This avoids the Reflex production CLI's rebuild path. One management
worker preserves the foundation's memory state; this is not a production scale-out design.

The image build argument `PUBLIC_API_URL` defaults to the placeholder
`http://caller-api-origin.invalid`, which the export bakes into the frontend. At start the image runs
`python -m management_app.start`, which rewrites the placeholder (and its socket form) to `API_URL`, or to
`CALLER_PUBLIC_ORIGIN` when `API_URL` is unset or still the placeholder (the image sets it to the placeholder),
and then starts the server; one image therefore serves any
environment (FR-047). Only a plain `http(s)://host[:port]` origin is accepted; anything else stops the start with
exit code 2. Relative URLs fail the pinned framework's prerender step.

The management image contains three label-free Reflex exports. Separate stages start from the same
initialized workspace and register all pages through a build-only stub (`CALLER_FRONTEND_EXPORT=1`
for legacy, `v2` for Console v2, `v2-drafts` for Console v2 with
[drafts](configuration-guide.md#draft-storage)). The build checks each generated route list against its registry
and stores the outputs and SHA-256 file inventories under `/app/frontends`, outside the web root.
The `build` target includes all exports for the image audit.

Startup ignores the build switch and pins `REFLEX_WEB_WORKDIR` to `/app/.web`.
It verifies the legacy export by default, `v2` when that look is selected, or `v2-drafts` when
`CALLER_DRAFT_STORAGE` is also set. The legacy look ignores that setting. It then replaces the writable
`.web` tree rather than overlaying files, then rewrites the client origins and gzip copies. Only
`.web/build/client` is mounted. A missing or mismatched export stops startup with
`frontend_export_invalid` (exit 2); restore the previous reviewed image and settings together.
The pre-start legacy metadata remains available for offline checks. Packaging v2 or its drafts does not activate them.

Every exported page carries a hash of the states that it was built with, and the server compares it
with its own when the page connects. If they differ, Reflex shows "A new version of this app is
available", which is right only after an update. So the export and the running console must register
the same states: `export_app` loads the modules of the live console, and each request uses the
registrations of the app that serves it, not those of the app that the module builds on import. The
test of the released image connects with the hash of each export.

```text
uv run --project code/tools --locked python code/tools/scripts/test_images.py
```

The harness builds actual images, verifies startup with `--network none`, then creates
loopback-published containers with all capabilities dropped and no-new-privileges. It checks
instance headers, the accepted schema, one-second health and the real browser shell at
360/768/1440 widths. A `finally` block removes only owned container IDs and temporary tags.
Docker output is decoded explicitly as UTF-8 for native Windows compatibility.

Actual runtime probing established that the pinned framework names its precompiled flags
`__REFLEX_SKIP_COMPILE` and `__REFLEX_MOUNT_FRONTEND_COMPILED_APP`; the unprefixed names
are ignored. Management uses an absolute `PUBLIC_API_URL` at build time because relative
framework endpoint URLs fail prerendering. Vite is overridden to 8.3.3 for
`CVE-2026-112942`; the vulnerable standalone unzip package is unnecessary because the
base supplies BusyBox's unzip applet. Rebuild and scan the real builder and runtime after
dependency changes rather than inferring safety from a base tag alone.

Run only on a Docker-capable host with Linux containers:

```text
docker build --tag caller-runtime:local code/backend
docker build --tag caller-management:local code/management
docker run --rm --env CALLER_MODE=local --publish 127.0.0.1:8000:8000 caller-runtime:local
docker run --rm --env CALLER_MODE=local --publish 127.0.0.1:3000:3000 caller-management:local
```

Use separate terminals for the two foreground runs. Require actual health/readiness checks,
the real browser shell and event connection, non-root execution, no startup downloads, and
guaranteed cleanup before accepting either image. Do not publish images or provision Azure
resources as part of this credential-free foundation.

## Published images

The two images are published by the `images` workflow to GitHub's container registry as
`ghcr.io/perfectthymetech/allegro/runtime` and `ghcr.io/perfectthymetech/allegro/management`, with the immutable tags
`sha-<40 hex>` and `v<semver>`. They are scanned for secrets and HIGH or CRITICAL vulnerabilities before
publishing and are pulled without a credential. Nothing environment-specific is built into an image; a deployed
app receives its settings at start (see [Application live mode](runbooks/application-live-mode.md)). Publishing
rules are in [Image publishing](runbooks/image-publishing.md). The images moved from the former path under the
`marvinbuss` account when the repository moved to the `PerfectThymeTech` organization: the workflow token can only
write packages its own organization owns. The images stay public and their tags immutable.
