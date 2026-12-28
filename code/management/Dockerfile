FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM node:24.22.3-alpine3.24@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS node
FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS prepared
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=node /usr/local/bin/node /usr/local/bin/node
# Reflex uses this Bun instead of downloading its own without a retry.
COPY --from=oven/bun:1.4.4-alpine@sha256:4cf82f5686b196504fe119db3fcd9185b191f82ece82c40680e597228ec6070a /usr/local/bin/bun /usr/local/bin/bun
RUN apk add --no-cache bash 'curl>=8.23.0-r0' 'libcurl>=8.23.0-r0' libstdc++ libatomic
RUN apk add --no-cache --upgrade 'krb5-libs>=1.22.3-r0'
# The pinned base still ships sqlite-libs 3.53.4-r0 (CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, HIGH).
# Remove the sqlite-libs upgrade only after verifying that a newly pinned base already
# contains sqlite-libs 3.54.1-r0 or later.
RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'
RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32'
# The base pip vendors urllib3 2.7.0 and msgpack 1.1.2 (HIGH CVEs); uv builds without it.
RUN python -m pip uninstall --yes pip
ARG PUBLIC_API_URL=http://caller-api-origin.invalid
ENV UV_DEFAULT_INDEX=https://pypi.org/simple \
    NPM_CONFIG_REGISTRY=https://registry.npmjs.org/ \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    API_URL=${PUBLIC_API_URL}
WORKDIR /app
COPY pyproject.toml uv.lock .python-version rxconfig.py .npmrc bunfig.toml ./
COPY management_app ./management_app
COPY reflex.lock ./reflex.lock
COPY assets ./assets
RUN uv sync --locked --no-dev --no-editable
RUN uv run --locked --no-dev reflex init --no-agents

FROM prepared AS preview
RUN CALLER_FRONTEND_EXPORT=v2 uv run --locked --no-dev reflex export --frontend-only --no-zip
RUN .venv/bin/python -c "from management_app.start import package_frontend; from management_app.page_registry import V2; package_frontend(V2)"

FROM prepared AS drafts
RUN CALLER_FRONTEND_EXPORT=v2-drafts uv run --locked --no-dev reflex export --frontend-only --no-zip
RUN .venv/bin/python -c "from management_app.start import package_frontend; from management_app.page_registry import V2; package_frontend(V2, drafts=True)"

FROM prepared AS build
RUN CALLER_FRONTEND_EXPORT=1 uv run --locked --no-dev reflex export --frontend-only --no-zip
RUN .venv/bin/python -c "from management_app.start import package_frontend; from management_app.page_registry import LEGACY; package_frontend(LEGACY)"
COPY --from=preview /app/frontends /app/frontends
COPY --from=drafts /app/frontends /app/frontends
RUN printf '%s' "$PUBLIC_API_URL" > /app/baked-api-url

FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd
ARG PUBLIC_API_URL=http://caller-api-origin.invalid
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CALLER_MODE=local \
    API_URL=${PUBLIC_API_URL} \
    REFLEX_ENV_MODE=prod \
    __REFLEX_SKIP_COMPILE=true \
    __REFLEX_MOUNT_FRONTEND_COMPILED_APP=true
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
COPY --from=build --chown=10001:10001 /app/management_app /app/management_app
COPY --from=build --chown=10001:10001 /app/rxconfig.py /app/rxconfig.py
COPY --from=build --chown=10001:10001 /app/baked-api-url /app/baked-api-url
COPY --from=build --chown=10001:10001 /app/assets /app/assets
COPY --from=build /app/frontends /app/frontends
# Offline checks import the app before startup. Only the working copy is writable.
RUN mkdir -p /app/.web/build/client && chown -R 10001:10001 /app/.web
COPY --from=build --chown=10001:10001 /app/.web/routes.json /app/.web/reflex.json /app/.web/
USER 10001:10001
EXPOSE 3000
CMD ["/app/.venv/bin/python", "-m", "management_app.start"]
