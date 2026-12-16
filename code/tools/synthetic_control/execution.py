"""Joint verdict and independent reconciliation of the one named job execution."""

import time
from datetime import datetime

from synthetic_control.admission import Controller, account, idle, signal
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
    control.live(run)
    run["receipt"] = digest(body)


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
        if run["status"] == "pending":
            run["status"] = "fail"
            run["decided_at"] = min(control.now(), run["stop_at"])
        run["cleanup"] = "quarantined"
        if run["host_id"]:
            run["stop_intent"] = True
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


def observe(control: Controller, binding: Record) -> Record:
    state, _ = control.read()
    run = state["run"]
    require(run["binding"] == binding)
    control.live(run)
    props = control.named(run)
    if props["status"] in ("Failed", "Stopped"):
        revoke(control, binding)
        return summary(binding, "fail")
    control.live(run)
    if run["receipt"] and props["status"] in ("Running", "Succeeded"):
        return {"status": "pending", "projection": summary(binding, "pass")}
    return {"status": "pending", "execution_ref": binding["execution_ref"]}


def confirm(control: Controller, binding: Record, body: Record) -> Record:
    projection = summary(binding, "pass")
    require(body == {"projection": digest(projection)})
    state, tag = control.read()
    run = state["run"]
    require(
        run["binding"] == binding
        and run["receipt"]
        and not run["pending_calls"]
        and not run.get("confirmation")
    )
    control.live(run)
    props = control.named(run)
    require(props["status"] in ("Running", "Succeeded"))
    # The write consuming confirmation must *finish* in time. A lost reply or
    # deadline between writes leaves a non-replayable pending decision, never a pass.
    previous = digest(run)
    run["confirmation"] = body["projection"]
    control.live(run)
    control.write_run(state, tag, previous)
    checked, tag = control.read()
    require(checked["run"] == run)
    control.live(run)
    # Never write an unconditional pass using a timestamp sampled before I/O.
    checked["run"]["decision"] = body["projection"]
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


def reconcile(control: Controller) -> None:
    state, tag = control.read()
    if idle(state):
        return
    run = state["run"]
    binding = run["binding"]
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

    if not run["host_id"] or run["pending_calls"]:
        outstanding()
        return
    uncertain = False
    try:
        props = control.named(run)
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
                state, _ = control.read()
                metrics = usage.read(tick)
                if not idle(state):
                    binding = state["run"]["binding"]
                    ref = binding["execution_ref"]
                    account(state, control.sizing["cost_controls"], control.now())
                    metrics["period_exposure"] = state["exposure"]
                    if state["run"]["status"] == "pending":
                        metrics["elapsed_seconds"] = control.now() - binding["requested_at"]
                emit("controller", "health", ref, **metrics)
                next_sample = tick + 60
        except Exception as error:
            emit(
                "controller",
                "throttled" if isinstance(error, Throttled) else "dependency_failure",
                ref,
            )
        time.sleep(1)
