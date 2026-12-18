"""Idle job entry point. A single claim authorizes only the fixed synthetic fixture."""

import multiprocessing
import os
import re
import signal
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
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
    bounded_response,
    decoded,
    emit,
    encoded,
    identity,
    require,
)

receipt_guard = ContextVar[Callable[[], None]]("receipt_guard")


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
        request = client.build_request(
            "POST", origin + "/v1/" + operation, headers=headers, content=encoded(body)
        )
        if operation == "receipt":
            check = receipt_guard.get()
            check()

            def trace(name: str, _: Record) -> None:
                if name in (
                    "http11.send_request_headers.started",
                    "http11.send_request_body.started",
                ):
                    check()

            request.extensions["trace"] = trace
        response, data = bounded_response(client, request)
        require(response.status_code == 200)
        return decoded(data)


def result(binding: Record, fence: int, checks: Record) -> Record:
    release = binding["release"]
    counts = {"cases": 1, "checks": 3}
    require(
        set(checks) == {"model", "pii", "detection"}
        and all(v is True for v in checks.values())
        and release["profile"] == "smoke"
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


def _score(connection: Connection, score: Callable[..., Any], deadline: float) -> None:
    try:
        data = decoded(connection.recv_bytes(1024 * 1024))["data"]
        require(time.monotonic() < deadline)
        connection.send_bytes(encoded(score(data)))
    except Exception:
        connection.send_bytes(b"null")
    finally:
        connection.close()


@contextmanager
def defer_interrupts() -> Iterator[None]:
    # On Linux a signal can arrive after spawn but before Process.start stores the PID.
    if not hasattr(signal, "pthread_sigmask"):
        yield
        return
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM, signal.SIGTERM})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


def bounded_score(score: Callable[..., Any], data: Any, seconds: float) -> Record:
    require(seconds > 0)
    deadline = time.monotonic() + seconds
    context = multiprocessing.get_context("spawn")
    parent, child_end = context.Pipe()
    child = context.Process(target=_score, args=(child_end, score, deadline), daemon=True)
    try:
        with defer_interrupts():
            child.start()
        child_end.close()
        payload = encoded({"data": data})
        if time.monotonic() >= deadline:
            raise TimeoutError()
        parent.send_bytes(payload)
        child.join(max(0, deadline - time.monotonic()))
        if child.is_alive() or time.monotonic() >= deadline:
            raise TimeoutError()
        require(child.exitcode == 0)
        value = decoded(parent.recv_bytes(1024))
        require(value)
        try:
            parent.recv_bytes(1024)
        except EOFError:
            return value
        raise ValueError("duplicate_result")
    finally:
        with defer_interrupts():
            if child.pid is not None:
                if child.is_alive():
                    child.kill()
                child.join()
            child_end.close()
            parent.close()


def interrupt(*_: Any) -> None:
    raise TimeoutError()


def conservative_clock() -> Callable[[], float]:
    start, monotonic = time.time(), time.monotonic()

    def clock() -> float:
        wall, elapsed = time.time(), start + (time.monotonic() - monotonic)
        require(abs(wall - elapsed) < 1)
        return max(wall, elapsed)

    return clock


@contextmanager
def alarm(deadline: float, clock: Callable[[], float]) -> Iterator[None]:
    # Linux job only: interrupt socket waits even when GitHub or the controller goes away.
    previous = signal.signal(signal.SIGALRM, interrupt)
    terminate = signal.signal(signal.SIGTERM, interrupt)
    try:
        remaining = deadline - clock()
        require(remaining > 0)
        signal.setitimer(signal.ITIMER_REAL, remaining)
        try:
            yield
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    finally:
        signal.signal(signal.SIGALRM, previous)
        signal.signal(signal.SIGTERM, terminate)


def smoke(binding: Record, message: Message) -> Record:
    limits = decoded(os.environ["WORKLOAD_LIMITS"])
    schedule = decoded(os.environ["SCHEDULE"])
    worker.smoke_limit(binding["release"], limits, schedule)
    clock = conservative_clock()
    start = clock()
    deadline = min(
        binding["deadline"] - schedule["cancellation_margin_seconds"],
        start + schedule["evaluation_seconds"],
        start + limits["time_budget"],
        start + limits["maxima"]["seconds_per_case"],
    )
    with alarm(deadline, clock):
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

        def cleanup(operation: str, body: Record) -> Record:
            # The work alarm may already have fired. Only a single signed
            # settlement may run while unwinding, never another provider call.
            require(operation == "settle")
            with alarm(time.monotonic() + 5, time.monotonic):
                return message(operation, body)

        client = worker.Client(message, send, clock, deadline, cleanup=cleanup)
        data = {kind: client.call(kind, body) for kind, body in worker.payloads().items()}
        client.check()
        checks = bounded_score(worker.score, data, deadline - clock())
        client.check()
        return checks


def await_challenge(signer: Signer, request: Message, clock: Callable[[], float]) -> Record:
    started = clock()
    waiting = {"status": "waiting_for_start"}
    challenge = request("claim", signer.identity)
    if challenge == waiting:
        budget = decoded(os.environ["SCHEDULE"])["startup_seconds"]
        require(type(budget) is int and 0 < budget <= 1800)
        deadline = started + budget
        with alarm(deadline, clock):
            while challenge == waiting:
                remaining = deadline - clock()
                require(remaining > 0)
                time.sleep(min(1, remaining))
                require(clock() < deadline)
                challenge = request("claim", signer.identity)
        require(clock() < deadline)
    return challenge


def run(name: str, request: Message, evaluate: Callable[[Record, Message], Record]) -> int:
    binding = None
    try:
        clock = conservative_clock()
        require(re.fullmatch("[a-z0-9-]{1,128}", name))
        signer = Signer(name)
        challenge = await_challenge(signer, request, clock)
        require(challenge["host_id"].endswith("/executions/" + name))
        candidate = challenge["binding"]
        require(
            candidate["release"] == decoded(os.environ["RELEASE"])
            and candidate["fingerprint"] == os.environ["SIZING_FINGERPRINT"]
            and candidate["requested_at"] <= clock() < candidate["deadline"]
            and candidate["deadline"] == candidate["requested_at"] + 1800
        )
        confirmed = request("claim", signer.prove(challenge))
        require(confirmed == {"binding": candidate, "fence": challenge["fence"]})
        binding = confirmed["binding"]
        require(clock() < binding["deadline"])

        def message(operation: str, body: Record) -> Record:
            return request(operation, signer.message(operation, body))

        deadline = binding["deadline"]

        def check() -> None:
            require(clock() < deadline)

        checks = evaluate(binding, message)
        with alarm(deadline, clock), receipt_guard.set(check):
            receipt = result(binding, confirmed["fence"], checks)
            signed = signer.message("receipt", receipt)
            check()
            require(request("receipt", signed) == {"ok": True})
        check()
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
