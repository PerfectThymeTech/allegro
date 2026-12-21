"""Fixed Azure adapters and authenticated HTTPS surface for the synthetic controller."""

import asyncio
import os
import re
import threading
import time
from collections.abc import Callable
from email.utils import formatdate, parsedate_to_datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx
import jwt

from synthetic_control.admission import RUN, Controller, PendingStart, authorize, execution_id
from synthetic_protocol import (
    REF,
    REVISION,
    PreconditionFailed,
    Record,
    Throttled,
    audience,
    azure_budget,
    azure_response,
    bounded_response,
    decoded,
    encoded,
    identity,
    private_host,
    private_request,
    require,
)

ENV = os.environ
GITHUB = "https://token.actions.githubusercontent.com"
ARM = "https://management.azure.com"


class OfflineStart:
    """Exercise the logical protocol only. No network transport or Azure identity."""

    def __init__(self, reply: Callable[[httpx.Request], httpx.Response]):
        self.reply = reply

    def start(self, job: str, before_start: Callable[[], None]) -> PendingStart | Record:
        return self._request(job, None, 5, before_start)

    def read(self, job: str, handle: str, timeout: float) -> PendingStart | Record:
        require(REF.fullmatch(handle) and 0 < timeout <= 5)
        return self._request(job, handle, timeout, None)

    def _request(
        self, job: str, handle: str | None, timeout: float, before_start: Callable[[], None] | None
    ) -> PendingStart | Record:
        require(re.fullmatch(r"/[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*", job))
        require(not {".", ".."}.intersection(job.split("/")))
        base = "https://controller.invalid" + job
        url = base + "/operations/" + handle if handle else base + "/start"

        # HTTPX logs client request URLs at INFO. Only the in-memory handler
        # may see the private operation path, never the client logger.
        def exchange(request: httpx.Request) -> httpx.Response:
            return self.reply(
                httpx.Request(
                    request.method, url, headers=request.headers, extensions=request.extensions
                )
            )

        with httpx.Client(
            transport=httpx.MockTransport(exchange),
            timeout=timeout,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            request = client.build_request(
                "GET" if handle else "POST", base, headers={"Authorization": "Bearer offline"}
            )
            if before_start is not None:
                before_start()
            try:
                response, body = bounded_response(client, request, 65536)
                require(
                    response.status_code in ((200,) if handle else (200, 202))
                    and not {"location", "retry-after", "azure-asyncoperation"}.intersection(
                        response.headers
                    )
                )
                return self._decode(job, base, handle, response.status_code, decoded(body))
            except httpx.HTTPError, TimeoutError, ValueError, KeyError, TypeError, RecursionError:
                raise ValueError("synthetic_operation_uncertain") from None

    @staticmethod
    def _decode(
        job: str, base: str, handle: str | None, status: int, result: Record
    ) -> PendingStart | Record:
        if handle or status == 202:
            operation = result.pop("operation")
            prefix = base + "/operations/"
            require(isinstance(operation, str) and operation.startswith(prefix))
            token = operation[len(prefix) :]
            require(REF.fullmatch(token) and (handle is None or token == handle))
            if result.get("status") == "pending":
                require(set(result) == {"status", "wait"})
                return PendingStart(token, result["wait"])
        require(status == 200 and result.pop("status") == "bound" and set(result) == {"id", "name"})
        execution_id(job, result)
        return result


class Blob:
    """Never create or reset the deployment-owned record on boot or a failed read."""

    def __init__(self) -> None:
        self.lock = threading.Lock()

    @staticmethod
    def lease(tag: str) -> str:
        require(re.fullmatch(r'"[a-zA-Z0-9-]+"', tag))
        return str(uuid5(NAMESPACE_URL, ENV["CONTROL_STATE"] + "/slot.json#" + tag))

    @azure_budget()
    def request(
        self,
        method: str,
        tag: str = "",
        data: bytes = b"",
        *,
        previous: str = "",
        metadata: dict[str, str] | None = None,
    ) -> tuple[bytes, str]:
        origin = ENV["CONTROL_STATE"].removesuffix("/admission")
        ip = ENV["CONTROL_PRIVATE_IP"]
        host = private_host(origin, ip, "blob")
        headers = {
            "Authorization": identity("https://storage.azure.com/"),
            "x-ms-version": "2023-11-03",
            "x-ms-date": formatdate(usegmt=True),
        }
        path = "/admission/slot.json"
        if tag:
            headers.update({"If-Match": tag, "x-ms-lease-id": self.lease(previous or tag)})
        if previous:
            path += "?comp=lease"
            headers.update(
                {"x-ms-lease-action": "change", "x-ms-proposed-lease-id": self.lease(tag)}
            )
        elif method == "PUT":
            headers["x-ms-blob-type"] = "BlockBlob"
        return private_request(
            host,
            ip,
            method,
            path,
            headers,
            data,
            lambda: None,
            metadata=metadata,
        )

    def read(self) -> tuple[Record, str, float | None]:
        metadata: dict[str, str] = {}
        with self.lock:
            _, tag = self.request("HEAD")
            require(tag)
            body, current = self.request("GET", tag, metadata=metadata)
            require(current == tag)
        modified = None
        try:
            stamp = parsedate_to_datetime(metadata.get("modified", ""))
            if stamp.tzinfo is not None:
                modified = stamp.timestamp()
        except ValueError, OverflowError:
            pass
        return decoded(body), tag, modified

    def write(self, state: Record, tag: str) -> None:
        data = encoded(state)
        require(len(data) <= 65536 and re.fullmatch(r'"[a-zA-Z0-9-]+"', tag))
        with self.lock:
            _, current = self.request("PUT", tag, data)
            require(current and current != tag)
            # Only a rejected data write is retryable. Uncertain lease rotation closes admission.
            try:
                _, confirmed = self.request("PUT", current, previous=tag)
            except PreconditionFailed:
                raise ValueError("synthetic_continuity_lost") from None
            require(confirmed == current)


@azure_budget()
def arm(
    method: str,
    path: str,
    *,
    before_start: Callable[[], None] | None = None,
    before_stop: Callable[[], None] | None = None,
) -> Record:
    job = re.escape(ENV["JOB_ID"])
    named = job + r"/executions/[a-z0-9-]{1,128}"
    require(
        (method == "GET" and re.fullmatch(job + "|" + named, path))
        or (method == "POST" and re.fullmatch(job + "/start|" + named + "/stop", path))
    )
    require((before_start is not None) == (path == ENV["JOB_ID"] + "/start"))
    require((before_stop is not None) == path.endswith("/stop"))
    authorization = identity(ARM + "/")
    # The transport fences the only HTTP/1.1 header write, after connection setup.
    status, body = azure_response(
        method,
        ARM + path + "?api-version=2026-07-01",
        {"Authorization": authorization},
        65536,
        before_send=before_start or before_stop,
    )
    if status == 429:
        raise Throttled()
    if path.endswith("/stop"):
        require(status in (200, 202, 204))
        return {}
    if status == 202:
        return {"status": 202}
    require(status == 200)
    return decoded(body)


def configure() -> Controller:
    settings = decoded(ENV["JOB_SETTINGS"])
    release = decoded(ENV["RELEASE"])
    require(ENV["ADMISSION"] == "frozen" and decoded(settings["RELEASE"]) == release)
    # The fixture is not in this image; the publisher and delivery bind its hash.
    require(
        release.get("profile") == "smoke"
        and release.get("expected_counts") == {"cases": 1, "checks": 3}
        and release.get("expected_calls") == {"model": 1, "detection": 1, "pii": 1}
    )
    limits = decoded(ENV["COST_CONTROLS"])
    sizing = {
        "cost_controls": limits,
        "fingerprint": settings["SIZING_FINGERPRINT"],
        "schedule": decoded(settings["SCHEDULE"]),
        "workloads": {"ci": decoded(settings["WORKLOAD_LIMITS"])},
    }
    wall, tick = time.time(), time.monotonic()

    def event_time() -> float:
        actual, projected = time.time(), wall + (time.monotonic() - tick)
        require(abs(actual - projected) < 1)
        return max(actual, projected)

    def clock() -> float:
        # Advance expiry checks, never the observation ordered against ARM endTime.
        return event_time() + 1

    revision = ENV["RUN_CONTROL_SHA"]
    require(REVISION.fullmatch(revision) and revision != release["control_sha"])
    record = {"release": release, "sizing": sizing, "run_control_sha": revision}
    # No continuity verifier is injected: until #250 authorizes one, a deployed or
    # recovered process proves nothing, so it cannot admit, unfreeze or clean up.
    control = Controller(Blob(), arm, ENV["JOB_ID"], record, clock, event_time=event_time)
    container = {
        "name": "supervisor",
        "image": release["image"] + "@" + release["digest"],
        "resources": {"cpu": limits["cpu"], "memory": f"{limits['memory_gib']}Gi"},
        "command": ["python", "-m", "synthetic_evaluation.supervisor"],
        "env": [{"name": key, "value": value} for key, value in settings.items()],
    }
    control.expected = {
        "id": control.job,
        "identity": ENV["JOB_IDENTITY"],
        "properties": {
            "template": {"containers": [container]},
            "configuration": {
                "triggerType": "Manual",
                "replicaTimeout": limits["timeout_seconds"],
                "replicaRetryLimit": 0,
                "manualTriggerConfig": {"replicaCompletionCount": 1, "parallelism": 1},
            },
        },
    }
    return control


class Tokens:
    def __init__(self) -> None:
        tenant = "https://login.microsoftonline.com/" + ENV["AZURE_TENANT_ID"]
        self.issuer = tenant + "/v2.0"
        self.entra = jwt.PyJWKClient(tenant + "/discovery/v2.0/keys", timeout=5)
        self.github = jwt.PyJWKClient(GITHUB + "/.well-known/jwks", timeout=5)

    def decode(self, token: str, issuer: str, target: str) -> Record:
        require(len(token) <= 12288 and jwt.get_unverified_header(token)["alg"] == "RS256")
        keys = self.github if issuer == GITHUB else self.entra
        key = keys.get_signing_key_from_jwt(token)
        claims: Record = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=target,
            options={"require": ["iss", "exp", "iat", "nbf", "aud"], "strict_aud": True},
        )
        return claims

    def authenticate(self, path: str, header: str) -> None:
        require(header.startswith("Bearer "))
        claims = self.decode(header[7:], self.issuer, ENV["CONTROL_AUDIENCE"])
        require(claims["tid"] == ENV["AZURE_TENANT_ID"])
        authorize(path, claims, ENV)

    def dispatch(self, token: str, method: str, path: str, binding: Record, body: Record) -> None:
        require(binding["run_control_sha"] == ENV["RUN_CONTROL_SHA"])
        target = audience(ENV["CONTROL_AUDIENCE"], method, path, binding, body)
        claims = self.decode(token, GITHUB, target)
        owner = ENV["REPOSITORY_OWNER"]
        workflow = binding["release"]["workflow"]
        expected = {
            "sub": f"repo:PerfectThymeTech@{owner}/allegro@1430241032:environment:int-evaluation",
            "repository_id": "1430241032",
            "repository_owner_id": owner,
            "ref": "refs/heads/main",
            "environment": "int-evaluation",
            "workflow_ref": f"PerfectThymeTech/allegro/{workflow}@refs/heads/main",
            "workflow_sha": binding["run_control_sha"],
            "sha": binding["run_control_sha"],
            "event_name": "workflow_dispatch",
            "run_id": str(binding["run_id"]),
            "run_attempt": "1",
            "runner_environment": "github-hosted",
        }
        require(all(claims.get(key) == value for key, value in expected.items()))


class Service:
    def __init__(self, control: Controller, tokens: Tokens):
        self.control, self.tokens = control, tokens

    def handle(self, method: str, path: str, headers: dict[bytes, bytes], body: Record) -> Record:
        from synthetic_control.execution import confirm, observe

        self.tokens.authenticate(path, headers[b"authorization"].decode())
        ctl = self.control
        if match := RUN.fullmatch(path):
            if match[2] == "/cancel":
                require(method == "POST" and body["execution_ref"] == match[1])
                self.tokens.dispatch(headers[b"x-run-grant"].decode(), method, path, body, body)
                ctl.cancel_dispatch(body)
                return {"ok": True}
            state, _ = ctl.read()
            binding = state["run"]["binding"]
            require(binding["execution_ref"] == match[1])
            self.tokens.dispatch(headers[b"x-run-grant"].decode(), method, path, binding, body)
            if match[2] is None:
                require(method == "GET" and not body)
                return observe(ctl, binding)
            require(method == "POST" and match[2] == "/confirm")
            return confirm(ctl, binding, body)
        require(method == "POST")
        if path == "/v1/runs":
            self.tokens.dispatch(headers[b"x-run-grant"].decode(), method, path, body, body)
            return ctl.start(body)
        if path == "/v1/maintenance":
            require(
                set(body) == {"release", "operation"} and body["release"] == ctl.record["release"]
            )
            return ctl.maintenance(body["operation"])
        if path == "/v1/claim":
            return ctl.claim(body) if "signature" in body else ctl.challenge(body)
        return ctl.message(path.removeprefix("/v1/"), body)

    async def __call__(self, scope: Record, receive: Any, send: Any) -> None:
        try:
            require(scope["type"] == "http" and not scope["query_string"])
            headers = dict(scope["headers"])
            require(len(headers) == len(scope["headers"]))
            data = bytearray()
            async with asyncio.timeout(5):
                while True:
                    chunk = await receive()
                    require(chunk["type"] == "http.request")
                    data.extend(chunk["body"])
                    require(len(data) <= 16384)
                    if not chunk.get("more_body"):
                        break
            body = decoded(data) if data else {}
            require(not data or scope["method"] == "POST")
            response = await asyncio.to_thread(
                self.handle, scope["method"], scope["path"], headers, body
            )
            status = 200
        except Exception:
            status, response = 403, {"status": "fail"}
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"cache-control", b"no-store"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": encoded(response)})


def main() -> None:
    import uvicorn

    from synthetic_control.execution import monitor

    control = configure()
    threading.Thread(target=monitor, args=(control,), daemon=True).start()
    uvicorn.run(
        Service(control, Tokens()),
        host="0.0.0.0",
        port=8000,
        lifespan="off",
        access_log=False,
        log_config=None,
        ws="none",
        limit_concurrency=16,
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
