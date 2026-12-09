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

## 3. Image scan of all three scanned images (needs Docker and network access)

Build the images the way `audit_images()` in `code/tools/scripts/audit_dependencies.py` does and scan
each with the CI scanner and threshold:

```bash
docker build -t caller-backend:check code/backend
docker build -t caller-management:check code/management
docker build --target build -t caller-management-build:check code/management
for image in caller-backend:check caller-management:check caller-management-build:check; do
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
    aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb \
    image --image-src docker --scanners vuln --severity HIGH,CRITICAL --exit-code 1 "$image"
  docker run --rm --entrypoint apk "$image" info -v sqlite-libs
done
```

Expected: every scan exits 0, and each image prints `sqlite-libs-3.54.1-r0` or later.

The full `uv run --project code/tools --locked python code/tools/scripts/audit_dependencies.py --images`
(which also reruns the Python and frontend audits) runs in CI.

## 4. CI

On the pull request, Foundation CI's **Linux image health and browser smoke** and **Project checks** pass.
