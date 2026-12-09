FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_DEFAULT_INDEX=https://pypi.org/simple \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CALLER_MODE=local \
    OPENAI_AGENTS_DISABLE_TRACING=1
# The pinned base still ships krb5-libs 1.22.1-r0 (HIGH CVEs); drop once the base is rebuilt.
RUN apk add --no-cache --upgrade 'krb5-libs>=1.22.3-r0'
# The pinned base still ships sqlite-libs 3.53.4-r0 (CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, HIGH).
# Remove the sqlite-libs upgrade only after verifying that a newly pinned base already
# contains sqlite-libs 3.54.1-r0 or later.
RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'
# The pinned base still ships busybox 1.37.0-r31 (CVE-2026-140044, HIGH); drop once the base is rebuilt.
RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32'
# The base pip vendors urllib3 2.7.0 and msgpack 1.1.2 (HIGH CVEs); the image never uses pip.
RUN python -m pip uninstall --yes pip
RUN addgroup -S -g 10001 caller && adduser -S -u 10001 -G caller -h /home/caller caller
WORKDIR /app
COPY --from=build --chown=10001:10001 /app/.venv /app/.venv
USER 10001:10001
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "caller_runtime.entrypoint:create_app_from_environment", "--factory", "--host", "0.0.0.0", "--port", "8000", "--loop", "asyncio", "--ws-max-size", "65536", "--forwarded-allow-ips", "*"]
