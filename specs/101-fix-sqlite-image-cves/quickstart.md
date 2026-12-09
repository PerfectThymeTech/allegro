# Quickstart: verify the sqlite-libs image audit fix

Run from the repository root.

## 1. Regression test (no Docker needed)

```bash
uv run --project code/tools --locked pytest code/tools/tests/test_static_checks.py -k sqlite_libs -q
```

Expected: 3 passed. Remove the `sqlite-libs` line from any one scanned stage and rerun: exactly that
case fails.

## 2. Full tool checks

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

Expected: both pass.

## 3. Image audit (needs Docker and network access)

```bash
uv run --project code/tools --locked python code/tools/scripts/audit_dependencies.py --images
```

Expected: exit code 0, with no HIGH or CRITICAL image finding. The audit builds the runtime image, the
management image and the management `build` target and scans each with Trivy 0.76.2.

A quicker spot check of one image:

```bash
docker build -t caller-backend:check code/backend
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb \
  image --image-src docker --scanners vuln --severity HIGH,CRITICAL --exit-code 1 caller-backend:check
```

Expected: exit code 0; `docker run --rm caller-backend:check apk info -v sqlite-libs` prints
`sqlite-libs-3.54.1-r0` or later.

## 4. CI

On the pull request, Foundation CI's **Linux image health and browser smoke** and **Project checks** pass.
