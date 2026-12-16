"""State-machine checks with an ETag store and a named ARM execution, no live resources."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock

import pytest
from synthetic_fixtures import arm_responses, fixed_clock, synthetic_environment


class Store:
    def __init__(self):
        self.value = {"frozen": False, "fence": 0, "used": {}, "run": None, "exposure": 0}
        self.version = 1

    def read(self):
        return deepcopy(self.value), self.version

    def write(self, value, etag):
        if etag != self.version:
            raise ValueError("conflict")
        self.value = deepcopy(value)
        self.version += 1


@pytest.fixture
def control(monkeypatch):
    tools = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(tools))
    import synthetic_protocol as protocol
    from synthetic_control import admission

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
    record["release"]["expected_counts"] = {"cases": 1, "checks": 3}
    arm = arm_responses()
    calls = []
    clock = [fixed_clock(420).timestamp()]
    job = arm["start"]["id"].split("/executions/")[0]
    template = deepcopy(arm["execution"]["properties"]["template"])

    def request(method, path, body=None):
        calls.append((method, path, body))
        if path == job:
            return {"id": job, "properties": {"template": template}}
        if path.endswith("/start"):
            return arm["start"]
        if path.endswith("/stop"):
            return {"status": 202}
        return arm["execution"]

    controller = admission.Controller(Store(), request, job, record, lambda: clock[0])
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
        "control_sha": record["release"]["control_sha"],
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


def test_no_launch_overrides_or_replay(control):
    with pytest.raises(ValueError):
        control.start({**control.binding, "override": "other"})
    control.start(control.binding)
    assert [item for item in control.calls if item[0] == "POST"] == [
        ("POST", control.job + "/start", None)
    ]
    with pytest.raises(ValueError):
        control.start(control.binding)
    assert control.store.value["run"]["stop_at"] == control.binding["deadline"]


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
    signer = Signer(control.responses["start"]["name"])
    challenge = control.challenge(signer.identity)
    control.claim(signer.prove(challenge))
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
    stale, version = control.store.read()
    control.cancel(control.binding)
    with pytest.raises(ValueError):
        control.store.write(stale, version)
    for operation in ("reserve", "receipt", "settle"):
        with pytest.raises(ValueError):
            control.message(operation, signer.message(operation, {"status": "pass"}))
    assert control.store.value["run"]["status"] == "fail"
