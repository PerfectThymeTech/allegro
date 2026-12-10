# Research: sqlite-libs image audit fix

## R1. What exactly fails?

- **Decision**: The Trivy 0.76.2 image scan in `audit_images()` fails on `sqlite-libs` 3.53.4-r0 only.
- **Evidence**:
  - Foundation CI run 48336231778, job "Linux image health and browser smoke": the dependency audits
    pass, then `docker run aquasec/trivy:0.76.2 ... --severity HIGH,CRITICAL --exit-code 1 ... caller-backend:audit-…`
    exits 1.
  - Local reproduction on 2026-12-09: the backend image built from `main` and scanned with the same
    Trivy image and flags reports exactly CVE-2026-119373, CVE-2026-119374 and CVE-2026-119379 on
    `sqlite-libs` 3.53.4-r0 (fixed 3.54.1-r0), and nothing else.
  - The raw base image also reports `krb5-libs`, BusyBox, `pip`-vendored `urllib3`/`msgpack` and
    `setuptools` findings; the existing Dockerfile upgrades and the `pip` removal already handle those in
    the built images, which is why the built backend image shows only `sqlite-libs`.
- **Alternatives considered**: none; this is diagnosis.

## R2. Is the fixed package available?

- **Decision**: Use `sqlite-libs>=3.54.1-r0` from Alpine v3.24 `main`.
- **Evidence**: `https://dl-cdn.alpinelinux.org/alpine/v3.24/main/x86_64/APKINDEX.tar.gz` lists
  `P:sqlite-libs` `V:3.54.1-r0` on 2026-12-09.
- **Alternatives considered**: a base digest bump (no rebuilt base; forbidden by FR-005), an exception
  (forbidden by FR-002), see `plan.md`.

## R3. How do earlier incidents solve this?

- **Decision**: Follow the `krb5-libs` and BusyBox pattern.
- **Evidence**: `.specify/bugs/gh-wofkflows-and-speech-session/fix.md` added
  `RUN apk add --no-cache --upgrade 'krb5-libs>=1.22.3-r0'` to every scanned Python Alpine stage and
  `test_python_alpine_stages_upgrade_patched_krb5_libs`; the BusyBox fix (`docs/security.md`, 2026-12-02)
  did the same with `test_python_alpine_stages_upgrade_patched_busybox`. Both tests use
  `apk_installs_by_stage()` with the stage indices `-1` (backend final), `2` (management build) and `-1`
  (management final), which are the stages `audit_images()` scans.
