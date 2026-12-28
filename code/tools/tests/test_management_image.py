"""Spike S-12: the management image follows the address it is started with and ships every page.

Reflex bakes the backend address into the exported frontend, but the address of a deployment exists
only after the apply. The image therefore exports with a placeholder and rewrites it at start from
`API_URL`. This test starts the image with two different values and checks the served frontend
follows each, and that the export contains the configuration editor and the test console pages.
The release matrix uses the prepared management environment for synthetic settings and reviews,
then exercises the packaged factory in network-isolated containers. Set `CALLER_IMAGE_TESTS=1`
with a Linux container engine; the tests build the image unless `CALLER_MANAGEMENT_IMAGE` names one.
"""

import json
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[3]
PLACEHOLDER = "caller-api-origin.invalid"

pytestmark = pytest.mark.skipif(
    os.environ.get("CALLER_IMAGE_TESTS") != "1" or shutil.which("docker") is None,
    reason="set CALLER_IMAGE_TESTS=1 with a Linux container engine to run image tests",
)


def docker(*arguments: str, timeout: int = 1800) -> str:
    result = subprocess.run(
        ["docker", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=True,
    )
    return result.stdout.strip()


@pytest.fixture(scope="module")
def image() -> Iterator[str]:
    named = os.environ.get("CALLER_MANAGEMENT_IMAGE")
    if named:
        yield named
        return
    tag = f"caller-management:s12-{uuid4().hex[:12]}"
    docker("build", "--tag", tag, "code/management")
    try:
        yield tag
    finally:
        subprocess.run(["docker", "rmi", "--force", tag], capture_output=True, check=False)


def start(image: str, origin: str | None, **environment: str) -> tuple[str, int]:
    arguments = ["run", "--detach", "--publish", "127.0.0.1::3000"]
    for name, value in environment.items():
        arguments += ["--env", f"{name}={value}"]
    if origin is not None:
        arguments += ["--env", f"API_URL={origin}"]
    container = docker(*arguments, image)
    try:
        port = int(docker("port", container, "3000/tcp").splitlines()[0].rsplit(":", 1)[1])
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"http://127.0.0.1:{port}/healthz", timeout=1).status_code == 200:
                    return container, port
            except httpx.HTTPError:
                time.sleep(0.5)
        raise TimeoutError("management_image_not_ready")
    except BaseException:
        docker("rm", "--force", container)
        raise


def event_asset(container: str) -> str:
    """The exported file that holds the socket address, relative to the served root."""
    script = (
        "import pathlib\n"
        "root = pathlib.Path('/app/.web/build/client')\n"
        "print(next(str(p.relative_to(root)) for p in root.rglob('*.js')\n"
        "      if '/_event' in p.read_text()))\n"
    )
    return docker("exec", container, "/app/.venv/bin/python", "-c", script)


def socket_form(origin: str) -> str:
    return origin.replace("https://", "wss://").replace("http://", "ws://")


@pytest.mark.parametrize("origin", ["https://one.example.net", "http://127.0.0.1:3999"])
def test_the_frontend_follows_the_address_the_image_is_started_with(
    image: str, origin: str
) -> None:
    container, port = start(image, origin)
    try:
        asset = event_asset(container).replace("\\", "/")
        served = httpx.get(f"http://127.0.0.1:{port}/{asset}", timeout=5)
        assert served.status_code == 200
        assert f"{socket_form(origin)}/_event" in served.text
        assert PLACEHOLDER not in served.text
    finally:
        docker("rm", "--force", container)


def test_an_address_that_is_not_a_plain_origin_stops_the_start(image: str) -> None:
    container = docker("run", "--detach", "--env", "API_URL=https://x.example.net/<script>", image)
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if docker("inspect", "--format", "{{.State.Status}}", container) == "exited":
                break
            time.sleep(0.5)
        assert docker("inspect", "--format", "{{.State.ExitCode}}", container) == "2"
        assert (
            "frontend_origin_invalid"
            in subprocess.run(
                ["docker", "logs", container], capture_output=True, text=True, check=False
            ).stderr
        )
    finally:
        docker("rm", "--force", container)


def test_the_export_contains_the_editor_and_test_console_pages(image: str) -> None:
    legacy = {
        "index",
        "login",
        "404",
        "communities",
        "settings",
        "test",
        "status",
        "configuration",
        "configuration/test",
        "configuration/communities/[community_id]",
    }
    routes = json.loads(
        docker("run", "--rm", "--entrypoint", "cat", image, "/app/.web/routes.json")
    )
    assert set(routes) == legacy
    console = legacy | {
        "studio",
        "channels",
        "quality",
        "callers",
        "datasets",
        "judges",
        "conversations",
        "releases",
    }
    for name, expected in (("legacy", legacy), ("v2", console), ("v2-drafts", console)):
        root = f"/app/frontends/{name}"
        generated = docker("run", "--rm", "--entrypoint", "cat", image, f"{root}/routes.json")
        assert set(json.loads(generated)) == expected
        manifest = json.loads(docker("run", "--rm", "--entrypoint", "cat", image, f"{root}.json"))
        assert manifest["registry"] == name
        assert {"routes.json", "reflex.json", "build/client/index.html"} <= manifest["files"].keys()


def test_default_start_serves_only_the_label_free_legacy_export(image: str) -> None:
    script = """
import gzip, json, pathlib
root = pathlib.Path('/app/frontends')
for file in (*root.rglob('*'), *pathlib.Path('/app/.web').rglob('*')):
    if file.is_file():
        data = file.read_bytes()
        if file.suffix == '.gz':
            data = gzip.decompress(data)
        assert b'Synthetic tenant 295' not in data and b'Synthetic environment 295' not in data
def files(name):
    return set(json.loads((root / f'{name}.json').read_text())['files'])
inactive = sorted(p.removeprefix('build/client/') for p in files('v2') - files('legacy')
                  if p.startswith('build/client/assets/') and p.endswith('.js'))
print(json.dumps(inactive))
"""
    container, port = start(
        image,
        None,
        CALLER_TENANT_DISPLAY_NAME="Synthetic tenant 295",
        CALLER_ENVIRONMENT_NAME="Synthetic environment 295",
        CALLER_FRONTEND_EXPORT="v2",
        REFLEX_WEB_WORKDIR="/app/frontends/v2",
    )
    try:
        inactive = json.loads(docker("exec", container, "/app/.venv/bin/python", "-c", script))
        assert inactive
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as client:
            assert client.get("/").status_code == 200
            for path in (
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
                "frontends/v2.json",
                "routes.json",
                "reflex.json",
                inactive[0],
                inactive[0] + ".gz",
            ):
                assert client.get(f"/{path}").status_code == 404
    finally:
        docker("rm", "--force", container)


def reviewed_releases() -> dict[str, dict[str, str]]:
    """Reuse the management fixtures and offline review tool outside the runtime image."""
    management = ROOT / "code/management"
    script = """
import json
from management_app.fingerprint import fingerprint_of
from management_app.page_registry import V2
from tests.unit.test_live_settings import DRAFTS, INT_SHELL, complete

legacy = complete()
legacy.pop("CALLER_SIGNING_KEY_PEM")
legacy.pop("CALLER_ENTRA_CLIENT_SECRET")
legacy["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(legacy)
preview = legacy | INT_SHELL
preview["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(preview, registry=V2)
drafts = preview | DRAFTS
drafts["CALLER_REVIEWED_FINGERPRINT"] = fingerprint_of(drafts, registry=V2)
print(json.dumps({"legacy": legacy, "v2": preview, "v2-drafts": drafts}))
"""
    releases = subprocess.check_output(
        [management / ".venv/bin/python", "-c", script], cwd=management, timeout=30
    )
    return json.loads(releases)


# Run inside the non-root image without a network. Stop at the exec boundary so the
# packaged ASGI factory can run with synthetic external services over a TestClient.
IMAGE_PROBE = """
import asyncio, gzip, json, os, re, sys, time
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qs, unquote_plus, urlsplit
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from reflex.constants import Reflex
from reflex.state import State
from reflex_base.registry import RegistrationContext
from starlette.testclient import TestClient
from management_app import start

selection, fault = sys.argv[1:]
os.environ["CALLER_SIGNING_KEY_PEM"] = rsa.generate_private_key(65537, 2048).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()
os.environ["CALLER_ENTRA_CLIENT_SECRET"] = uuid4().hex
with patch.object(os, "execv") as launch:
    start.main()
launch.assert_called_once_with(start.SERVER[0], start.SERVER)
assert start.SERVER[-2:] == (
    "--factory", "management_app.management_app:create_app_from_environment"
)

from management_app import composition, live, management_app, security
from management_app.adapters.configuration_repository import LocalConfigurationRepository
from management_app.management_app import create_app_from_environment
from management_app.settings import StartupError

if fault == "mixed":
    if selection == "v2-drafts":
        del os.environ["CALLER_DRAFT_STORAGE"]
    else:
        os.environ["CALLER_MANAGEMENT_SHELL"] = "legacy"
    try:
        create_app_from_environment()
    except StartupError as error:
        assert error.code == "settings_invalid"
        sys.exit(0)
    raise AssertionError("mixed factory accepted")

factory = create_app_from_environment()
async def app(scope, receive, send):
    await factory(scope, receive, send)

live.AzureClients = Mock()
live.AzureClients.return_value.ready = AsyncMock(return_value=True)
live.AzureClients.return_value.close = AsyncMock()
composition.CosmosConfigurationRepository = (
    lambda container, validator, approval_required, quality_required: (
        LocalConfigurationRepository(validator=validator)
    )
)
if fault == "review":
    async def refused():
        send = AsyncMock()
        await app({"type": "lifespan"}, AsyncMock(return_value={"type": "lifespan.startup"}), send)
        send.assert_awaited_once_with({
            "type": "lifespan.startup.failed", "message": "fingerprint_mismatch"
        })
    asyncio.run(refused())
    live.AzureClients.assert_not_called()
    sys.exit(0)

tenant = os.environ["CALLER_TENANT_ID"]
async def begin(state):
    url = f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize?state={state}"
    return security.LoginFlow(url, state, None)

live.MsalCodeFlow = Mock()
live.MsalCodeFlow.return_value.begin = begin
live.MsalCodeFlow.return_value.finish = AsyncMock(return_value=("synthetic", "nonce"))
security.TokenVerifier.verify_identity = AsyncMock(return_value=security.Principal(
    str(uuid4()), tenant, int(time.time()) + 300, ("Caller.Editor", "Caller.Tester")
))

active = start.EXPORTS / selection
v2 = selection != "legacy"
inactive = "legacy" if v2 else "v2"
for metadata in ("routes.json", "reflex.json"):
    assert (start.WEB / metadata).read_bytes() == (active / metadata).read_bytes()

def inventory(name):
    root = start.EXPORTS / name / "build/client"
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}

files = inventory(selection)
other = inventory(inactive)
for exclusive in (files - other, other - files):
    assert any(p.startswith("assets/") and p.endswith(".js.gz") for p in exclusive)
labels = [os.environ.get("CALLER_" + key, "").encode() for key in (
    "TENANT_DISPLAY_NAME", "ENVIRONMENT_NAME", "ENVIRONMENT_DESCRIPTION"
)]
origin = os.environ["CALLER_PUBLIC_ORIGIN"]
baked = start.BAKED.read_text().strip()

def check_frame(response):
    assert response.headers["content-security-policy"] == "frame-ancestors 'none'", response.url
    assert response.headers["x-frame-options"] == "DENY", response.url

def check_export(client):
    paths = {"/" + p: p for p in files | other}
    paths["/"] = "index.html"
    for route in ("login", "studio", "channels", "quality", "callers", "datasets",
                  "judges", "conversations", "releases", "communities", "settings", "configuration",
                  "configuration/test", "test", "status"):
        paths["/" + route] = route + "/index.html"
    paths["/configuration/communities/example"] = "404.html"
    for name in ("legacy", "v2", "v2-drafts"):
        paths[f"/frontends/{name}.json"] = None
        for private in ("routes.json", "reflex.json", "build/client/index.html"):
            paths[f"/frontends/{name}/{private}"] = None
            paths["/" + private] = None
    for url, path in paths.items():
        found = path in files
        expected = path if found else "404.html"
        plain = expected.removesuffix(".gz")
        data = (active / "build/client" / plain).read_bytes()
        for transform in (str, start.socket_origin):
            data = data.replace(transform(baked).encode(), transform(origin).encode())
        for encoding in ("identity", "gzip"):
            response = client.get(url, headers={"Accept-Encoding": encoding})
            assert response.status_code == (200 if found else 404), (url, response.status_code)
            check_frame(response)
            compressed = encoding == "gzip" and expected + ".gz" in files
            assert response.headers.get("content-encoding") == ("gzip" if compressed else None), url
            body = response.content
            if expected.endswith(".gz"):
                body = gzip.decompress(body)
            assert body == data, url
            assert not any(label and label in body for label in labels), url

def connect(client, version):
    with client.websocket_connect(
        f"{start.socket_origin(origin)}/_event/?EIO=4&transport=websocket&token={uuid4()}",
        headers={"Origin": origin, "Upgrade": "websocket", "X-Forwarded-Proto": "https",
                 "X-Forwarded-For": "203.0.113.7"},
        subprotocols=[Reflex.VERSION],
    ) as socket:
        socket.receive_text()
        socket.send_text("40/_event," + json.dumps({"state_schema": version}))
        return socket.receive_text()

def check_version(client, application):
    scripts = [p.read_text() for p in (start.WEB / "build/client").rglob("*.js")]
    pages = {version for text in scripts if "stateSchema" in text
             for version in re.findall("\\\\b[0-9a-f]{32}\\\\b", text)}
    assert len(pages) == 1, pages
    page = pages.pop()
    answer = connect(client, page)
    assert "state_mismatch" not in answer and '"sid"' in answer, answer
    assert "state_mismatch" in connect(client, "0" * 32)
    RegistrationContext.set(application._registration_context)
    assert page == State._to_frontend_schema()
    if v2:
        [studio] = (start.WEB / "build/client/assets").glob("_studio_._index-*.js")
        assert ("Save draft" in studio.read_text()) == (selection == "v2-drafts")

composed = patch.object(management_app, "editor_asgi", wraps=management_app.editor_asgi)
with composed as compose, TestClient(app, base_url=origin) as client:
    assert client.get("/readyz").json()["status"] == "ready"
    anonymous = client.get("/auth/session")
    assert anonymous.status_code == 401
    check_frame(anonymous)
    assert not any(label and label in anonymous.content for label in labels)
    if fault != "version":
        check_export(client)
    target = "/channels" if v2 else "/settings"
    login = client.get("/auth/login", params={"returnTo": target}, follow_redirects=False)
    assert login.status_code == 303
    check_frame(login)
    location = unquote_plus(login.headers["location"]).encode()
    assert not any(label and label in location for label in labels)
    state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
    callback = client.post("/auth/callback", data={"state": state, "code": "synthetic"},
                           follow_redirects=False)
    assert callback.status_code == 303 and callback.headers["location"] == target
    profile = client.get("/auth/session").json()
    if v2:
        assert profile["pages"] == ["overview", "studio", "channels", "test", "quality", "callers",
                                    "datasets", "judges", "conversations", "releases"]
        assert profile["environmentCode"] == "INT"
        assert profile["tenantDisplayName"].encode() == labels[0]
    else:
        assert profile["pages"] == ["dashboard", "communities", "test", "status", "settings"]
        assert "tenantDisplayName" not in profile
    if fault == "version":
        check_version(client, compose.call_args.args[0])
    else:
        check_export(client)
"""


def probe(image: str, settings: dict[str, str], tmp_path: Path, fault: str = "") -> None:
    arguments = ["create", "--network", "none"]
    for name, value in settings.items():
        arguments.extend(("--env", f"{name}={value}"))
    selection = settings.get("CALLER_MANAGEMENT_SHELL", "legacy")
    if "CALLER_DRAFT_STORAGE" in settings:
        selection += "-drafts"
    container = docker(
        *arguments, image, "/app/.venv/bin/python", "-c", IMAGE_PROBE, selection, fault
    )
    try:
        expected = None
        if fault in ("swapped", "damaged"):
            expected = "frontend_export_invalid"
            filename = "routes.json" if fault == "swapped" else "build/client/index.html"
            replacement = tmp_path / "replacement"
            if fault == "swapped":
                docker("cp", f"{container}:/app/frontends/legacy/{filename}", str(replacement))
            else:
                replacement.write_text("damaged", encoding="utf-8")
            docker("cp", str(replacement), f"{container}:/app/frontends/{selection}/{filename}")
        elif fault == "settings":
            expected = "settings_invalid"
        try:
            docker("start", "--attach", container, timeout=45)
        except subprocess.CalledProcessError as error:
            if expected is None:
                pytest.fail(error.stderr[-1500:])
            assert error.returncode == 2 and error.stderr.strip() == expected
        else:
            assert expected is None, f"{fault} candidate started"
    finally:
        docker("rm", "--force", container)


def test_packaged_release_isolation_and_rollback(image: str, tmp_path: Path) -> None:
    legacy, preview, drafts = reviewed_releases().values()
    probe(image, legacy, tmp_path)
    container, port = start(image, None)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as baseline:
            settings = baseline.get("/settings/")
            assert settings.status_code == 200
            review = "CALLER_REVIEWED_FINGERPRINT"
            for fault, candidate in (
                ("settings", preview | {"CALLER_ENVIRONMENT_CODE": "DEV"}),
                ("settings", preview | {"CALLER_TENANT_DISPLAY_NAME": ""}),
                ("swapped", preview),
                ("damaged", preview),
                ("mixed", preview),
                ("damaged", drafts),
                ("mixed", drafts),
                ("review", preview | {review: legacy[review]}),
                ("review", legacy | {review: preview[review]}),
            ):
                probe(image, candidate, tmp_path, fault)
                assert baseline.get("/readyz").status_code == 200
                assert baseline.get("/settings/").content == settings.content
                assert baseline.get("/channels").status_code == 404
    finally:
        docker("rm", "--force", container)
    probe(image, preview, tmp_path)
    probe(image, legacy, tmp_path)


@pytest.mark.parametrize("selection", ["legacy", "v2", "v2-drafts"])
def test_the_pages_of_the_image_connect_as_the_same_version(
    image: str, tmp_path: Path, selection: str
) -> None:
    probe(image, reviewed_releases()[selection], tmp_path, "version")
