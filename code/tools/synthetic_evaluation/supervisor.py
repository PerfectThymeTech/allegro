"""Idle job entry point. A single claim authorizes only the fixed synthetic fixture."""

import json
import multiprocessing
import os
import re
import signal
import time
from collections.abc import Callable
from multiprocessing.connection import Connection
from typing import Any

import httpx

from synthetic_evaluation import worker
from synthetic_protocol import (
    REF,
    Message,
    Record,
    Signer,
    Throttled,
    Usage,
    emit,
    encoded,
    identity,
    require,
)


def event(binding: Record, name: str) -> None:
    require(REF.fullmatch(binding["execution_ref"]) and name in ("failure", "completed"))
    emit("supervisor", name, binding["execution_ref"])


def post(operation: str, body: Record) -> Record:
    origin = os.environ["CONTROL_ORIGIN"]
    require(
        re.fullmatch(
            r"https://[a-z0-9-]+\.[a-z0-9-]+\.swedencentral\.azurecontainerapps\.io", origin
        )
    )
    headers = {
        "Authorization": identity("api://" + os.environ["CONTROL_AUDIENCE"]),
        "Content-Type": "application/json",
    }
    with httpx.Client(trust_env=False, timeout=5) as client:
        response = client.post(origin + "/v1/" + operation, headers=headers, content=encoded(body))
        require(response.status_code == 200 and len(response.content) <= 16384)
        value: Record = response.json()
        return value


def result(binding: Record, fence: int, checks: Record) -> Record:
    release = binding["release"]
    counts = {"cases": 1, "checks": 3}
    require(
        set(checks) == {"model", "pii", "detection"}
        and all(v is True for v in checks.values())
        and release["expected_counts"] == counts
    )
    return {
        "binding": binding,
        "fence": fence,
        "fixture_hash": release["fixture_hash"],
        "model_version": release["model_version"],
        "counts": counts,
        "checks": checks,
        "complete": True,
        "verdict": "pass",
    }


def _score(connection: Connection, score: Callable[..., Any], data: Any) -> None:
    try:
        connection.send_bytes(encoded(score(data)))
    except Exception:
        connection.send_bytes(b"null")
    finally:
        connection.close()


def bounded_score(score: Callable[..., Any], data: Any, seconds: float) -> Record:
    require(seconds > 0)
    context = multiprocessing.get_context("spawn")
    reader, writer = context.Pipe(False)
    child = context.Process(target=_score, args=(writer, score, data), daemon=True)
    child.start()
    writer.close()
    try:
        child.join(seconds)
        if child.is_alive():
            raise TimeoutError()
        require(child.exitcode == 0)
        value: Record = json.loads(reader.recv_bytes(1024))
        require(isinstance(value, dict) and value)
        try:
            reader.recv_bytes(1024)
        except EOFError:
            return value
        raise ValueError("duplicate_result")
    finally:
        if child.is_alive():
            child.kill()
            child.join()
        reader.close()


def interrupt(*_: Any) -> None:
    raise TimeoutError()


def smoke(binding: Record, message: Message) -> Record:
    limits = json.loads(os.environ["WORKLOAD_LIMITS"])
    schedule = json.loads(os.environ["SCHEDULE"])
    worker.smoke_limit(binding["release"], limits, schedule)
    start, monotonic = time.time(), time.monotonic()
    deadline = min(
        binding["deadline"] - schedule["cancellation_margin_seconds"],
        start + schedule["evaluation_seconds"],
        start + limits["time_budget"],
        start + limits["maxima"]["seconds_per_case"],
    )
    require(deadline > start)

    def clock() -> float:
        wall, elapsed = time.time(), start + time.monotonic() - monotonic
        require(abs(wall - elapsed) < 1)
        return max(wall, elapsed)

    # Linux job only: interrupt socket waits even when GitHub or the controller goes away.
    signal.signal(signal.SIGALRM, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    signal.setitimer(signal.ITIMER_REAL, deadline - start)
    try:
        usage = Usage()
        ref = binding["execution_ref"]
        emit("supervisor", "health", ref, **usage.read(time.monotonic()))

        def send(kind: str, payload: Record, before_send: Callable[[], None]) -> Record:
            try:
                return worker.send(kind, payload, before_send)
            except Exception as error:
                emit(
                    "supervisor",
                    "throttled" if isinstance(error, Throttled) else "dependency_failure",
                    ref,
                )
                raise
            finally:
                emit("supervisor", "health", ref, **usage.read(time.monotonic()))

        client = worker.Client(message, send, clock, deadline)
        data = {kind: client.call(kind, body) for kind, body in worker.payloads().items()}
        client.check()
        checks = bounded_score(worker.score, data, deadline - clock())
        client.check()
        return checks
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def run(name: str, request: Message, evaluate: Callable[[Record, Message], Record]) -> int:
    binding = None
    try:
        require(re.fullmatch("[a-z0-9-]{1,128}", name))
        signer = Signer(name)
        challenge = request("claim", signer.identity)
        require(challenge["host_id"].endswith("/executions/" + name))
        confirmed = request("claim", signer.prove(challenge))
        require(confirmed == {"binding": challenge["binding"], "fence": challenge["fence"]})
        binding = confirmed["binding"]
        require(
            binding["release"] == json.loads(os.environ["RELEASE"])
            and binding["fingerprint"] == os.environ["SIZING_FINGERPRINT"]
            and binding["requested_at"] <= time.time() < binding["deadline"]
            and binding["deadline"] == binding["requested_at"] + 1800
        )

        def message(operation: str, body: Record) -> Record:
            return request(operation, signer.message(operation, body))

        checks = evaluate(binding, message)
        receipt = result(binding, confirmed["fence"], checks)
        require(time.time() < binding["deadline"] and message("receipt", receipt) == {"ok": True})
        event(binding, "completed")
        return 0
    except Exception:
        if binding and REF.fullmatch(str(binding.get("execution_ref"))):
            event(binding, "failure")
        else:
            emit("supervisor", "failure", "job")
        return 1


def main() -> int:
    return run(os.environ.get("CONTAINER_APP_JOB_EXECUTION_NAME", ""), post, smoke)


if __name__ == "__main__":
    raise SystemExit(main())
