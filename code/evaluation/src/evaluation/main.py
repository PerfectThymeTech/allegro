"""Internal HTTP host and independent, single-pass retention job."""

import asyncio
import json
import logging
import os
import re
import sys
from contextlib import AsyncExitStack
from uuid import UUID

import uvicorn
from azure.cosmos.aio import CosmosClient
from azure.identity.aio import ManagedIdentityCredential
from azure.storage.blob.aio import ContainerClient
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import FastAPI
from pydantic import TypeAdapter

from evaluation.api import create_app, utc_now
from evaluation.audit import CosmosAudit
from evaluation.datasets import Catalogue
from evaluation.media import AzureBlob
from evaluation.observability import LOGGER, Telemetry
from evaluation.retention import purge
from evaluation.settings import Settings
from evaluation.store import CosmosDocuments, Store


def setting(name: str, pattern: str = r"[\w.-]+") -> str:
    value = os.environ["EVALUATION_" + name]
    if not re.fullmatch(pattern, value, re.ASCII):
        raise ValueError("invalid_setting")
    return value


def trust() -> Settings:
    keys = {}
    for kid, pem in (
        TypeAdapter(dict[str, str])
        .validate_json(os.environ["EVALUATION_VERIFICATION_KEYS"])
        .items()
    ):
        key = load_pem_public_key(pem.encode())
        if not isinstance(key, RSAPublicKey):
            raise ValueError("invalid_key")
        keys[kid] = key
    return Settings(
        setting("ENVIRONMENT"),
        setting("TENANT"),
        setting("ISSUER", r"https://[\w.-]+"),
        setting("AUDIENCE", r"https://[\w.-]+"),
        setting("TESTER_ROLE"),
        keys,
    )


def catalogue() -> Catalogue:
    raw = json.loads(os.environ["EVALUATION_CATALOGUE"])
    if not isinstance(raw["version"], str) or not raw["version"]:
        raise ValueError("invalid_catalogue")
    codes = TypeAdapter(list[str])
    return Catalogue(
        raw["version"],
        frozenset(codes.validate_python(raw["scenarios"])),
        frozenset(
            (kind, code)
            for kind, field in (("agent", "agents"), ("community", "communities"))
            for code in codes.validate_python(raw[field])
        ),
    )


async def serve(app: FastAPI) -> None:
    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=8000,
        access_log=False,
        log_config=None,
        ws="none",
        proxy_headers=False,
        lifespan="on",
        limit_concurrency=16,
        timeout_graceful_shutdown=30,
    )
    server = uvicorn.Server(config)
    await server.serve()
    if not server.started:
        raise RuntimeError("startup_failed")


async def run(mode: str) -> int:
    monitor = Telemetry("unconfigured")
    try:
        if mode not in {"api", "purge"}:
            raise ValueError("invalid_command")
        settings = trust()
        monitor = Telemetry(settings.environment)
        approved = catalogue() if mode == "api" else None
        endpoint = setting("COSMOS_ENDPOINT", r"https://[a-z0-9-]+\.documents\.azure\.com(:443)?/?")
        storage = setting("BLOB_ENDPOINT", r"https://[a-z0-9]+\.blob\.core\.windows\.net/?")
        database = setting("DATABASE")
        async with AsyncExitStack() as stack:
            credential = ManagedIdentityCredential(
                client_id=str(UUID(os.environ["AZURE_CLIENT_ID"]))
            )
            stack.push_async_callback(credential.close)
            cosmos = await stack.enter_async_context(
                CosmosClient(
                    endpoint,
                    credential=credential,
                    retry_total=2,
                    connection_timeout=5,
                    read_timeout=10,
                )
            )
            container = ContainerClient(
                storage,
                "evaluation",
                credential=credential,
                retry_total=2,
                connection_timeout=5,
                read_timeout=10,
            )
            stack.push_async_callback(container.close)
            db = cosmos.get_database_client(database)
            control = CosmosDocuments(
                db.get_container_client("evaluation-control"), "organizationId"
            )
            records = CosmosDocuments(db.get_container_client("evaluation-records"), "bucket")
            audit = CosmosAudit(db.get_container_client("evaluation-audit"))
            blob = AzureBlob(container)
            if mode == "purge":
                store = Store(settings, control, records, audit, utc_now, monitor, blob=blob)
                await purge(store, scheduled=True)
                return 0

            async def documents_ready() -> bool:
                await asyncio.gather(control.container.read(), records.container.read())
                return True

            async def audit_ready() -> bool:
                await audit.container.read()
                return True

            async def blob_ready() -> bool:
                await container.get_container_properties()
                return True

            await serve(
                create_app(
                    settings,
                    control,
                    records,
                    audit,
                    blob=blob,
                    catalogue=approved,
                    telemetry=monitor,
                    probes={"store": documents_ready, "audit": audit_ready, "blob": blob_ready},
                )
            )
            return 0
    except Exception:
        monitor.event("purge.failure" if mode == "purge" else "startup", "failure")
        return 1


if __name__ == "__main__":
    logging.basicConfig(handlers=[logging.NullHandler()], force=True)
    LOGGER.addHandler(logging.StreamHandler(sys.stdout))
    LOGGER.setLevel(logging.INFO)
    sys.exit(asyncio.run(run(sys.argv[1] if len(sys.argv) == 2 else "")))
