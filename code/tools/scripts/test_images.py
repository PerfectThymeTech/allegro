"""Build and exercise real Linux images; never substitute native source servers.

The script builds the backend and management images, checks that each runs as the non-root user
with no build tools and works with the network disabled, starts both on free local ports with a
run-unique label, and verifies `/healthz` and `/readyz` against the OpenAPI contract, including
the `X-Caller-Instance` header so a response from someone else's container cannot pass. Before any
container starts, each built image is scanned with `scan_image`, the same pinned Trivy policy as the
image audit in `audit_dependencies.py`. The browser shell test then runs against the management
image. The evaluation application is exercised offline with an empty inventory.
Every container, image and scan cache it created is removed at the end, even when a step
fails, and a failed container removal fails the run.
"""

import json
import subprocess
import sys
import time
from collections.abc import Callable
from hashlib import sha256
from threading import Event
from uuid import uuid4

import httpx
import jsonschema
import psutil
from ci import environment
from smoke import ROOT, free_ports, stop

CONTRACT = json.loads((ROOT / "code/contracts/foundation.openapi.json").read_text())
SCANNER = (
    "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"
)


def docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        cwd=ROOT,
        env=environment(),
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
    )
    return result.stdout.strip()


def scan_arguments(image: str, cache: str) -> tuple[str, ...]:
    """The one image scan command shared by the smoke run and the image audit (FR-007)."""
    return (
        "run",
        "--rm",
        "--volume",
        "/var/run/docker.sock:/var/run/docker.sock",
        "--volume",
        f"{cache}:/root/.cache",
        SCANNER,
        "image",
        "--quiet",
        "--image-src",
        "docker",
        "--scanners",
        "vuln",
        "--severity",
        "HIGH,CRITICAL",
        "--exit-code",
        "1",
        "--timeout",
        "10m",
        "--format",
        "json",
        image,
    )


def scan_image(image: str, cache: str, run_docker: Callable[..., str]) -> None:
    """Scan one local image; require an Alpine OS result and fail on errors or any finding.

    A non-zero scanner exit raises from `run_docker`. The caller owns `cache` and removes it.
    """
    output = run_docker(*scan_arguments(image, cache))
    try:
        results = json.loads(output)["Results"]
        if not isinstance(results, list) or not results:
            raise ValueError("no_results")
        for entry in results:
            if (
                not isinstance(entry, dict)
                or not isinstance(entry.get("Target"), str)
                or not entry["Target"]
            ):
                raise ValueError("incomplete_result")
            vulnerabilities = entry.get("Vulnerabilities")
            if vulnerabilities is not None and not isinstance(vulnerabilities, list):
                raise ValueError("incomplete_vulnerabilities")
            if vulnerabilities:
                raise ValueError("vulnerable")
        if not any(
            entry.get("Class") == "os-pkgs" and entry.get("Type") == "alpine" for entry in results
        ):
            raise ValueError("no_alpine_os_result")
    except ValueError, KeyError, TypeError, AttributeError:
        raise RuntimeError("image_audit_incomplete_or_vulnerable") from None


def create(image: str, host_port: int, internal_port: int, instance: str) -> str:
    return docker(
        "create",
        "--label",
        f"caller-ai.test-run={instance}",
        "--publish",
        f"127.0.0.1:{host_port}:{internal_port}",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--env",
        "CALLER_MODE=local",
        "--env",
        f"CALLER_INSTANCE_ID={instance}",
        image,
    )


def cleanup(containers: list[str]) -> None:
    failures = []
    for container in reversed(containers):
        try:
            docker("rm", "--force", container)
        except subprocess.SubprocessError:
            failures.append(container)
    if failures:
        raise RuntimeError("owned_image_container_cleanup_failed")


def verify_response(response: httpx.Response, instance: str, service: str) -> None:
    response.raise_for_status()
    if response.headers.get("X-Caller-Instance") != instance:
        raise RuntimeError("image_response_from_unowned_container")
    schema = "Readiness" if response.request.url.path == "/readyz" else "Health"
    jsonschema.validate(
        response.json(),
        {"$ref": f"#/components/schemas/{schema}", "components": CONTRACT["components"]},
    )
    body = response.json()
    if body["service"] != service or body["mode"] != "local":
        raise RuntimeError("image_health_identity_invalid")
    if schema == "Readiness" and (
        body["status"] != "ready"
        or body["capabilities"]
        != {
            "live_calls": False,
            "management_configuration": False,
        }
    ):
        raise RuntimeError("image_readiness_contract_invalid")


def wait_ready(urls: dict[str, str], containers: list[str], instance: str) -> None:
    deadline = time.monotonic() + 120
    with httpx.Client(timeout=1, trust_env=False) as client:
        while time.monotonic() < deadline:
            for container in containers:
                if docker("inspect", "--format", "{{.State.Status}}", container) != "running":
                    raise RuntimeError("image_exited_before_ready")
            try:
                for service, url in urls.items():
                    verify_response(client.get(url + "/readyz"), instance, service)
                return
            except httpx.HTTPError:
                Event().wait(0.1)
    raise TimeoutError("image_readiness_deadline_exceeded")


def offline(image: str, service: str) -> None:
    source = """
import os, shutil
from fastapi.testclient import TestClient
assert os.getuid() == 10001
assert all(shutil.which(tool) is None for tool in ('uv', 'node', 'bun'))
"""
    source += (
        "from caller_runtime.main import app\nclient = TestClient(app)\n"
        if service == "caller-runtime"
        else "from management_app.management_app import app\nclient = TestClient(app())\n"
    )
    source += """
with client:
    assert client.get('/readyz').status_code == 200
    assert client.get('/healthz').status_code == 200
"""
    docker(
        "run",
        "--rm",
        "--network",
        "none",
        "--entrypoint",
        "/app/.venv/bin/python",
        image,
        "-c",
        source,
    )


def verify_evaluation(image: str) -> None:
    """Check the application package and run the API lifespan and independent purge offline."""
    config = json.loads(docker("image", "inspect", "--format", "{{json .Config}}", image))
    if (
        config["User"] != "10001:10001"
        or config.get("Entrypoint") != ["/app/.venv/bin/python", "-EB", "-m", "evaluation.main"]
        or config["Cmd"] != ["api"]
        or any(
            item.startswith(("AZURE_", "OPENAI_", "EVALUATION_")) for item in config.get("Env", [])
        )
        or config.get("Healthcheck")
        or config.get("ExposedPorts")
    ):
        raise RuntimeError("unexpected_evaluation_configuration")
    run = ("run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL")
    source = """
import asyncio, importlib.util, json, os, shutil, sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

attempts = []
def offline(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.sendto'):
        attempts.append(event)
        raise RuntimeError('unexpected_network_access')

sys.addaudithook(offline)
from azure.core.pipeline.transport import AioHttpTransport
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from evaluation import main

assert os.getuid() == 10001
assert not any(shutil.which(tool) for tool in ('uv', 'node', 'bun', 'pip'))
assert not Path('tests').exists()
for module in ('evaluation.deidentification', 'openai', 'azure.ai'):
    assert importlib.util.find_spec(module) is None

async def serve(app):
    async with app.router.lifespan_context(app):
        await asyncio.sleep(0)
        probes = {r.path: r.endpoint for r in app.routes if hasattr(r, 'endpoint')}
        assert (await probes['/healthz']()).status_code == 200
        assert (await probes['/readyz']()).status_code == 200

async def smoke():
    key = rsa.generate_private_key(65537, 2048).public_key()
    pem = key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo).decode()
    os.environ.update(
        AZURE_CLIENT_ID='11111111-1111-4111-8111-111111111111',
        EVALUATION_ENVIRONMENT='smoke', EVALUATION_TENANT='local',
        EVALUATION_COSMOS_ENDPOINT='https://test.documents.azure.com/',
        EVALUATION_DATABASE='test', EVALUATION_BLOB_ENDPOINT='https://test.blob.core.windows.net/',
        EVALUATION_ISSUER='https://management', EVALUATION_AUDIENCE='https://evaluation',
        EVALUATION_TESTER_ROLE='tester', EVALUATION_VERIFICATION_KEYS=json.dumps({'local': pem}),
        EVALUATION_CATALOGUE=json.dumps(
            dict(version='v1', scenarios=[], agents=[], communities=[])),
    )
    main.serve = serve
    main.CosmosClient = MagicMock()
    main.ContainerClient = MagicMock()
    cosmos = main.CosmosClient.return_value
    cosmos.__aenter__.return_value = cosmos
    container = cosmos.get_database_client.return_value.get_container_client.return_value
    container.read = AsyncMock()
    main.ContainerClient.return_value.get_container_properties = AsyncMock()
    main.ContainerClient.return_value.close = AsyncMock()
    assert await main.run('api') == 0 and container.query_items.called
    container.reset_mock()
    assert await main.run('purge') == 0 and container.query_items.called
    assert cosmos.__aenter__.await_count == cosmos.__aexit__.await_count == 2

asyncio.run(smoke())
assert not attempts
for path in sorted(Path('evaluation').iterdir()):
    assert path.suffix == '.py'
    print(sha256(path.read_bytes()).hexdigest())
"""
    hashes = docker(*run, "--entrypoint", "/app/.venv/bin/python", image, "-EB", "-c", source)
    files = sorted((ROOT / "code/evaluation/src/evaluation").glob("*.py"))
    if hashes.splitlines() != [sha256(path.read_bytes()).hexdigest() for path in files]:
        raise RuntimeError("evaluation_image_content_mismatch")


def verify_browser(url: str) -> None:
    values = environment()
    values["CALLER_UI_URL"] = url
    command = [
        "uv",
        "run",
        "--directory",
        "code/management",
        "--locked",
        "pytest",
        "tests/browser/test_shell.py",
        "-q",
        "--screenshot=on",
        "--tb=short",
    ]
    process = psutil.Popen(command, cwd=ROOT, env=values)
    try:
        code = process.wait(timeout=180)
        if code != 0:
            raise subprocess.CalledProcessError(code, command)
    except subprocess.TimeoutExpired, psutil.TimeoutExpired:
        raise RuntimeError("image_browser_deadline_exceeded") from None
    finally:
        stop([process])


def verify_start_address(image: str) -> None:
    """Spike S-12: the exported frontend follows `API_URL` at start and ships every page."""
    values = environment()
    values["CALLER_IMAGE_TESTS"] = "1"
    values["CALLER_MANAGEMENT_IMAGE"] = image
    command = [
        "uv",
        "run",
        "--directory",
        "code/tools",
        "--locked",
        "pytest",
        "tests/test_management_image.py",
        "-q",
        "-p",
        "no:cacheprovider",
    ]
    process = psutil.Popen(command, cwd=ROOT, env=values)
    try:
        code = process.wait(timeout=300)
        if code != 0:
            raise subprocess.CalledProcessError(code, command)
    except subprocess.TimeoutExpired, psutil.TimeoutExpired:
        raise RuntimeError("image_start_address_deadline_exceeded") from None
    finally:
        stop([process])


def main() -> None:
    if docker("info", "--format", "{{.OSType}}") != "linux":
        raise RuntimeError("linux_container_engine_required")
    runtime_port, management_port = free_ports(2)
    instance = uuid4().hex
    runtime = f"caller-runtime:smoke-{instance}"
    management = f"caller-management:smoke-{instance}"
    evaluation = f"caller-evaluation:smoke-{instance}"
    cache = f"caller-smoke-scan-{instance}"
    urls = {
        "caller-runtime": f"http://127.0.0.1:{runtime_port}",
        "management": f"http://127.0.0.1:{management_port}",
    }
    containers: list[str] = []
    images: list[str] = []
    cache_created = False
    try:
        docker("volume", "create", cache)
        cache_created = True
        docker("build", "--tag", runtime, "code/backend")
        images.append(runtime)
        scan_image(runtime, cache, docker)
        docker(
            "build",
            "--tag",
            management,
            "--build-arg",
            f"PUBLIC_API_URL={urls['management']}",
            "code/management",
        )
        images.append(management)
        scan_image(management, cache, docker)
        docker("build", "--tag", evaluation, "code/evaluation")
        images.append(evaluation)
        scan_image(evaluation, cache, docker)
        verify_evaluation(evaluation)
        for image, service in ((runtime, "caller-runtime"), (management, "management")):
            offline(image, service)
            if docker("image", "inspect", "--format", "{{.Config.User}}", image) != "10001:10001":
                raise RuntimeError("nonroot_image_required")
        for image, host, internal in (
            (runtime, runtime_port, 8000),
            (management, management_port, 3000),
        ):
            container = create(image, host, internal, instance)
            containers.append(container)
            docker("start", container)
        wait_ready(urls, containers, instance)
        with httpx.Client(timeout=1, trust_env=False) as client:
            for service, url in urls.items():
                for route in ("/healthz", "/readyz"):
                    started = time.monotonic()
                    verify_response(client.get(url + route), instance, service)
                    if time.monotonic() - started >= 1:
                        raise RuntimeError("image_health_latency_exceeded")
            client.get(urls["management"] + "/").raise_for_status()
        verify_browser(urls["management"])
        verify_start_address(management)
        print(
            json.dumps(
                {
                    "result": "actual_image_smoke_passed",
                    "engine": "linux",
                    "offline_startup": True,
                    "frontend_follows_start_address": True,
                    "browser_widths": [360, 768, 1440],
                }
            )
        )
    finally:
        primary_error = sys.exception()
        failures: list[Exception] = []
        try:
            cleanup(containers)
        except Exception as error:
            failures.append(error)
        for image in reversed(images):
            try:
                docker("image", "rm", image)
            except Exception as error:
                failures.append(error)
        if cache_created:
            try:
                docker("volume", "rm", "--force", cache)
            except Exception as error:
                failures.append(error)
        if failures:
            if primary_error is None:
                primary_error = failures.pop(0)
                for error in failures:
                    primary_error.add_note(f"Cleanup failure: {error!r}")
                raise primary_error
            for error in failures:
                primary_error.add_note(f"Cleanup failure: {error!r}")


if __name__ == "__main__":
    main()
