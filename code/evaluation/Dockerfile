FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv export --locked --offline --no-dev --no-emit-project --quiet --no-emit-package azure-cosmos --no-emit-package azure-storage-blob -o requirements.txt
RUN uv venv
RUN --mount=type=secret,id=uv_index,env=UV_DEFAULT_INDEX uv pip sync --require-hashes --only-binary :all: requirements.txt

FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS synthetic
# The pinned base still ships krb5-libs 1.22.1-r0 (HIGH CVEs); drop once the base is rebuilt.
RUN apk add --no-cache --upgrade 'krb5-libs>=1.22.3-r0'
# The pinned base still ships sqlite-libs 3.53.4-r0 (CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, HIGH).
# Remove the sqlite-libs upgrade only after verifying that a newly pinned base already
# contains sqlite-libs 3.54.1-r0 or later.
RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'
# The pinned base still ships busybox 1.37.0-r31 (CVE-2026-140044, HIGH); drop once the base is rebuilt.
RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32'
# The base pip vendors urllib3 and msgpack with HIGH CVEs; the image never uses pip.
RUN python -m pip uninstall --yes pip
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY src/evaluation/ ./evaluation/
COPY tests/evaluation/v1.json ./tests/evaluation/v1.json
USER 10001:10001
# Packaging only: starting this image must not run the evaluation.
CMD ["/bin/true"]
