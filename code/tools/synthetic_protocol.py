"""Shared, content-free messages and transport for the protected synthetic run."""

import asyncio
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import secrets
import socket
import ssl
import time
from collections.abc import Buffer, Callable, Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from threading import BoundedSemaphore, Thread
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx

type Record = dict[str, Any]
type Message = Callable[[str, Record], Record]
REF = re.compile("[0-9a-f]{32}")
REVISION = re.compile("(?!0{40})[0-9a-f]{40}")
_azure_deadline = ContextVar[float | None]("azure_deadline", default=None)
_dns_slots = BoundedSemaphore(4)

# Remove each hold only with its reviewed implementation and evidence (#250, #251).
ACTIVATION_BLOCKERS: tuple[str, ...] = ("async_start_binding", "preservation_plan")


def require_activation_ready() -> None:
    if ACTIVATION_BLOCKERS:
        raise ValueError("synthetic_activation_blocked")


def require(ok: object) -> None:
    if not ok:
        raise ValueError("synthetic_request_refused")


class PreconditionFailed(ValueError):
    """Conditional storage write lost a race."""


class Throttled(Exception):
    """A dependency refused the request. Never retry or log the response."""


class PayloadNotSent(TimeoutError):
    """The private exchange expired before the first payload write."""


def emit(service: str, event: str, ref: str, **metrics: float) -> None:
    failures = {"failure", "dependency_failure", "throttled", "quarantine"}
    require(
        service in ("controller", "supervisor")
        and event in failures | {"health", "admitted", "completed"}
        and (ref in ("control", "job") or REF.fullmatch(ref))
        and metrics.keys()
        <= {
            "deadline_unix",
            "elapsed_seconds",
            "period_exposure",
            "residual_per_hour",
            "cpu_percent",
            "memory_percent",
        }
        and all(type(value) in (int, float) and math.isfinite(value) for value in metrics.values())
    )
    entry = {
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "severity": "ERROR" if event in failures else "INFO",
        "environment": "int",
        "service": "synthetic-" + service,
        "event": event,
        "outcome": "failure" if event in failures else "success",
        "execution_ref": ref,
        "correlation_id": ref,
        "trace_id": "",
        "span_id": "",
        **metrics,
    }
    print(json.dumps(entry, separators=(",", ":")), flush=True)


class Usage:
    """Container utilization relative to cgroup v2 limits, never host-wide load."""

    def __init__(self, root: Path = Path("/sys/fs/cgroup")):
        self.root = root
        self.previous: tuple[float, int] | None = None

    def read(self, now: float) -> dict[str, float]:
        metrics: dict[str, float] = {}
        try:
            current = int((self.root / "memory.current").read_text())
            metrics["memory_percent"] = 100 * current / int((self.root / "memory.max").read_text())
            quota, period = map(int, (self.root / "cpu.max").read_text().split())
            stats = dict(line.split() for line in (self.root / "cpu.stat").read_text().splitlines())
            usage = int(stats["usage_usec"])
            if self.previous:
                start, before = self.previous
                metrics["cpu_percent"] = (usage - before) * period / (10000 * quota * (now - start))
            self.previous = now, usage
        except OSError, ValueError, KeyError, ArithmeticError:
            pass
        return metrics


def encoded(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def decoded(raw: bytes | bytearray | str) -> Record:
    """Reject ambiguous objects before signature checks or projection comparisons."""

    def unique(pairs: list[tuple[str, Any]]) -> Record:
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj

    def invalid(_: str) -> None:
        raise ValueError("synthetic_invalid_number")

    result: Record = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    require(isinstance(result, dict))
    return result


def digest(value: Any) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def _private_answers(host: str) -> list[str]:
    """Never wait past the exchange cutoff for a non-cancellable OS resolver."""
    cutoff = exchange_deadline()
    result: Future[list[str]] = Future()

    def resolve() -> None:
        try:
            records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            result.set_result([str(row[4][0]) for row in records])
        except OSError as error:
            result.set_exception(error)
        finally:
            _dns_slots.release()

    # Only the lookup may outlive the caller, never a connection or credential.
    # Keep its slot until libc returns, even if this request already timed out.
    if not _dns_slots.acquire(blocking=False):
        raise TimeoutError("synthetic_exchange_timeout")
    try:
        Thread(target=resolve, daemon=True).start()
    except RuntimeError:
        _dns_slots.release()
        raise
    try:
        answers = result.result(timeout=max(0, cutoff - time.monotonic()))
    except TimeoutError:
        raise TimeoutError("synthetic_exchange_timeout") from None
    if time.monotonic() >= cutoff:
        raise TimeoutError("synthetic_exchange_timeout")
    return answers


def private_host(url: str, ip: str, kind: str, answers: list[str] | None = None) -> str:
    suffix = {
        "model": "openai.azure.com",
        "language": "cognitiveservices.azure.com",
        "blob": "blob.core.windows.net",
    }[kind]
    require(re.fullmatch(r"https://[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\." + re.escape(suffix), url))
    host = url[8:]
    address = ipaddress.IPv4Address(ip)
    require(
        any(
            address in ipaddress.ip_network(net)
            for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
        )
    )
    if answers is None:
        answers = _private_answers(host)
    require(set(answers) == {ip})
    return host


def private_body(response: http.client.HTTPResponse, method: str) -> bytes:
    limit = 65536
    length = response.getheader("Content-Length")
    transfer = response.getheader("Transfer-Encoding")
    require(not response.headers.defects)
    if length is not None:
        require(transfer is None and re.fullmatch("[0-9]+", length))
    if transfer is not None:
        require(response.version == 11 and transfer.lower() == "chunked")
    if method == "HEAD":
        return b""
    if length is not None:
        # read(n) alone can return a valid JSON prefix on premature EOF.
        size = int(length)
        require(size <= limit)
        data = response.read(size)
        require(len(data) == size)
        return data

    # HTTPResponse tolerates missing chunk delimiters and EOF in place of the
    # final trailer terminator. Require both before accepting a private reply.
    require(response.chunked)
    stream = response.fp
    body = bytearray()
    framing = limit
    while True:
        line = stream.readline(8193)
        framing -= len(line) + 2
        require(
            framing >= 0
            and len(line) <= 8192
            and re.fullmatch(rb"[0-9a-fA-F]+(?:;[ -~]+)?\r\n", line)
        )
        size = int(line.split(b";", 1)[0], 16)
        require(size <= limit - len(body))
        if not size:
            break
        chunk = stream.read(size)
        require(len(chunk) == size and stream.read(2) == b"\r\n")
        body.extend(chunk)
    while True:
        line = stream.readline(8193)
        framing -= len(line)
        require(framing >= 0)
        if line == b"\r\n":
            return bytes(body)
        require(len(line) <= 8192 and re.fullmatch(rb"[\w-]+:[\t -~]*\r\n", line))
        require(line.split(b":", 1)[0].lower() not in (b"content-length", b"transfer-encoding"))


def exchange_deadline() -> float:
    cutoff = time.monotonic() + 5
    inherited = _azure_deadline.get()
    return cutoff if inherited is None else min(cutoff, inherited)


@contextmanager
def azure_budget() -> Iterator[None]:
    """Nested identity and final-send fence requests share the ARM cutoff."""
    with _azure_deadline.set(exchange_deadline()):
        yield


def private_request(
    host: str,
    ip: str,
    method: str,
    path: str,
    headers: dict[str, str],
    body: bytes,
    before_send: Callable[[], None],
    *,
    metadata: dict[str, str] | None = None,
) -> tuple[bytes, str]:
    deadline = exchange_deadline()

    def remaining() -> float:
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("synthetic_exchange_timeout")
        return min(5, seconds)

    # HTTPResponse buffers status lines, headers and bodies. Bound each raw TLS
    # read beneath that buffer and each partial write inside SSLSocket.sendall.
    class DeadlineTLS(ssl.SSLSocket):
        def recv_into(self, buffer: Buffer, nbytes: int | None = None, flags: int = 0) -> int:
            self.settimeout(remaining())
            count = super().recv_into(buffer, nbytes, flags)
            remaining()
            return count

        def send(self, data: Buffer, flags: int = 0) -> int:
            self.settimeout(remaining())
            count = super().send(data, flags)
            remaining()
            return count

    # Connect to the reviewed IP, not a second DNS answer; preserve SNI and hostname checks.
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.sslsocket_class = DeadlineTLS
    with socket.create_connection((ip, 443), timeout=remaining()) as raw:
        raw.settimeout(remaining())
        with context.wrap_socket(raw, server_hostname=host) as tls:
            connection = http.client.HTTPSConnection(host, timeout=remaining())
            connection.sock = tls
            connection.auto_open = 0
            try:
                connection.putrequest(method, path)
                for key, value in headers.items():
                    connection.putheader(key, value)
                connection.putheader("Content-Length", str(len(body)))
                if not body:
                    before_send()
                connection.endheaders()
                if body:
                    # Header transmission can block. Consume the fence only at the payload write.
                    remaining()
                    before_send()
                    if time.monotonic() >= deadline:
                        raise PayloadNotSent("synthetic_exchange_timeout")
                    connection.send(body)
                with connection.getresponse() as response:
                    remaining()
                    if response.status == 412 and "If-Match" in headers:
                        raise PreconditionFailed()
                    if response.status == 429:
                        raise Throttled()
                    require(response.status in (200, 201))
                    data = private_body(response, method)
                    remaining()
                    if metadata is not None:
                        metadata["modified"] = response.getheader("Last-Modified") or ""
                    return data, response.getheader("ETag") or ""
            finally:
                connection.close()


def bounded_response(
    client: httpx.Client, request: httpx.Request, limit: int = 16384
) -> tuple[httpx.Response, bytearray]:
    request.headers["Accept-Encoding"] = "identity"
    response = client.send(request, stream=True)
    try:
        require(response.headers.get("Content-Encoding", "identity").lower() == "identity")
        body = bytearray()
        for chunk in response.iter_bytes():
            require(len(body) + len(chunk) <= limit)
            body.extend(chunk)
        return response, body
    finally:
        response.close()


def azure_response(
    method: str,
    url: str,
    headers: dict[str, str],
    limit: int,
    *,
    before_send: Callable[[], None] | None = None,
) -> tuple[int, bytearray]:
    """Cancel stalled headers as well as slow streams, including on the monitor thread."""
    deadline = exchange_deadline()

    def remaining() -> float:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("synthetic_exchange_timeout")
        return left

    async def trace(event: str, _: Record) -> None:
        if event == "http11.send_request_headers.started" and before_send is not None:
            remaining()
            # The synchronous fence may itself need managed identity and Blob I/O.
            await asyncio.to_thread(before_send)
            if time.monotonic() >= deadline:
                # Raising from this trace aborts httpcore before it writes any header byte
                # and closes the connection: the committed checkpoint sent nothing.
                raise PayloadNotSent("synthetic_exchange_timeout")

    async def exchange() -> tuple[int, bytearray]:
        async with (
            asyncio.timeout(remaining()),
            httpx.AsyncClient(
                timeout=min(5, remaining()), trust_env=False, follow_redirects=False
            ) as client,
        ):
            async with client.stream(
                method,
                url,
                headers={**headers, "Accept-Encoding": "identity"},
                extensions={"trace": trace},
            ) as response:
                remaining()
                require(response.headers.get("Content-Encoding", "identity").lower() == "identity")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    remaining()
                    require(len(data) + len(chunk) <= limit)
                    data.extend(chunk)
                remaining()
                return response.status_code, data

    result = asyncio.run(exchange())
    remaining()
    return result


@azure_budget()
def identity(resource: str) -> str:
    endpoint = os.environ["IDENTITY_ENDPOINT"]
    url = urlsplit(endpoint)
    require(
        url.scheme == "http"
        and url.hostname in ("localhost", "127.0.0.1", "169.254.255.2", "169.254.169.254")
        and not url.username
        and not url.query
    )
    query = urlencode(
        {
            "resource": resource,
            "client_id": os.environ["AZURE_CLIENT_ID"],
            "api-version": "2019-08-01",
        }
    )
    status, body = azure_response(
        "GET", endpoint + "?" + query, {"X-IDENTITY-HEADER": os.environ["IDENTITY_HEADER"]}, 16384
    )
    require(status == 200)
    result = decoded(body)
    require(
        result["client_id"].lower() == os.environ["AZURE_CLIENT_ID"].lower()
        and result["resource"].rstrip("/") == resource.rstrip("/")
        and result["access_token"]
    )
    return "Bearer " + str(result["access_token"])


def new_key() -> Any:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    return Ed25519PrivateKey.generate()


def verify(key: str, signed: Record) -> Record:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    body = dict(signed)
    signature = bytes.fromhex(body.pop("signature"))
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(signature, encoded(body))
    except InvalidSignature:
        raise ValueError("synthetic_invalid_signature") from None
    return body


class Signer:
    """One ephemeral key per process. Never serialize or recover the private half."""

    def __init__(self, name: str):
        self.key = new_key()
        self.identity = {"name": name, "key": self.key.public_key().public_bytes_raw().hex()}
        self.sequence = 0
        self.challenge: Record = {}

    def sign(self, body: Record) -> Record:
        return {**body, "signature": self.key.sign(encoded(body)).hex()}

    def prove(self, challenge: Record) -> Record:
        require(
            not self.challenge
            and challenge["identity"] == self.identity
            and REF.fullmatch(challenge["challenge"])
        )
        self.challenge = challenge
        return self.sign(challenge)

    def message(self, operation: str, body: Record) -> Record:
        require(self.challenge)
        self.sequence += 1
        return self.sign(
            {
                "claim": digest(self.challenge),
                "operation": operation,
                "sequence": self.sequence,
                "body": body,
            }
        )


def reference() -> str:
    return secrets.token_hex(16)


def audience(api: str, method: str, path: str, binding: Record, body: Record) -> str:
    fields = (
        "v1",
        api,
        method,
        path,
        binding["release"]["repository_id"],
        binding["run_control_sha"],
        binding["run_id"],
        binding["attempt"],
        binding["execution_ref"],
        binding["nonce"],
        digest(body),
        digest(binding["release"]),
        binding["fingerprint"],
        binding["requested_at"],
        binding["deadline"],
    )
    statement = hashlib.sha256()
    for field in fields:
        raw = str(field).encode()
        statement.update(len(raw).to_bytes(4, "big") + raw)
    return "allegro:int-evaluation:v1:" + statement.hexdigest()


def summary(binding: Record, status: str) -> Record:
    require(status in ("pass", "fail"))
    release = binding["release"]
    return {
        "status": status,
        "commit_sha": release["source_sha"],
        "image_digest": release["digest"],
        "model_version": release["model_version"],
        "execution_ref": binding["execution_ref"],
        "counts": {"passed": int(status == "pass"), "failed": int(status == "fail")},
    }
