"""State-machine checks with an ETag store and a named ARM execution, no live resources."""

import json
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock

import pytest
from synthetic_fixtures import (
    RUN_CONTROL_SHA,
    arm_responses,
    fixed_clock,
    portable_timer,
    successful_exit,
    synthetic_environment,
)


class Store:
    def __init__(self):
        self.value = {
            "frozen": False,
            "fence": 0,
            "used": {},
            "run": None,
            "exposure": 0,
            "rate_history": [],
        }
        self.version = 1
        self.modified = None

    def read(self):
        return deepcopy(self.value), self.version, self.modified

    def write(self, value, etag):
        if etag != self.version:
            from synthetic_protocol import PreconditionFailed

            raise PreconditionFailed("conflict")
        self.value = deepcopy(value)
        self.modified = self.now()
        self.version += 1

    @staticmethod
    def lease(etag):
        return f"lease-{etag}"


SLOT = "admission/slot.json"


class Authority:
    """An honest offline witness of the latest slot version, never the slot itself."""

    def __init__(self, control, ttl=30):
        self.control, self.ttl = control, ttl
        self.pinned = None
        self.tamper = None
        self.replay = False
        self.proofs = []

    def __call__(self, challenge):
        from synthetic_protocol import digest

        if self.replay:
            return deepcopy(self.proofs[-1])
        control = self.control
        value, version = self.pinned or (control.store.value, control.store.version)
        now = control.now()
        proof = {
            "scope": {
                "deployment": digest(control.record),
                "environment": "test",
                "controller": "synthetic-controller",
                "job": control.job,
                "slot": SLOT,
                "release": digest(control.record["release"]),
            },
            "version": {"generation": version, "etag": version, "lease": f"lease-{version}"},
            "state_digest": digest(value),
            "freshness": {"challenge": challenge, "issued_at": now, "expires_at": now + self.ttl},
        }
        if self.tamper:
            self.tamper(proof)
        self.proofs.append(deepcopy(proof))
        return proof


def witness(control, authority=None):
    from synthetic_control.admission import Continuity

    return Continuity("test", "synthetic-controller", SLOT, authority or Authority(control))


@pytest.fixture
def control(monkeypatch):
    tools = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(tools))
    import synthetic_protocol as protocol
    from synthetic_control import admission
    from synthetic_evaluation import supervisor

    monkeypatch.setattr(protocol, "ACTIVATION_BLOCKERS", ())
    if not hasattr(supervisor.signal, "setitimer"):
        portable_timer(supervisor, monkeypatch)

    if not find_spec("cryptography"):
        # The tools project exercises the protocol with a signature oracle; the
        # locked container runtime exercises the very same tests with Ed25519.
        signatures = {}

        def keypair():
            key = Mock()
            public = bytes.fromhex(protocol.reference() * 2)
            key.public_key.return_value.public_bytes_raw.return_value = public

            def sign(body):
                signature = protocol.reference() * 4
                signatures[signature] = (public.hex(), body)
                return bytes.fromhex(signature)

            key.sign.side_effect = sign
            return key

        def verify(key, message):
            body = message.copy()
            signature = body.pop("signature")
            protocol.require(signatures.get(signature) == (key, protocol.encoded(body)))
            return body

        monkeypatch.setattr(protocol, "new_key", keypair)
        monkeypatch.setattr(protocol, "verify", verify)

    record = synthetic_environment()
    record["run_control_sha"] = RUN_CONTROL_SHA
    record["release"].update(
        profile="smoke",
        expected_counts={"cases": 1, "checks": 3},
        expected_calls={"model": 1, "detection": 1, "pii": 1},
    )
    arm = arm_responses()
    calls = []
    clock = [fixed_clock(420).timestamp()]
    job = arm["start"]["id"].split("/executions/")[0]
    template = deepcopy(arm["execution"]["properties"]["template"])

    def request(method, path, body=None, *, before_start=None, before_stop=None):
        if before_start:
            before_start()
        if before_stop:
            before_stop()
        calls.append((method, path, body))
        if path == job:
            return {"id": job, "properties": {"template": template}}
        if path.endswith("/start"):
            return arm["start"]
        if path.endswith("/stop"):
            return {"status": 202}
        return arm["execution"]

    controller = admission.Controller(Store(), request, job, record, lambda: clock[0])
    controller.authority = Authority(controller)
    controller.continuity = witness(controller, controller.authority)
    controller.store.now = controller.now
    controller.store.value.update(reviewed=protocol.digest(record), alerts_verified=True)
    controller.expected = {"id": job, "properties": {"template": template}}
    controller.clock = clock
    controller.calls = calls
    controller.responses = arm
    controller.binding = {
        "execution_ref": "a" * 32,
        "nonce": "b" * 32,
        "run_id": 105,
        "attempt": 1,
        "run_control_sha": RUN_CONTROL_SHA,
        "release": record["release"],
        "fingerprint": record["sizing"]["fingerprint"],
        "requested_at": int(fixed_clock().timestamp()),
        "deadline": int(fixed_clock(1800).timestamp()),
    }

    def reconcile():
        from synthetic_control import execution

        execution.reconcile(controller)

    controller.reconcile = reconcile
    return controller


@pytest.mark.parametrize("winner", ["cancel", "submit", "unrelated"])
def test_cancellation_serializes_with_reservation(control, winner, monkeypatch):
    from synthetic_control.admission import Controller

    binding = control.binding
    other = {**binding, "run_id": 106, "nonce": "e" * 32, "execution_ref": "f" * 32}
    write = control.store.write

    def race(state, tag):
        monkeypatch.setattr(control.store, "write", write)
        if winner == "cancel":
            control.cancel_dispatch(binding)
        else:
            control.start(binding if winner == "submit" else other)
        write(state, tag)

    monkeypatch.setattr(control.store, "write", race)
    if winner == "cancel":
        with pytest.raises(ValueError):
            control.start(binding)
    else:
        control.cancel_dispatch(binding)
    run = control.store.value["run"]
    if winner == "submit":
        assert run["status"] == "fail" and run["stop_delivery"] == "acknowledged"
    elif winner == "unrelated":
        assert run["binding"] == other and run["status"] == "pending"
        assert "stop_delivery" not in run
    else:
        assert run is None
        restarted = Controller(
            control.store,
            control.arm,
            control.job,
            control.record,
            control.now,
            continuity=control.continuity,
        )
        restarted.expected = control.expected
        with pytest.raises(ValueError):
            restarted.start(binding)
        assert not any(method == "POST" for method, *_ in control.calls)
    assert control.store.value["used"]["105"] == binding["deadline"]


@pytest.mark.parametrize("stage", ["host_id", "challenge", "claim", "sequence"])
def test_unrelated_cancellation_preserves_active_write(control, monkeypatch, stage):
    other = {**control.binding, "run_id": 106, "nonce": "e" * 32, "execution_ref": "f" * 32}
    write = control.store.write

    def race(state, tag):
        if state["run"][stage]:
            monkeypatch.setattr(control.store, "write", write)
            control.cancel_dispatch(other)
        write(state, tag)

    monkeypatch.setattr(control.store, "write", race)
    signer = claim(control)
    control.message("reserve", signer.message("reserve", {"kind": "model"}))
    state = control.store.value
    assert state["used"]["106"] == other["deadline"]
    assert state["run"]["host_id"] == control.responses["start"]["id"]
    assert state["run"]["status"] == "pending" and state["run"]["model_calls"] == 1
    assert [path for method, path, _ in control.calls if method == "POST"] == [
        control.job + "/start"
    ]


def test_same_run_cancellation_wins_over_claim(control, monkeypatch):
    write = control.store.write

    def race(state, tag):
        if state["run"]["claim"]:
            monkeypatch.setattr(control.store, "write", write)
            control.cancel_dispatch(control.binding)
        write(state, tag)

    monkeypatch.setattr(control.store, "write", race)
    with pytest.raises(ValueError):
        claim(control)
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["claim"] is None
    assert run["stop_delivery"] == "acknowledged"


@pytest.mark.parametrize("winner", ["claim", "reserve", "cancel", "replacement", "decision"])
def test_revocation_rechecks_concurrent_run_update(control, monkeypatch, winner):
    from synthetic_protocol import Signer

    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    signer = Signer(control.responses["start"]["name"])
    proof = signer.prove(control.challenge(signer.identity))
    if winner != "claim":
        control.claim(proof)
    write = control.store.write
    other = {**control.binding, "run_id": 106, "nonce": "e" * 32, "execution_ref": "f" * 32}

    def race(state, tag):
        monkeypatch.setattr(control.store, "write", write)
        control.cancel_dispatch(other)
        if winner == "claim":
            control.claim(proof)
        elif winner == "reserve":
            control.message("reserve", signer.message("reserve", {"kind": "model"}))
        elif winner == "cancel":
            control.cancel_dispatch(control.binding)
        else:
            latest, version = control.read()
            if winner == "replacement":
                latest["fence"] += 1
                latest["run"]["fence"] = latest["fence"]
            else:
                latest["run"].update(status="pass", decided_at=control.now(), cleanup="stopping")
            write(latest, version)
        write(state, tag)

    monkeypatch.setattr(control.store, "write", race)
    if winner == "replacement":
        with pytest.raises(ValueError):
            control.cancel_dispatch(control.binding)
        assert control.store.value["run"]["status"] == "pending"
        assert not any(path.endswith("/stop") for _, path, _ in control.calls)
        return
    control.cancel_dispatch(control.binding)
    state = control.store.value
    run = state["run"]
    assert state["used"]["106"] == other["deadline"]
    assert run["claim"] and run["status"] == ("pass" if winner == "decision" else "fail")
    assert run["cleanup"] == "quarantined" and run["stop_delivery"] == "acknowledged"
    assert list(run["pending_calls"].values()) == (["model"] if winner == "reserve" else [])
    assert [path for _, path, _ in control.calls if path.endswith("/stop")] == [
        control.responses["start"]["id"] + "/stop"
    ]
    with pytest.raises(ValueError):
        control.message("reserve", signer.message("reserve", {"kind": "detection"}))


def test_cancellation_never_retries_ambiguous_write(control, monkeypatch):
    claim(control)
    write = control.store.write

    def lost_reply(state, tag):
        write(state, tag)
        raise TimeoutError()

    attempted = Mock(side_effect=lost_reply)
    monkeypatch.setattr(control.store, "write", attempted)
    with pytest.raises(TimeoutError):
        control.cancel_dispatch(control.binding)
    attempted.assert_called_once()
    assert control.store.value["run"]["cleanup"] == "quarantined"


@pytest.mark.parametrize(
    "phase", ["before", "rejected", "zero_bytes", "lost_checkpoint", "partial", "lost_response"]
)
def test_restart_recovers_only_a_definitely_unsent_named_stop(control, monkeypatch, phase):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import PayloadNotSent, PreconditionFailed

    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    host = control.responses["start"]["id"]
    path = host + "/stop"
    arm = control.arm
    write = control.store.write

    def checkpoint(state, tag):
        monkeypatch.setattr(control.store, "write", write)
        assert state["run"]["stop_delivery"] == "possibly_sent"
        if phase == "rejected":
            raise PreconditionFailed()
        write(state, tag)
        raise TimeoutError()

    def interrupted(method, target, *, before_stop):
        assert (method, target) == ("POST", path)
        run = control.store.value["run"]
        assert run["status"] == "fail" and run["stop_intent"] and run["host_id"] == host
        assert run["stop_delivery"] == "unsent" and run["stop_attempt"]["host"] == host
        consumed.append(run["stop_attempt"]["id"])
        if phase == "before":
            raise TimeoutError()
        if phase in ("rejected", "lost_checkpoint"):
            monkeypatch.setattr(control.store, "write", checkpoint)
        before_stop()
        if phase == "zero_bytes":
            # The transport refused after the checkpoint and before any request byte.
            raise PayloadNotSent()
        control.calls.append((method, target, None))
        raise OSError() if phase == "partial" else TimeoutError()

    consumed = []
    control.arm = interrupted
    with pytest.raises(OSError if phase != "rejected" else ValueError):
        control.cancel(control.binding)
    run = control.store.value["run"]
    unsent = phase in ("before", "rejected", "zero_bytes")
    assert run["stop_delivery"] == ("unsent" if unsent else "possibly_sent")
    # Only a positive zero-byte proof replaces the consumed attempt with a fresh one.
    assert (run["stop_attempt"]["id"] != consumed[0]) == (phase == "zero_bytes")

    recovered = Controller(
        control.store, arm, control.job, control.record, control.now, continuity=control.continuity
    )
    recovered.expected = control.expected
    control.arm = arm
    for reconciler in (reconcile, lambda _: control.reconcile()):
        for _ in range(2):
            reconciler(recovered)
    # Duplicate cancellation and the same late name never reset delivery.
    control.cancel(control.binding, host)
    reconcile(recovered)
    stops = [target for method, target, _ in control.calls if method == "POST"]
    assert stops == [control.job + "/start"] + ([] if phase == "lost_checkpoint" else [path])
    run = control.store.value["run"]
    assert run["stop_delivery"] == ("acknowledged" if unsent else "possibly_sent")
    assert run["status"] == "fail" and run["cleanup"] == "quarantined" and not run["claim"]


def test_racing_reconcilers_consume_one_unsent_stop(control, monkeypatch):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import PreconditionFailed

    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    arm = control.arm

    def unavailable(*_, **__):
        raise TimeoutError()

    control.arm = unavailable
    with pytest.raises(TimeoutError):
        control.cancel(control.binding)
    control.arm = arm
    assert control.store.value["run"]["stop_delivery"] == "unsent"
    rival = Controller(
        control.store, arm, control.job, control.record, control.now, continuity=control.continuity
    )
    rival.expected = control.expected
    write = control.store.write

    def race(state, tag):
        monkeypatch.setattr(control.store, "write", write)
        # The rival read the same unsent version and consumes it first.
        reconcile(rival)
        write(state, tag)

    monkeypatch.setattr(control.store, "write", race)
    with pytest.raises(PreconditionFailed):
        control.reconcile()
    for _ in range(2):
        control.reconcile()
        reconcile(rival)
    host = control.responses["start"]["id"]
    assert [p for m, p, _ in control.calls if m == "POST"] == [
        control.job + "/start",
        host + "/stop",
    ]
    assert control.store.value["run"]["stop_delivery"] == "acknowledged"


def test_early_refusal_never_resets_a_rival_checkpoint(control):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import PayloadNotSent

    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    host = control.responses["start"]["id"]
    arm = control.arm
    rival = Controller(
        control.store, arm, control.job, control.record, control.now, continuity=control.continuity
    )
    rival.expected = control.expected

    def lost(method, target, *, before_stop):
        before_stop()
        control.calls.append((method, target, None))
        raise TimeoutError()

    def refused(method, target, *, before_stop):
        consumed.append(control.store.value["run"]["stop_attempt"]["id"])
        # The rival commits its checkpoint and transmits before this writer reaches its own.
        rival.arm = lost
        with pytest.raises(TimeoutError):
            reconcile(rival)
        raise PayloadNotSent()

    consumed = []
    control.arm = refused
    with pytest.raises(PayloadNotSent):
        control.cancel(control.binding)
    control.arm = rival.arm = arm
    run = control.store.value["run"]
    assert run["stop_delivery"] == "possibly_sent" and run["stop_attempt"]["id"] == consumed[0]
    for _ in range(2):
        control.reconcile()
        reconcile(rival)
    stops = [p for m, p, _ in control.calls if m == "POST"]
    assert stops == [control.job + "/start", host + "/stop"]
    assert control.store.value["run"]["stop_delivery"] == "possibly_sent"


@pytest.mark.parametrize("fault", ["missing", "delivery", "host", "fence", "owner", "binding"])
def test_inconsistent_stop_checkpoint_never_proves_unsent(control, fault):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile

    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    arm = control.arm

    def unavailable(*_, **__):
        raise TimeoutError()

    control.arm = unavailable
    with pytest.raises(TimeoutError):
        control.cancel(control.binding)
    control.arm = arm
    run = control.store.value["run"]
    if fault == "missing":
        del run["stop_attempt"]
    elif fault == "delivery":
        del run["stop_delivery"]
    elif fault == "binding":
        run["stop_attempt"]["binding"] = "0" * 64
    else:
        run["stop_attempt"][fault] = {"host": run["host_id"] + "-other", "fence": 2}.get(
            fault, "rival"
        )
    recovered = Controller(
        control.store, arm, control.job, control.record, control.now, continuity=control.continuity
    )
    recovered.expected = control.expected
    for _ in range(2):
        reconcile(recovered)
        control.reconcile()
    control.cancel(control.binding)
    assert not any(path.endswith("/stop") for _, path, _ in control.calls)
    assert control.store.value["run"]["cleanup"] == "quarantined"


def test_expired_or_mismatched_cancellation_cannot_revoke(control):
    control.start(control.binding)
    before = control.store.read()
    for change in ({"nonce": "c" * 32}, {"attempt": 2}, {"unexpected": 1}):
        with pytest.raises(ValueError):
            control.cancel_dispatch({**control.binding, **change})
    control.clock[0] = control.binding["deadline"]
    with pytest.raises(ValueError):
        control.cancel_dispatch(control.binding)
    assert control.store.read() == before


def test_no_launch_overrides_or_replay(control):
    with pytest.raises(ValueError):
        control.start({**control.binding, "override": "other"})
    with pytest.raises(ValueError):
        control.start(
            {**control.binding, "run_control_sha": control.binding["release"]["control_sha"]}
        )
    assert not control.calls
    control.start(control.binding)
    assert [item for item in control.calls if item[0] == "POST"] == [
        ("POST", control.job + "/start", None)
    ]
    with pytest.raises(ValueError):
        control.start(control.binding)
    assert control.store.value["run"]["stop_at"] == control.binding["deadline"]


def test_terminal_host_without_receipt_never_releases_a_pending_run(control):
    from synthetic_control.admission import idle

    control.start(control.binding)
    control.clock[0] = fixed_clock(541).timestamp()
    control.reconcile()
    assert not idle(control.store.value)
    incomplete = deepcopy(control.store.value)
    incomplete["run"].update(status="pending", cleanup="confirmed")
    assert not idle(incomplete)
    control.clock[0] = control.binding["deadline"]
    control.reconcile()
    assert control.store.value["run"]["status"] == "fail"
    assert idle(control.store.value)


def test_missing_completion_deadline_includes_queue_time(control, capsys):
    binding = control.binding
    assert control.now() == fixed_clock(420).timestamp()
    control.start(binding)
    admission = json.loads(capsys.readouterr().out)
    assert admission["service"] == "synthetic-controller"
    assert admission["event"] == "admitted"
    assert admission["execution_ref"] == binding["execution_ref"]
    deadline = admission["deadline_unix"]
    assert deadline == binding["requested_at"] + 1800 == control.store.value["run"]["stop_at"]
    assert deadline - control.now() == 1380
    assert not ({"binding", "nonce", "release", "fixture", "output"} & admission.keys())

    control.responses["execution"]["properties"]["status"] = "Running"
    for second, status in ((1799, "pending"), (1800, "fail")):
        control.clock[0] = fixed_clock(second).timestamp()
        control.reconcile()
        assert (deadline <= control.now()) == (status == "fail")
        assert control.store.value["run"]["status"] == status


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_rolling_cost_survives_restart_and_rotation(control, offset, capsys):
    from synthetic_control.admission import Controller
    from synthetic_protocol import digest

    limits = control.sizing["cost_controls"]
    limits.update(period_hours=2, alert_threshold=0.88)
    control.store.value["reviewed"] = digest(control.record)
    control.start(control.binding)
    control.cancel(control.binding)
    control.clock[0] += 7200 + offset
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "confirmed"

    record = deepcopy(control.record)
    record["release"]["source_sha"] = "d" * 40
    control.store.value["reviewed"] = digest(record)
    restarted = Controller(control.store, control.arm, control.job, record, control.now)
    restarted.continuity = witness(restarted)
    restarted.expected = control.expected
    now = int(control.now())
    binding = {
        **control.binding,
        "release": record["release"],
        "run_id": 106,
        "nonce": "c" * 32,
        "execution_ref": "d" * 32,
        "requested_at": now,
        "deadline": now + 1800,
    }
    if offset < 0:
        with pytest.raises(ValueError, match="synthetic_cost_freeze"):
            restarted.start(binding)
        event = json.loads(capsys.readouterr().out.splitlines()[-1])
        assert event["period_exposure"] == 0.88
        assert control.store.value["frozen"]
        control.clock[0] += 2
        with pytest.raises(ValueError):
            restarted.start(binding)
    else:
        restarted.start(binding)
        assert control.store.value["exposure"] == 0.44
        assert len(control.store.value["charges"]) == 1


@pytest.mark.parametrize("kind,rate", [("model", "r"), ("detection", "d"), ("pii", "p")])
@pytest.mark.parametrize("window,rpm", [(60, 1), (1, 3)])
def test_call_rate_survives_consecutive_runs_and_release_rotation(control, kind, rate, window, rpm):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import digest

    control.sizing["workloads"]["ci"][rate] = rpm
    control.store.value["reviewed"] = digest(control.record)
    signer = claim(control)
    reservation = control.message("reserve", signer.message("reserve", {"kind": kind}))
    operation = {"operation_id": reservation["operation_id"]}
    control.clock[0] += 5  # Transmission can occur well after the reservation.
    control.message("check", signer.message("check", operation))
    control.message("settle", signer.message("settle", {**operation, "outcome": "completed"}))
    control.cancel(control.binding)
    control.responses["execution"]["properties"]["endTime"] = fixed_clock(425).isoformat()
    reconcile(control)
    assert control.store.value["run"]["cleanup"] == "confirmed"

    record = deepcopy(control.record)
    record["release"]["source_sha"] = "d" * 40
    control.store.value["reviewed"] = digest(record)
    restarted = Controller(control.store, control.arm, control.job, record, control.now)
    restarted.continuity = witness(restarted)
    restarted.expected = control.expected
    restarted.responses = control.responses
    control.clock[0] += window - 0.25
    now = int(control.now())
    restarted.binding = {
        **control.binding,
        "release": record["release"],
        "run_id": 106,
        "nonce": "c" * 32,
        "execution_ref": "d" * 32,
        "requested_at": now,
        "deadline": now + 1800,
    }
    signer = claim(restarted)
    message = signer.message("reserve", {"kind": kind})
    with pytest.raises(ValueError):
        restarted.message("reserve", message)
    assert not control.store.value["run"]["pending_calls"]
    control.clock[0] += 0.25
    assert restarted.message("reserve", message)["ordinal"] == 1


@pytest.mark.parametrize("elapsed", [30, 120, 480, 1800])
def test_residual_starts_after_original_priced_interval(control, elapsed):
    control.start(control.binding)
    control.cancel(control.binding)
    control.sizing["schedule"]["evaluation_seconds"] = 600
    control.sizing["cost_controls"]["residual_per_hour"] = 15
    props = control.responses["execution"]["properties"]
    props["endTime"] = fixed_clock(420 + elapsed).isoformat()
    control.clock[0] += elapsed + 90
    control.reconcile()
    control.reconcile()
    state = control.store.value
    assert state["run"]["cleanup"] == "confirmed"
    expected = 0.44 + max(0, elapsed - 120) * 5.9 / 3600
    assert state["exposure"] == pytest.approx(expected)
    assert sum(amount for _, amount in state["charges"]) == pytest.approx(expected)


@pytest.mark.parametrize("cancelled", [True, False])
def test_pending_cost_freezes_before_deadline(control, cancelled):
    from synthetic_protocol import digest

    control.sizing["cost_controls"]["alert_threshold"] = 1.03
    control.store.value["reviewed"] = digest(control.record)
    control.start(control.binding)
    control.store.value["run"]["pending_calls"] = {"a" * 32: "model"}
    if cancelled:
        control.cancel(control.binding)
    control.clock[0] += 480
    assert control.now() < control.binding["deadline"]
    control.reconcile()
    state = control.store.value
    assert state["frozen"] and state["run"]["cleanup"] != "confirmed"
    assert state["exposure"] == pytest.approx(1.03)
    assert len(state["charges"]) == 1


@pytest.mark.parametrize("conflict", [False, True])
def test_monitor_persists_threshold_crossed_between_reconcile_and_sample(
    control, monkeypatch, conflict
):
    from synthetic_control import execution
    from synthetic_protocol import digest

    control.sizing["cost_controls"]["alert_threshold"] = 1.03
    control.store.value["reviewed"] = digest(control.record)
    control.start(control.binding)
    control.clock[0] += 479
    control.responses["execution"]["properties"]["status"] = "Running"

    def sample(*_):
        control.clock[0] += 1
        if conflict:
            control.cancel(control.binding)
        return {}

    monkeypatch.setattr(execution.Usage, "read", sample)
    monkeypatch.setattr(execution.time, "sleep", Mock(side_effect=StopIteration))
    with pytest.raises(StopIteration):
        execution.monitor(control)
    state, _, _ = control.store.read()
    if conflict:
        assert state["run"]["status"] == "fail"
        assert state["run"]["stop_delivery"] == "acknowledged"
        control.reconcile()
        assert control.store.value["frozen"]
        return
    assert state["frozen"] and state["exposure"] == pytest.approx(1.03)
    assert state["run"]["status"] == "pending" and len(state["charges"]) == 1


def test_unsettled_cost_never_ages_out(control, capsys):
    control.start(control.binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    control.clock[0] += 25 * 3600
    control.reconcile()
    state = control.store.value
    assert state["frozen"] and state["run"]["cleanup"] == "quarantined"
    assert state["exposure"] >= 0.44 + 24 * 5.9
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert any(e.get("period_exposure", 0) >= 10 for e in events)
    with pytest.raises(ValueError):
        control.maintenance("unfreeze")


@pytest.mark.parametrize(
    "fault", ["stale", "lost", "async", "wrong_id", "digest", "sidecar", "cost"]
)
def test_closes_admission_on_uncertainty(control, fault):
    if fault == "stale":
        control.store.write = lambda *_: (_ for _ in ()).throw(ValueError("conflict"))
    elif fault == "lost":
        control.store.value = None
    elif fault == "async":
        control.responses["start"] = {"status": 202}
    elif fault == "wrong_id":
        control.responses["execution"]["id"] += "-other"
    elif fault == "digest":
        control.responses["execution"]["properties"]["template"]["containers"][0]["image"] = "tag"
    elif fault == "sidecar":
        control.responses["execution"]["properties"]["template"]["containers"].append({})
    elif fault == "cost":
        control.store.value["exposure"] = 100
    with pytest.raises(ValueError):
        control.start(control.binding)
    if fault in ("lost", "stale", "cost"):
        assert not any(method == "POST" for method, *_ in control.calls)
    else:
        assert control.store.value["run"]["status"] == "fail"
        with pytest.raises(ValueError):
            control.maintenance("freeze")
    if fault == "cost":
        assert control.store.value["frozen"]


def claim(control):
    from synthetic_protocol import Signer

    control.start(control.binding)
    props = control.responses["execution"]["properties"]
    props["status"] = "Running"
    signer = Signer(control.responses["start"]["name"])
    challenge = control.challenge(signer.identity)
    control.claim(signer.prove(challenge))
    props["status"] = "Succeeded"
    return signer


def test_one_challenge_and_only_claim_key_can_send(control):
    signer = claim(control)
    from synthetic_protocol import Signer

    rival = Signer(signer.identity["name"])
    for identity in (signer.identity, rival.identity):
        with pytest.raises(ValueError):
            control.challenge(identity)
    message = signer.message("reserve", {"kind": "model"})
    with pytest.raises(ValueError):
        control.message("reserve", {**message, "signature": "0" * 128})
    control.message("reserve", message)
    with pytest.raises(ValueError):
        control.message("reserve", message)
    assert control.store.value["run"]["model_calls"] == 1


@pytest.mark.parametrize("expires", [False, True])
def test_supervisor_waits_for_start_bookkeeping_before_claiming(control, monkeypatch, expires):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from synthetic_evaluation import supervisor

    binding = control.binding
    name = control.responses["start"]["name"]
    control.responses["execution"]["properties"]["status"] = "Running"
    monkeypatch.setenv("RELEASE", json.dumps(binding["release"]))
    monkeypatch.setenv("SIZING_FINGERPRINT", binding["fingerprint"])
    monkeypatch.setenv("SCHEDULE", json.dumps(control.sizing["schedule"]))
    monkeypatch.setattr(supervisor, "conservative_clock", lambda: control.now)
    entered, finish = Event(), Event()
    arm = control.arm

    def delayed_arm(method, path, **kwargs):
        response = arm(method, path, **kwargs)
        if path.endswith("/start"):
            entered.set()
            assert finish.wait(5)
        return response

    control.arm = delayed_arm
    stages = []

    def request(operation, body):
        if operation == "receipt":
            assert body["body"]["binding"] == binding
            stages.append("receipt")
            return {"ok": True}
        if "signature" in body:
            stages.append("claim")
            return control.claim(body)
        stages.append("challenge")
        return control.challenge(body)

    def evaluate(authorized, _):
        assert authorized == binding and control.store.value["run"]["claim"]
        stages.append("evaluate")
        return {"model": True, "pii": True, "detection": True}

    with ThreadPoolExecutor(1) as pool:
        started = pool.submit(control.start, binding)

        def finish_start(_):
            assert control.store.value["run"]["host_id"] is None
            assert control.store.value["run"]["challenge"] is None
            finish.set()
            started.result(timeout=5)
            if expires:
                control.clock[0] += control.sizing["schedule"]["startup_seconds"]

        monkeypatch.setattr(supervisor.time, "sleep", finish_start)
        try:
            assert entered.wait(5)
            assert supervisor.run(name, request, evaluate) == int(expires)
        finally:
            finish.set()
    if expires:
        assert stages == ["challenge"]
    else:
        assert stages == ["challenge", "challenge", "claim", "evaluate", "receipt"]
    assert [path for method, path, _ in control.calls if method == "POST"] == [
        control.job + "/start"
    ]


@pytest.mark.parametrize("principal", ["unknown", "delivery", "dispatch"])
def test_wrong_first_claimant(control, principal):
    from synthetic_control.admission import authorize

    with pytest.raises(ValueError):
        authorize(
            "/v1/claim",
            {"oid": principal, "idtyp": "app"},
            {
                "JOB_PRINCIPAL": "job",
                "DISPATCH_PRINCIPAL": "dispatch",
                "DELIVERY_CLIENT_ID": "delivery",
            },
        )


@pytest.mark.parametrize("fault", ["pending", "status", "time", "exits", "replicas", "none"])
def test_expiry_after_runner_loss_needs_actual_exit_before_reuse(control, fault):
    signer = claim(control)
    reserved = control.message("reserve", signer.message("reserve", {"kind": "model"}))
    control.message("check", signer.message("check", {"operation_id": reserved["operation_id"]}))
    props = control.responses["execution"]["properties"]
    original = deepcopy(props)
    if fault == "status":
        props["status"] = "Running"
    elif fault == "time":
        props.pop("endTime")
    elif fault == "exits":
        props["detailedStatus"]["replicas"][0]["containers"][0]["code"] = 1
    elif fault == "replicas":
        props.pop("detailedStatus")
    control.clock[0] = control.binding["deadline"] + 10
    control.reconcile()
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["decided_at"] == control.binding["deadline"]
    assert ("POST", control.responses["start"]["id"] + "/stop", None) in control.calls
    assert run["cleanup"] != "confirmed"
    with pytest.raises(ValueError):
        control.start({**control.binding, "run_id": 106})
    if fault != "pending":
        settlement = {"operation_id": reserved["operation_id"], "outcome": "completed"}
        control.message("settle", signer.message("settle", settlement))
    control.reconcile()
    assert (control.store.value["run"]["cleanup"] == "confirmed") == (fault == "none")
    control.responses["execution"]["properties"] = original
    control.reconcile()
    assert control.store.value["run"]["status"] == "fail"


def test_cancellation_fences_delayed_results_and_rogue_settlements(control):
    signer = claim(control)
    stale, version, _ = control.store.read()
    control.cancel(control.binding)
    with pytest.raises(ValueError):
        control.store.write(stale, version)
    for operation in ("reserve", "receipt", "settle"):
        with pytest.raises(ValueError):
            control.message(operation, signer.message(operation, {"status": "pass"}))
    assert control.store.value["run"]["status"] == "fail"


@pytest.mark.parametrize(
    "fault",
    [
        "incomplete",
        "wrong",
        "paused",
        "late",
        "lost",
        "unknown",
        "none",
        "failed",
        "nonzero",
        "boolean",
        "stale",
        "future",
        "missing_exit",
        "wrong_name",
        "changed_end",
        "changed_replica",
        "lost_proof",
        "expired_proof",
        "cancel_during_read",
        "restart",
        "contradictory",
        "missing_proof",
    ],
)
def test_verified_receipt_and_joint_confirmation(control, monkeypatch, fault):
    from synthetic_control import execution
    from synthetic_evaluation import supervisor, worker
    from synthetic_protocol import digest, summary

    binding = control.binding
    control.sizing["schedule"]["model_calls"] = 1
    control.store.value["reviewed"] = digest(control.record)
    control.start(binding)
    props = control.responses["execution"]["properties"]
    props["status"] = "Running"
    monkeypatch.setenv("RELEASE", json.dumps(binding["release"]))
    monkeypatch.setenv("SIZING_FINGERPRINT", binding["fingerprint"])
    monkeypatch.setattr(supervisor.time, "time", control.now)

    def request(operation, body):
        if operation == "claim":
            return control.claim(body) if "signature" in body else control.challenge(body)
        return control.message(operation, body)

    def evaluate(_, message):
        def transport(kind, payload, before_send):
            before_send()
            return {}

        client = worker.Client(message, transport, control.now, binding["deadline"])
        for kind in ("model", "pii", "detection"):
            if kind != "pii" or fault != "incomplete":
                client.call(kind, {})
        return {"model": True, "pii": True, "detection": True}

    status = supervisor.run(control.responses["start"]["name"], request, evaluate)
    assert status == int(fault == "incomplete")
    pending = execution.observe(control, binding)
    assert pending == {"status": "pending", "execution_ref": binding["execution_ref"]}
    expected = summary(binding, "pass")
    confirmation = {"projection": digest(expected)}
    with pytest.raises(ValueError):
        execution.confirm(control, binding, confirmation)
    if fault == "failed":
        props["status"] = "Failed"
        assert execution.observe(control, binding)["status"] == "fail"
        assert control.store.value["run"]["status"] == "fail"
        return
    successful_exit(control)
    replica = props["detailedStatus"]["replicas"][0]
    container = replica["containers"][0]
    if fault in ("nonzero", "boolean", "stale", "future", "missing_exit", "wrong_name"):
        if fault in ("nonzero", "boolean"):
            container["code"] = False if fault == "boolean" else 1
        elif fault == "stale":
            props["startTime"] = fixed_clock(100).isoformat()
            props["endTime"] = fixed_clock(419).isoformat()
        elif fault == "future":
            props["endTime"] = fixed_clock(561).isoformat()
        elif fault == "missing_exit":
            container.pop("code")
        else:
            control.responses["execution"]["name"] = "other"
        assert execution.observe(control, binding)["status"] == "fail"
        assert control.store.value["run"]["cleanup"] != "confirmed"
        return
    pending = execution.observe(control, binding)
    if fault == "incomplete":
        assert "projection" not in pending
        with pytest.raises(ValueError):
            execution.confirm(control, binding, confirmation)
        return
    assert pending["projection"] == expected
    if fault == "restart":
        from synthetic_control.admission import Controller

        recovered = Controller(
            control.store,
            control.arm,
            control.job,
            control.record,
            control.now,
            continuity=control.continuity,
        )
        recovered.expected = control.expected
        with pytest.raises(ValueError):
            execution.confirm(recovered, binding, confirmation)
        execution.reconcile(recovered)
        assert control.store.value["run"]["status"] == "fail"
        assert sum(path.endswith("/start") for _, path, _ in control.calls) == 1
        return
    if fault in (
        "changed_end",
        "changed_replica",
        "lost_proof",
        "expired_proof",
        "cancel_during_read",
        "contradictory",
    ):
        named = control.named

        def changed(run):
            if fault == "changed_end":
                props["endTime"] = fixed_clock(541).isoformat()
            elif fault == "changed_replica":
                replica["name"] += "-2"
            elif fault == "contradictory":
                container["status"] = "Failed"
            elif fault == "lost_proof":
                raise TimeoutError
            elif fault == "cancel_during_read":
                control.cancel(binding)
            else:
                control.clock[0] = binding["deadline"]
            return named(run)

        monkeypatch.setattr(control, "named", changed)
        with pytest.raises((ValueError, TimeoutError)):
            execution.confirm(control, binding, confirmation)
        assert control.read()[0]["run"]["status"] != "pass"
        with pytest.raises(ValueError):
            execution.confirm(control, binding, confirmation)
        return
    if fault == "wrong":
        with pytest.raises(ValueError):
            execution.confirm(control, binding, {"projection": "0" * 64})
        assert control.store.value["run"]["status"] == "pending"
        return
    if fault in ("paused", "late", "lost", "unknown", "missing_proof"):
        from synthetic_control.admission import Controller

        write = control.store.write
        writes = 0

        def delayed(value, tag):
            nonlocal writes
            writes += 1
            if fault not in ("unknown", "missing_proof") and writes == (
                1 if fault == "paused" else 2
            ):
                control.clock[0] = binding["deadline"]
            write(value, tag)
            if writes == 2 and fault == "missing_proof":
                control.store.value["run"].pop("terminal_proof")
            if writes == 2 and fault == "unknown":
                control.store.modified = None
            if writes == 2 and fault == "lost":
                raise TimeoutError()

        control.store.write = delayed
        with pytest.raises((ValueError, TimeoutError)):
            execution.confirm(control, binding, confirmation)
        control.store.write = write
        recovered = Controller(
            control.store,
            control.arm,
            control.job,
            control.record,
            control.now,
            continuity=control.continuity,
        )
        recovered.expected = control.expected
        assert recovered.read()[0]["run"]["status"] != "pass"
        props["status"] = "Running"
        execution.reconcile(recovered)
        assert control.store.value["run"]["status"] == "fail"
        assert control.store.value["run"]["cleanup"] != "confirmed"
        assert ("POST", control.responses["start"]["id"] + "/stop", None) in control.calls
        props["status"] = "Succeeded"
        execution.reconcile(recovered)
        assert control.store.value["run"]["cleanup"] == "confirmed"
        assert control.store.value["run"]["status"] == "fail"
        return
    assert execution.confirm(control, binding, confirmation) == expected
    assert control.read()[0]["run"]["terminated_at"] == fixed_clock(540).timestamp()
    with pytest.raises(ValueError):
        execution.confirm(control, binding, confirmation)
    assert control.store.value["run"]["cleanup"] != "confirmed"
    props["status"] = "Running"
    control.reconcile()
    assert control.store.value["run"]["cleanup"] != "confirmed"
    props["status"] = "Succeeded"
    props["detailedStatus"]["replicas"][0]["containers"][0]["code"] = 1
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "quarantined"
    props["detailedStatus"]["replicas"][0]["containers"][0]["code"] = 0
    control.clock[0] = binding["deadline"] + 1
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "confirmed"
    assert control.store.value["run"]["status"] == "pass"
    with pytest.raises(ValueError):
        control.start(binding)


@pytest.mark.parametrize("restart", ["before_challenge", "before_claim", "same_owner"])
def test_direct_start_claim_requires_original_process(control, restart):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import Signer

    child = control.responses["start"]
    control.responses["execution"]["properties"]["status"] = "Running"
    signer = Signer(child["name"])
    control.start(control.binding)
    assert control.store.value["run"]["host_id"] == child["id"]
    if restart == "same_owner":
        proof = signer.prove(control.challenge(signer.identity))
        assert control.claim(proof)["binding"] == control.binding
        control.reconcile()
        assert control.store.value["run"]["status"] == "pending"
        return

    if restart == "before_claim":
        proof = signer.prove(control.challenge(signer.identity))
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        continuity=control.continuity,
    )
    recovered.expected = control.expected
    before = control.store.read()
    with pytest.raises(ValueError):
        if restart == "before_challenge":
            recovered.challenge(signer.identity)
        else:
            recovered.claim(proof)
    assert control.store.read() == before
    reconcile(recovered)
    reconcile(recovered)
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined" and not run["claim"]
    assert [path for method, path, _ in control.calls if method == "POST"] == [
        control.job + "/start",
        child["id"] + "/stop",
    ]


def test_direct_name_is_not_claimable_before_write_ack(control, monkeypatch):
    from synthetic_protocol import Signer

    control.responses["execution"]["properties"]["status"] = "Running"
    signer = Signer(control.responses["start"]["name"])
    write = control.store.write
    visible = []

    def interrupt(state, tag):
        write(state, tag)
        if state["run"]["host_id"]:
            monkeypatch.setattr(control.store, "write", write)
            visible.append(state["run"]["host_id"])
            with pytest.raises(ValueError):
                control.challenge(signer.identity)
            raise TimeoutError()

    monkeypatch.setattr(control.store, "write", interrupt)
    with pytest.raises(ValueError, match="synthetic_launch_uncertain"):
        control.start(control.binding)
    assert visible == [control.responses["start"]["id"]]
    run = control.store.value["run"]
    assert run["stop_delivery"] == "acknowledged"
    assert not run["challenge"] and not run["claim"]


@pytest.mark.parametrize("phase", ["before", "sent", "second_callback", "uncertain"])
def test_only_definitively_unsent_start_releases_cancelled_slot(control, phase):
    from synthetic_control.admission import idle

    arm = control.arm

    def cancel(method, path, **kwargs):
        if not path.endswith("/start"):
            return arm(method, path, **kwargs)
        if phase in ("sent", "second_callback"):
            kwargs["before_start"]()
        control.cancel(control.binding)
        if phase == "uncertain":
            control.store.value["run"]["uncertain"] = True
        if phase != "sent":
            kwargs["before_start"]()
        raise TimeoutError()

    control.arm = cancel
    with pytest.raises(ValueError):
        control.start(control.binding)
    state = control.store.value
    assert state["run"]["status"] == "fail"
    assert state["run"]["cleanup"] == ("confirmed" if phase == "before" else "quarantined")
    assert idle(state) == (phase == "before")
    assert "terminated_at" not in state["run"]


def test_unresolved_start_keeps_the_slot_across_restart(control):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile

    control.responses["start"] = {"status": 202}
    with pytest.raises(ValueError, match="synthetic_launch_uncertain"):
        control.start(control.binding)
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        continuity=control.continuity,
    )
    recovered.expected = control.expected
    control.clock[0] = control.binding["deadline"] + 1
    reconcile(recovered)
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined"
    assert run["host_id"] is None
    with pytest.raises(ValueError):
        recovered.challenge({"name": "guess", "key": "a" * 64})
    fresh = {
        **control.binding,
        "run_id": 106,
        "nonce": "e" * 32,
        "execution_ref": "f" * 32,
        "requested_at": int(control.now()),
        "deadline": int(control.now()) + 1800,
    }
    with pytest.raises(ValueError):
        recovered.start(fresh)
    assert [path for _, path, _ in control.calls] == [control.job, control.job + "/start"]


def test_missing_exit_at_deadline_stops_named_job_without_reversing_pass(control):
    control.start(control.binding)
    run = control.store.value["run"]
    run.update(status="pass", decided_at=control.now(), cleanup="stopping")
    props = control.responses["execution"]["properties"]
    exits = props.pop("detailedStatus")
    control.clock[0] = control.binding["deadline"]
    control.reconcile()
    control.reconcile()
    assert [path for _, path, _ in control.calls if path.endswith("/stop")] == [
        control.responses["start"]["id"] + "/stop"
    ]
    assert control.store.value["run"]["cleanup"] == "quarantined"
    props["detailedStatus"] = exits
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "confirmed"
    assert control.store.value["run"]["status"] == "pass"


@pytest.mark.parametrize("reason", ["cancel", "expiry"])
def test_revoked_start_stops_only_the_returned_name_before_observation(control, reason):
    arm = control.arm

    def racing(method, path, **kwargs):
        response = arm(method, path, **kwargs)
        if path.endswith("/start"):
            if reason == "cancel":
                control.cancel(control.binding)
            else:
                control.clock[0] = control.binding["deadline"]
        return response

    control.arm = racing
    with pytest.raises(ValueError):
        control.start(control.binding)
    stops = [path for _, path, _ in control.calls if path.endswith("/stop")]
    assert stops == [control.responses["start"]["id"] + "/stop"]
    assert control.calls[-2][1] == control.job + "/start"
    assert control.store.value["run"]["status"] == "fail"


@pytest.fixture
def original(control):
    from synthetic_control.admission import PendingStart

    adapter = Mock()
    pending = PendingStart("d" * 32, 1)

    def start(job, before_start):
        assert job == control.job
        before_start()
        return pending

    adapter.start.side_effect = start
    adapter.read.return_value = control.responses["start"]
    control.offline = adapter
    control.responses["execution"]["properties"]["status"] = "Running"
    return adapter


@pytest.mark.parametrize("stage", ["direct", "accepted", "bound"])
def test_monitor_between_visible_write_and_start_ack(control, original, monkeypatch, stage):
    from synthetic_protocol import Signer

    if stage == "direct":
        control.offline = None
    write = control.store.write
    signer = Signer(control.responses["start"]["name"])
    observed = []

    def interleave(state, tag):
        write(state, tag)
        run = state["run"]
        if not (run.get("operation") if stage == "accepted" else run["host_id"]):
            return
        monkeypatch.setattr(control.store, "write", write)
        observed.append(control.store.read())
        if run["host_id"]:
            with pytest.raises(ValueError):
                control.challenge(signer.identity)
        control.reconcile()
        assert control.store.read() == observed[0]

    monkeypatch.setattr(control.store, "write", interleave)
    control.start(control.binding)
    control.clock[0] += 1
    control.reconcile()
    assert len(observed) == 1
    assert control.claim(signer.prove(control.challenge(signer.identity)))["fence"] == 1
    assert not any(path.endswith("/stop") for _, path, _ in control.calls)


@pytest.mark.parametrize("fault", [None, "missing", "corrupt", "binding", "fence", "digest"])
def test_recovery_without_observer_stops_only_verified_host(control, original, fault):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import Signer

    control.start(control.binding)
    control.clock[0] += 1
    control.reconcile()
    child = control.responses["start"]
    run = control.store.value["run"]
    assert run["host_id"] == child["id"]
    if fault == "missing":
        run["host_id"] = None
    elif fault == "corrupt":
        run["host_id"] += "-other"
    elif fault == "binding":
        run["binding"]["run_id"] += 1
    elif fault == "fence":
        control.store.value["fence"] += 1
        run["fence"] += 1
    elif fault == "digest":
        del run["operation_digest"]
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        continuity=control.continuity,
    )
    recovered.expected = control.expected
    with pytest.raises(ValueError):
        recovered.challenge(Signer(child["name"]).identity)
    control.calls.clear()
    reconcile(recovered)
    reconcile(recovered)
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined"
    assert not run["claim"] and not run["challenge"]
    original.read.assert_called_once()
    if fault:
        assert not control.calls
        return
    assert [p for m, p, _ in control.calls if m == "POST"] == [child["id"] + "/stop"]
    control.responses["execution"]["properties"]["status"] = "Succeeded"
    control.clock[0] = fixed_clock(541).timestamp()
    reconcile(recovered)
    assert control.store.value["run"]["cleanup"] == "confirmed"
    assert control.store.value["run"]["status"] == "fail"


def test_original_start_pending_until_one_named_claim(control, original, capsys):
    from synthetic_control.admission import PendingStart
    from synthetic_control.execution import observe
    from synthetic_protocol import Signer

    binding = control.binding
    signer = Signer(control.responses["start"]["name"])
    expected = {"status": "pending", "execution_ref": binding["execution_ref"]}
    original.read.side_effect = [PendingStart("d" * 32, 3), control.responses["start"]]
    assert control.start(binding) == expected
    assert observe(control, binding) == expected
    assert control.challenge(signer.identity) == {"status": "waiting_for_start"}
    with pytest.raises(ValueError):
        control.claim({})
    control.reconcile()
    original.read.assert_not_called()
    control.clock[0] += 1
    control.reconcile()
    control.clock[0] += 2
    control.reconcile()
    original.read.assert_called_once_with(control.job, "d" * 32, 5)
    assert control.calls == [("GET", control.job, None)]
    assert observe(control, binding) == expected
    control.clock[0] += 1
    control.reconcile()
    control.reconcile()
    assert original.read.call_count == 2
    original.start.assert_called_once()
    assert control.claim(signer.prove(control.challenge(signer.identity)))["binding"] == binding
    with pytest.raises(ValueError):
        control.challenge(signer.identity)
    assert "d" * 32 not in str(capsys.readouterr())


@pytest.mark.parametrize(
    "when", ["before", "during", "after", "deadline", "startup", "late", "cutoff"]
)
def test_original_start_cleanup_only(control, original, when):
    from synthetic_protocol import digest

    if when == "startup":
        control.sizing["schedule"]["startup_seconds"] = 2
        control.store.value["reviewed"] = digest(control.record)
    if when == "deadline":
        # Admission needs the full schedule. Delay the original Start response.
        start = original.start.side_effect

        def late(job, check):
            result = start(job, check)
            control.clock[0] = control.binding["deadline"] - 2
            return result

        original.start.side_effect = late
        # The delayed response already spent the startup budget. It can be
        # observed across the dispatch deadline only to find the Stop target.
        with pytest.raises(ValueError, match="synthetic_launch_uncertain"):
            control.start(control.binding)
        assert control.store.value["run"]["status"] == "fail"
    else:
        control.start(control.binding)
    if when == "before":
        control.cancel_dispatch(control.binding)

    def identify(job, handle, timeout):
        run = control.store.value["run"]
        assert run["operation"]["in_flight"] and run["operation"]["attempts"] == 1
        if when == "during":
            control.cancel_dispatch(control.binding)
        if when in ("deadline", "startup"):
            control.clock[0] += 1
        if when == "late":
            control.clock[0] += timeout + 1
        if when == "cutoff":
            control.clock[0] = run["operation"]["cutoff"]
        return control.responses["start"]

    original.read.side_effect = identify
    control.clock[0] += 1
    control.reconcile()
    if when == "after":
        control.cancel_dispatch(control.binding)
    control.reconcile()
    host = control.responses["start"]["id"]
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["host_id"] == host and run["stop_intent"]
    assert run["cleanup"] == "quarantined" and not run["claim"]
    original.read.assert_called_once()
    with pytest.raises(ValueError):
        control.challenge({"name": control.responses["start"]["name"], "key": "c" * 64})
    assert [p for m, p, _ in control.calls if m == "POST"] == [host + "/stop"]
    with pytest.raises(ValueError):
        control.maintenance("freeze")
    props = control.responses["execution"]["properties"]
    props["status"] = "Succeeded"
    control.clock[0] = max(control.now(), fixed_clock(541).timestamp())
    exits = props.pop("detailedStatus")
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "quarantined"
    props["detailedStatus"] = exits
    control.reconcile()
    assert control.store.value["run"]["cleanup"] == "confirmed"
    assert control.store.value["run"]["status"] == "fail"


@pytest.mark.parametrize("fault", ["lost", "attempts", "cutoff", "wait", "substitute"])
def test_original_start_permanent_uncertainty(control, original, fault):
    from synthetic_control.admission import PendingStart

    control.start(control.binding)

    def pending(job, handle, timeout):
        if fault == "lost":
            raise TimeoutError()
        return PendingStart(
            "e" * 32 if fault == "substitute" else handle, 59 if fault == "wait" else 1
        )

    original.read.side_effect = pending
    if fault == "cutoff":
        control.clock[0] += 57
    for _ in range(12):
        control.clock[0] += 1
        control.reconcile()
    if fault == "cutoff":
        assert original.read.call_args_list[0].args[-1] == 2
    assert original.read.call_count == (
        12 if fault == "attempts" else 2 if fault == "cutoff" else 1
    )
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined" and not run["host_id"]
    with pytest.raises(ValueError):
        control.start(control.binding)
    original.start.assert_called_once()


@pytest.mark.parametrize(
    "fault", ["intact", "missing", "changed", "in_flight", "lost_write", "lost_start"]
)
def test_original_start_restart_never_resumes_work(control, original, fault):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile

    if fault == "lost_start":
        control.reserve_slot(control.binding)
    else:
        control.start(control.binding)
    control.clock[0] += 1
    if fault in ("in_flight", "lost_write"):
        write = control.store.write

        def interrupt(value, tag):
            if value["run"]["operation"]["in_flight"]:
                write(value, tag)
                raise TimeoutError()
            write(value, tag)

        control.store.write = interrupt
        with pytest.raises(TimeoutError):
            control.reconcile()
        control.store.write = write
        if fault == "lost_write":
            control.clock[0] += 90
    elif fault == "missing":
        del control.store.value["run"]["operation"]
    elif fault == "changed":
        control.store.value["run"]["operation"]["handle"] = "e" * 32
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        offline=original,
        continuity=control.continuity,
    )
    recovered.expected = control.expected
    reconcile(recovered)
    reconcile(recovered)
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined"
    if fault == "intact":
        original.read.assert_called_once()
        assert run["stop_delivery"] == "acknowledged"
        assert run["host_id"] == control.responses["start"]["id"]
    else:
        original.read.assert_not_called()
        assert not run["host_id"]
    with pytest.raises(ValueError):
        recovered.maintenance("freeze")


def test_verified_late_reply_after_recovery_only_identifies_stop_target(control, original):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile

    control.start(control.binding)
    control.clock[0] += 1
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        offline=original,
        continuity=control.continuity,
    )
    recovered.expected = control.expected

    def delayed(*_):
        reconcile(recovered)
        assert control.store.value["run"]["uncertain"]
        return control.responses["start"]

    original.read.side_effect = delayed
    control.reconcile()
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined" and run["uncertain"]
    assert not run["claim"]
    assert [p for m, p, _ in control.calls if m == "POST"] == [
        control.responses["start"]["id"] + "/stop"
    ]
    original.read.assert_called_once()


@pytest.mark.parametrize("race", ["identical", "conflict", "stale", "unrelated"])
def test_original_start_rechecks_conditional_binding(control, original, race):
    from synthetic_control.execution import complete_read

    control.start(control.binding)
    control.clock[0] += 1
    reserved = []

    def race_read(*_):
        state, tag, _ = control.store.read()
        reserved.append(deepcopy(state["run"]))
        if race == "stale":
            state["fence"] += 1
            state["run"]["fence"] += 1
            control.store.write(state, tag)
        if race == "unrelated":
            control.cancel_dispatch(
                {**control.binding, "run_id": 106, "execution_ref": "e" * 32, "nonce": "f" * 32}
            )
        return control.responses["start"]

    original.read.side_effect = race_read
    control.reconcile()
    state = control.store.value
    if race == "stale":
        assert state["fence"] == 2 and not state["run"]["host_id"]
        assert state["run"]["operation"]["in_flight"]
        return
    child = control.responses["start"]
    assert state["run"]["host_id"] == child["id"]
    if race == "unrelated":
        assert "106" in state["used"]
        return
    version = control.store.version
    complete_read(
        control,
        reserved[0],
        {key: value + ("-other" if race == "conflict" else "") for key, value in child.items()},
    )
    if race == "identical":
        assert control.store.version == version
    else:
        run = control.store.value["run"]
        assert run["status"] == "fail" and run["cleanup"] == "quarantined"
        assert run["host_id"] == child["id"]


@pytest.mark.parametrize("reply", ["conflict", "same", "lost"])
def test_only_the_matching_read_retires_its_marker(control, original, reply):
    control.start(control.binding)
    control.clock[0] += 1
    child = control.responses["start"]

    def late(*_):
        state, tag, _ = control.store.read()
        run = state["run"]
        assert run["operation"]["in_flight"] and not run["host_id"]
        # The verified name is already stored while this read is still outstanding.
        run["host_id"] = child["id"]
        run["operation_digest"] = control.operation_digest(run)
        control.store.write(state, tag)
        if reply == "lost":
            raise TimeoutError()
        return {k: v + "-other" for k, v in child.items()} if reply == "conflict" else child

    original.read.side_effect = late
    control.reconcile()
    control.reconcile()
    run = control.store.value["run"]
    assert run["operation"]["in_flight"] is None and run["host_id"] == child["id"]
    stops = [p for m, p, _ in control.calls if m == "POST"]
    if reply == "same":
        assert not run.get("uncertain") and run["status"] == "pending" and not stops
        return
    assert run["uncertain"] and run["status"] == "fail" and run["cleanup"] == "quarantined"
    assert stops == [child["id"] + "/stop"] and run["stop_delivery"] == "acknowledged"
    assert not run["claim"]


def test_stale_read_never_touches_a_replacement_attempt(control, original):
    from synthetic_control.admission import PendingStart
    from synthetic_control.execution import complete_read

    control.start(control.binding)
    child = control.responses["start"]
    conflicting = {k: v + "-other" for k, v in child.items()}
    reserved = []

    def unchanged():
        version = control.store.version
        for result in (child, conflicting, None):
            complete_read(control, reserved[0], result)
        assert control.store.version == version

    def read(*_):
        reserved.append(deepcopy(control.store.value["run"]))
        if len(reserved) == 1:
            return PendingStart("d" * 32, 1)
        unchanged()
        # The stored name is already bound while the replacement read is pending.
        state, tag, _ = control.store.read()
        state["run"]["host_id"] = child["id"]
        state["run"]["operation_digest"] = control.operation_digest(state["run"])
        control.store.write(state, tag)
        unchanged()
        marker = control.store.value["run"]["operation"]["in_flight"]
        assert marker["id"] == reserved[1]["operation"]["in_flight"]["id"]
        return child

    original.read.side_effect = read
    for _ in range(2):
        control.clock[0] += 1
        control.reconcile()
    run = control.store.value["run"]
    assert len(reserved) == 2 and run["host_id"] == child["id"]
    assert run["operation"]["in_flight"] is None and run["status"] == "pending"
    unchanged()
    assert not any(path.endswith("/stop") for _, path, _ in control.calls)


@pytest.mark.parametrize("bound", [True, False])
def test_original_start_lost_observation_ack_blocks_work(control, original, bound):
    from synthetic_control.admission import PendingStart

    control.start(control.binding)
    if not bound:
        original.read.return_value = PendingStart("d" * 32, 1)
    write = control.store.write

    def lost(value, tag):
        write(value, tag)
        if not value["run"]["operation"]["in_flight"]:
            raise TimeoutError()

    control.store.write = lost
    control.clock[0] += 1
    with pytest.raises(TimeoutError):
        control.reconcile()
    control.store.write = write
    if bound:
        with pytest.raises(ValueError):
            control.challenge({"name": control.responses["start"]["name"], "key": "c" * 64})
    control.clock[0] += 1
    control.reconcile()
    original.read.assert_called_once()
    run = control.store.value["run"]
    assert run["uncertain"] and run["status"] == "fail" and run["cleanup"] == "quarantined"
    assert not run["challenge"]


def test_original_start_expiry_during_named_get_blocks_claim(control, original):
    from synthetic_protocol import Signer

    control.start(control.binding)
    control.clock[0] += 1
    control.reconcile()
    signer = Signer(control.responses["start"]["name"])
    challenge = control.challenge(signer.identity)
    arm = control.arm

    def delayed(*args, **kwargs):
        control.clock[0] = control.store.value["run"]["operation"]["startup"]
        return arm(*args, **kwargs)

    control.arm = delayed
    with pytest.raises(ValueError):
        control.claim(signer.prove(challenge))
    assert not control.store.value["run"]["claim"]
    control.reconcile()
    assert control.store.value["run"]["stop_delivery"] == "acknowledged"


def test_rolled_back_cancellation_never_admits(control):
    from synthetic_control.admission import Controller, Unproven

    binding = control.binding
    other = {**binding, "run_id": 106, "nonce": "e" * 32, "execution_ref": "f" * 32}
    rollback = deepcopy(control.store.value)
    control.cancel_dispatch(binding)
    assert control.store.value["used"]["105"] == binding["deadline"]
    authority = Authority(control)
    authority.pinned = (deepcopy(control.store.value), control.store.version)
    # The same fence reappears without the marker at a newer Blob version.
    control.store.value = rollback
    control.store.version += 1
    before = control.store.read()
    restarted = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        continuity=witness(control, authority),
    )
    restarted.expected = control.expected
    with pytest.raises(Unproven):
        restarted.start(binding)
    # The original process proves the rolled-back bytes, but still remembers its refusal.
    with pytest.raises(ValueError) as refused:
        control.start(binding)
    assert not isinstance(refused.value, Unproven)
    assert control.store.read() == before and not control.calls
    control.start(other)
    assert control.store.value["run"]["binding"] == other
    assert [path for method, path, _ in control.calls if method == "POST"] == [
        control.job + "/start"
    ]


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "none",
        "missing",
        "stale",
        "replayed",
        "expired",
        "scope",
        "lease",
        "generation",
        "late",
    ],
)
def test_restart_admits_only_current_independent_proof(control, fault):
    from synthetic_control.admission import Controller, Unproven

    authority = Authority(control, ttl=0 if fault == "expired" else 30)
    arm = control.arm

    def late(method, path, *args, **kwargs):
        if path == control.job:
            control.clock[0] += authority.ttl
        return arm(method, path, *args, **kwargs)

    restarted = Controller(
        control.store,
        late if fault == "late" else arm,
        control.job,
        control.record,
        control.now,
        continuity=None if fault == "none" else witness(control, authority),
    )
    restarted.expected = control.expected
    if fault == "stale":
        # Identical bytes at a newer version: only the witnessed version is stale.
        authority.pinned = (deepcopy(control.store.value), control.store.version)
        state, tag, _ = control.store.read()
        control.store.write(state, tag)
    elif fault in ("replayed", "generation"):
        restarted.load(proven=True)
    authority.replay = fault == "replayed"
    authority.tamper = {
        "missing": lambda proof: proof.pop("freshness"),
        "scope": lambda proof: proof["scope"].update(slot="admission/other.json"),
        "lease": lambda proof: proof["version"].update(lease="lease-other"),
        "generation": lambda proof: proof["version"].update(
            generation=proof["version"]["generation"] - 1
        ),
    }.get(fault)
    before = control.store.read()
    if fault is None:
        restarted.start(control.binding)
        assert control.store.value["run"]["start_owner"] == restarted.owner
        assert [path for method, path, _ in control.calls if method == "POST"] == [
            control.job + "/start"
        ]
        return
    with pytest.raises(Unproven):
        restarted.start(control.binding)
    assert control.store.read() == before
    assert not any(method == "POST" for method, *_ in control.calls)


class Crash(BaseException):
    """The process ends after the slot write commits, before its acknowledgement."""


@pytest.mark.parametrize("path", ["direct", "async"])
def test_visible_unacknowledged_start_is_never_resumed(
    control, original, monkeypatch, capsys, path
):
    from synthetic_control.admission import Controller
    from synthetic_control.execution import reconcile
    from synthetic_protocol import Signer

    if path == "direct":
        control.offline = None
    write = control.store.write
    signer = Signer(control.responses["start"]["name"])

    def crash(state, tag):
        write(state, tag)
        if state["run"]["host_id"] if path == "direct" else state["run"].get("operation"):
            raise Crash()

    monkeypatch.setattr(control.store, "write", crash)
    with pytest.raises(Crash):
        control.start(control.binding)
    monkeypatch.setattr(control.store, "write", write)
    assert control.operation_ack is None
    if path == "direct":
        with pytest.raises(ValueError):
            control.challenge(signer.identity)
    else:
        assert control.challenge(signer.identity) == {"status": "waiting_for_start"}

    # Without independent proof, a recovered process only alerts, once per state.
    before = control.store.read()
    control.calls.clear()
    capsys.readouterr()
    blind = Controller(control.store, control.arm, control.job, control.record, control.now)
    blind.expected = control.expected
    reconcile(blind)
    reconcile(blind)
    with pytest.raises(ValueError):
        blind.challenge(signer.identity)
    assert control.store.read() == before and not control.calls
    events = [json.loads(line)["event"] for line in capsys.readouterr().out.splitlines()]
    assert events == ["quarantine"]

    # Current proof permits only fenced cleanup of an already-named target.
    recovered = Controller(
        control.store,
        control.arm,
        control.job,
        control.record,
        control.now,
        continuity=control.continuity,
    )
    recovered.expected = control.expected
    reconcile(recovered)
    reconcile(recovered)
    stops = [target for _, target, _ in control.calls if target.endswith("/stop")]
    assert stops == ([control.responses["start"]["id"] + "/stop"] if path == "direct" else [])
    run = control.store.value["run"]
    assert run["status"] == "fail" and run["cleanup"] == "quarantined"
    assert not run["claim"] and not run["challenge"]
    original.read.assert_not_called()
