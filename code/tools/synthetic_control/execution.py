"""Joint verdict and independent reconciliation of the one named job execution."""

import time
from datetime import datetime

from synthetic_control.admission import (
    Controller,
    PendingStart,
    Unproven,
    account,
    execution_id,
    has_operation,
    idle,
    joint_decision,
    signal,
)
from synthetic_protocol import (
    PreconditionFailed,
    Record,
    Throttled,
    Usage,
    digest,
    emit,
    encoded,
    reference,
    require,
    summary,
)

TERMINAL = ("Succeeded", "Failed", "Stopped")


def finish(control: Controller, run: Record, operation: str, body: Record) -> None:
    """Called inside the claim signature/sequence and ETag transaction."""
    if operation == "settle":
        require(
            set(body) == {"operation_id", "outcome"}
            and body["outcome"] in ("completed", "unsent", "cancelled")
            and body["operation_id"] in run["pending_calls"]
        )
        kind = run["pending_calls"].pop(body["operation_id"])
        sent = run.pop("sending", None)
        if body["outcome"] == "completed":
            require(sent == body["operation_id"])
        if (
            body["outcome"] == "completed"
            and run["status"] == "pending"
            and control.now() < run["stop_at"]
            and control.owns_start(run)
        ):
            counts = run.setdefault("completed", {})
            counts[kind] = counts.get(kind, 0) + 1
        else:
            run["incomplete"] = True
        return
    binding = run["binding"]
    release = binding["release"]
    calls = release["expected_calls"]
    counts = release["expected_counts"]
    require(
        release["profile"] == "suite"
        or (
            release["profile"] == "smoke"
            and counts == {"cases": 1, "checks": 3}
            and calls == {"model": 1, "detection": 1, "pii": 1}
        )
    )
    expected = {
        "binding": binding,
        "fence": run["fence"],
        "fixture_hash": release["fixture_hash"],
        "model_version": release["model_version"],
        "counts": counts,
        "checks": {"model": True, "detection": True, "pii": True},
        "complete": True,
        "verdict": "pass",
    }
    require(
        operation == "receipt"
        and not run["pending_calls"]
        and not run["receipt"]
        and not run.get("incomplete")
        and run.get("completed") == calls
        and run["model_calls"] == calls["model"] == control.sizing["schedule"]["model_calls"]
        and encoded(body) == encoded(expected)
    )
    received = control.event_time()
    control.live(run)
    run["receipt"] = digest(body)
    run["receipt_at"] = received


def fail(run: Record, now: float) -> None:
    if run["status"] == "pending":
        run["status"] = "fail"
        run["decided_at"] = min(now, run["stop_at"])
    run["cleanup"] = "quarantined"
    if run["host_id"]:
        run["stop_intent"] = True


def revoke(
    control: Controller, binding: Record, host: str | None = None, *, fence: int | None = None
) -> None:
    """Record failure before Stop. A late Start response may supply the missing ID once."""
    state, tag = control.read()
    if fence is None:
        fence = state["fence"]
    for attempt in range(3):
        run = state["run"]
        require(
            not idle(state)
            and state["fence"] == fence
            and encoded(run["binding"]) == encoded(binding)
        )
        if host:
            require(
                run["host_id"] in (None, host) and host.startswith(control.job + "/executions/")
            )
            run["host_id"] = host
        fail(run, control.now())
        try:
            control.store.write(state, tag)
            break
        except PreconditionFailed:
            if attempt == 2:
                raise
            # Recompute against any claim or reservation that committed first.
            state, tag = control.read()
    if run["status"] == "fail":
        signal(run, "failure", elapsed_seconds=run["decided_at"] - binding["requested_at"])
    signal(run, "quarantine")
    if stop_due(control, run):
        deliver_stop(control, run)


def stop_due(control: Controller, run: Record) -> bool:
    if not run.get("host_id"):
        return False
    if has_operation(run) and (not control.intact(run) or run["operation"]["in_flight"]):
        return False
    return run.get("stop_intent") is True and (
        not run.get("stop_requested") or run.get("stop_attempt") in control.unsent_stops
    )


def deliver_stop(control: Controller, run: Record) -> None:
    host = run["host_id"]

    def before_stop() -> None:
        with control.stop_lock:
            state, tag = control.read()
            current = state["run"]
            require(
                not idle(state)
                and state["fence"] == run["fence"]
                and current["binding"] == run["binding"]
                and current["host_id"] == host
                and stop_due(control, current)
            )
            attempt = reference()
            previous = control.unsent_stops
            last_attempt = current.get("stop_attempt")
            current.update(stop_requested=True, stop_attempt=attempt)
            # If the checkpoint raises here, the headers cannot have been sent.
            control.unsent_stops = previous.intersection((last_attempt,)) | {attempt}
            try:
                control.store.write(state, tag)
            except PreconditionFailed:
                control.unsent_stops = previous
                raise
            else:
                control.unsent_stops = set()

    control.arm("POST", host + "/stop", before_stop=before_stop)


def timestamp(value: str) -> float:
    instant = datetime.fromisoformat(value)
    require(instant.tzinfo is not None)
    return instant.timestamp()


def termination(run: Record, props: Record, now: float) -> float:
    """An acknowledgement, one missing exit or contradictory timestamps prove nothing."""
    status = props.get("status")
    require(status in TERMINAL and props.get("endTime") and props.get("startTime"))
    start, end = timestamp(props["startTime"]), timestamp(props["endTime"])
    require(run["binding"]["requested_at"] <= start <= end <= now)
    replicas = props.get("detailedStatus", {}).get("replicas", [])
    require(
        len(replicas) == 1 and replicas[0]["name"].startswith(run["host_id"].split("/")[-1] + "-")
    )
    containers = replicas[0].get("containers", [])
    require(len(containers) == 1)
    exit_info = containers[0]
    require(
        exit_info["name"] == props["template"]["containers"][0]["name"]
        and type(exit_info.get("code")) is int
        and exit_info["status"] == status
        and (exit_info["code"] == 0) == (status == "Succeeded")
    )
    return end


def successful_exit(run: Record, props: Record, now: float) -> tuple[float, str]:
    end = termination(run, props, now)
    require(
        props["status"] == "Succeeded"
        and run["claim"]
        and run["receipt"]
        and not run["pending_calls"]
        and timestamp(props["startTime"]) <= run["receipt_at"] <= end < run["stop_at"]
    )
    proof = digest(
        [
            run["binding"],
            run["fence"],
            run["host_id"],
            run["receipt"],
            run["receipt_at"],
            props["startTime"],
            props["endTime"],
            props["detailedStatus"]["replicas"],
        ]
    )
    if "terminal_proof" in run:
        require(run["terminal_proof"] == proof and run["terminated_at"] == end)
    return end, proof


def observe(control: Controller, binding: Record) -> Record:
    state, tag = control.read()
    run = state["run"]
    require(run["binding"] == binding and not run.get("confirmation"))
    control.live(run)
    pending = {"status": "pending", "execution_ref": binding["execution_ref"]}
    if not run["host_id"]:
        return pending
    try:
        props = control.named(run)
        control.live(run)
        require(props["status"] not in ("Failed", "Stopped"))
        if not run["receipt"] or props["status"] != "Succeeded":
            require("terminal_proof" not in run)
            return pending
        end, proof = successful_exit(run, props, control.now())
    except KeyError, TypeError, IndexError, ValueError, OSError, Throttled:
        revoke(control, binding, fence=run["fence"])
        return summary(binding, "fail")
    previous = digest(run)
    run.update(terminal_proof=proof, terminated_at=end)
    control.live(run)
    control.write_run(state, tag, previous)
    current, _ = control.read()
    require(current["run"] == run)
    control.live(run)
    return {"status": "pending", "projection": summary(binding, "pass")}


def confirm(control: Controller, binding: Record, body: Record) -> Record:
    projection = summary(binding, "pass")
    require(body == {"projection": digest(projection)})
    state, tag = control.read()
    run = state["run"]
    require(
        run["binding"] == binding
        and run["receipt"]
        and run.get("terminal_proof")
        and not run["pending_calls"]
        and not run.get("confirmation")
    )
    control.live(run)
    # The write consuming confirmation must *finish* in time. A lost reply or
    # deadline between writes leaves a non-replayable pending decision, never a pass.
    previous = digest(run)
    run["confirmation"] = body["projection"]
    control.live(run)
    control.write_run(state, tag, previous)
    checked, tag = control.read()
    require(checked["run"] == run)
    control.live(run)
    try:
        props = control.named(run)
        successful_exit(run, props, control.now())
    except KeyError, TypeError, IndexError, ValueError, OSError, Throttled:
        revoke(control, binding, fence=run["fence"])
        raise ValueError("synthetic_terminal_unverified") from None
    # Never write an unconditional pass using a timestamp sampled before I/O.
    checked["run"]["decision"] = joint_decision(run)
    checked["run"]["decision_requested_at"] = control.now()
    control.live(run)
    control.write_run(checked, tag, digest(run))
    saved, _ = control.read()
    decision = saved["run"]
    require(
        decision["binding"] == binding
        and decision["status"] == "pass"
        and control.now() < run["stop_at"]
    )
    signal(run, "completed", elapsed_seconds=decision["decided_at"] - binding["requested_at"])
    return projection


def complete_read(
    control: Controller, reserved: Record, result: PendingStart | Record | None
) -> None:
    """Commit one observation against its reservation, not the pre-I/O ETag."""
    for attempt in range(3):
        state, tag = control.read()
        run = state["run"]
        if (
            idle(state)
            or state["fence"] != reserved["fence"]
            or not control.intact(run)
            or run["operation"]["handle"] != reserved["operation"]["handle"]
            or encoded(run["binding"]) != encoded(reserved["binding"])
        ):
            return
        operation = run["operation"]
        now = control.now()
        expired = now >= operation["cutoff"] or (
            operation["in_flight"] is not None and now > operation["in_flight"]["until"]
        )
        host = None
        if isinstance(result, dict):
            try:
                host = execution_id(control.job, result)
            except KeyError, TypeError, ValueError:
                result = None
        if run.get("uncertain") and (not host or run["host_id"]):
            return
        if run["host_id"]:
            if run["host_id"] == host:
                return
            run["uncertain"] = True
        elif not operation["in_flight"] or run["operation_digest"] != reserved["operation_digest"]:
            return
        elif host is not None:
            # A matching late reply can identify a Stop target, never clear uncertainty.
            run["host_id"] = host
            operation["in_flight"] = None
        elif (
            isinstance(result, PendingStart)
            and not expired
            and result.handle == operation["handle"]
            and operation["attempts"] < 12
            and now + result.wait < operation["cutoff"]
        ):
            operation.update(in_flight=None, next=now + result.wait)
        else:
            run["uncertain"] = True
        if (
            expired
            or run.get("uncertain")
            or run["status"] == "fail"
            or run["start_owner"] != control.owner
            or now >= operation["startup"]
        ):
            fail(run, now)
        try:
            control.write_operation(state, tag)
        except PreconditionFailed:
            if attempt == 2:
                raise
            continue
        if run["status"] == "fail":
            signal(run, "quarantine")
        return


def poll_start(control: Controller, state: Record, tag: object) -> None:
    """One monitor tick: no retries, no caller-driven observation, no new Start."""
    run = state["run"]
    observer = control.offline
    now = control.now()
    if (
        not control.intact(run)
        or (observer is None and not run["host_id"])
        or (
            run["start_owner"] == control.owner and control.operation_ack != run["operation_digest"]
        )
    ):
        if not run.get("uncertain"):
            run["uncertain"] = True
            fail(run, now)
            control.store.write(state, tag)
            signal(run, "quarantine")
        return
    operation = run["operation"]
    if run["status"] == "pending" and (
        observer is None
        or run["start_owner"] != control.owner
        or (not run["claim"] and now >= operation["startup"])
    ):
        revoke(control, run["binding"], fence=run["fence"])
        state, tag = control.read()
        if (
            state["fence"] != run["fence"]
            or state["run"]["operation_digest"] != run["operation_digest"]
        ):
            return
        run = state["run"]
        operation = run["operation"]
        now = control.now()
    if run["host_id"] or run.get("uncertain") or observer is None:
        return
    if operation["in_flight"] or now >= operation["cutoff"] or operation["attempts"] >= 12:
        run["uncertain"] = True
        fail(run, now)
        control.store.write(state, tag)
        signal(run, "quarantine")
        return
    if now < operation["next"]:
        return
    operation["attempts"] += 1
    operation["in_flight"] = {"id": reference(), "until": min(now + 5, operation["cutoff"])}
    control.write_operation(state, tag)
    current, _ = control.read()
    if (
        current["fence"] != run["fence"]
        or not control.intact(current["run"])
        or current["run"]["operation_digest"] != run["operation_digest"]
        or current["run"].get("uncertain")
    ):
        return
    remaining = operation["in_flight"]["until"] - control.now()
    result = None
    if 0 < remaining <= 5:
        try:
            result = observer.read(control.job, operation["handle"], remaining)
        except TimeoutError, ValueError, OSError, Throttled:
            signal(run, "dependency_failure")
    complete_read(control, run, result)


def reconcile(control: Controller) -> None:
    # A visible binding may still be waiting for its write acknowledgement.
    # Defer that tick, but never block cancellation or hold this lock across a poll.
    if not control.start_publication.acquire(blocking=False):
        return
    try:
        state, tag = control.read()
    except Unproven as error:
        # A recovered process alerts once per unproven state and never writes, polls or stops.
        if error.run is not None and control.escalated != error.state_digest:
            control.escalated = error.state_digest
            signal(error.run, "quarantine")
        return
    finally:
        control.start_publication.release()
    if idle(state):
        return
    run = state["run"]
    binding = run["binding"]
    if has_operation(run):
        poll_start(control, state, tag)
        state, tag = control.read()
        if idle(state) or state["fence"] != run["fence"]:
            return
        run = state["run"]
    elif run["status"] == "pending" and not control.owns_start(run):
        revoke(control, binding, fence=run["fence"])
        return
    if run["status"] == "pending" and control.now() < run["stop_at"]:
        if not state["frozen"] and not account(
            state, control.sizing["cost_controls"], control.now()
        ):
            control.store.write(state, tag)
            signal(run, "failure", period_exposure=state["exposure"])
        return
    if run["status"] == "pending" or (
        run["status"] == "fail"
        and run["host_id"]
        and not run.get("stop_intent")
        and not run.get("stop_requested")
    ):
        revoke(control, binding, fence=run["fence"])
        state, tag = control.read()
        run = state["run"]
        require(run["binding"] == binding and run["status"] == "fail")
    elif stop_due(control, run):
        deliver_stop(control, run)
        state, tag = control.read()
        run = state["run"]
        require(run["binding"] == binding)
    limits = control.sizing["cost_controls"]

    def outstanding(*, quarantine: bool = False) -> None:
        changed = quarantine and run["cleanup"] != "quarantined"
        if changed:
            run["cleanup"] = "quarantined"
        breach = not state["frozen"] and not account(state, limits, control.now())
        if breach or changed:
            control.store.write(state, tag)
            signal(run, "quarantine", period_exposure=state["exposure"])

    if not run["host_id"] or run["pending_calls"] or run.get("uncertain"):
        outstanding()
        return
    uncertain = False
    try:
        props = control.named(run)
        if run.get("terminal_proof"):
            end, _ = successful_exit(run, props, control.now())
        else:
            end = termination(run, props, control.now()) if props["status"] in TERMINAL else None
    except Exception as error:
        signal(run, "throttled" if isinstance(error, Throttled) else "dependency_failure")
        uncertain = True
        end = None
    if end is None:
        if control.now() >= run["stop_at"] and not run.get("stop_requested"):
            revoke(control, binding, fence=run["fence"])
        else:
            outstanding(quarantine=uncertain)
        return
    run.update(cleanup="confirmed", terminated_at=end)
    if not account(state, limits, control.now()):
        signal(run, "failure", period_exposure=state["exposure"])
    control.store.write(state, tag)


def monitor(control: Controller) -> None:
    """Always-on reconciliation, including recovery. Never relaunch or grant work here."""
    usage = Usage()
    next_sample = 0.0
    while True:
        ref = "control"
        try:
            reconcile(control)
            tick = time.monotonic()
            if tick >= next_sample:
                state, tag = control.read()
                metrics = usage.read(tick)
                if not idle(state):
                    binding = state["run"]["binding"]
                    ref = binding["execution_ref"]
                    frozen = state["frozen"]
                    if (
                        not account(state, control.sizing["cost_controls"], control.now())
                        and not frozen
                    ):
                        control.store.write(state, tag)
                        signal(state["run"], "failure", period_exposure=state["exposure"])
                    metrics["period_exposure"] = state["exposure"]
                    if state["run"]["status"] == "pending":
                        metrics["elapsed_seconds"] = control.now() - binding["requested_at"]
                emit("controller", "health", ref, **metrics)
                next_sample = tick + 60
        except Exception as error:
            if isinstance(error, Unproven):
                # Reconcile already raised the quarantine; repeat the health alert once a minute.
                next_sample = time.monotonic() + 60
            emit(
                "controller",
                "throttled" if isinstance(error, Throttled) else "dependency_failure",
                ref,
            )
        time.sleep(1)
