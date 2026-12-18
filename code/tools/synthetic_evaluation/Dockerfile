FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=secret,id=package_index,env=UV_DEFAULT_INDEX,required=true \
    uv export --frozen --no-dev --no-emit-project --prune fastapi --prune openai-agents \
    --prune openai --prune azure-identity --prune azure-cosmos --prune jsonschema \
    --prune opentelemetry-api --prune opentelemetry-sdk --prune aiohttp --prune pydantic-settings \
    --prune uvicorn --prune websockets -o requirements.txt && \
    uv pip install --no-build --require-hashes --target /app/runtime -r requirements.txt

FROM python:3.15.2-alpine3.24@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd
# Until the pinned base includes the fixes: krb5-libs 1.22.1 has HIGH CVEs;
# sqlite-libs fixes CVE-2026-119373/119374/119379; busybox, busybox-binsh and
# ssl_client need the same rebuild for CVE-2026-140044. Drop pip's unused vendored libraries.
RUN apk add --no-cache --upgrade 'krb5-libs>=1.22.3-r0' 'sqlite-libs>=3.54.1-r0' \
    'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32' && \
    python -m pip uninstall --yes pip
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/runtime
WORKDIR /app
COPY --from=build /app/runtime ./runtime
COPY tools/synthetic_protocol.py ./
COPY tools/synthetic_evaluation/worker.py tools/synthetic_evaluation/supervisor.py tools/synthetic_evaluation/fixture.json ./synthetic_evaluation/
ARG SOURCE_SHA
ARG FIXTURE_HASH
LABEL org.opencontainers.image.revision=$SOURCE_SHA allegro.fixture=$FIXTURE_HASH allegro.profile=smoke
USER 10001:10001
CMD ["python", "-m", "synthetic_evaluation.supervisor"]
