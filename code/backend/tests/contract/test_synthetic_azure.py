"""Exercise the synthetic images' adapters in their locked Python runtime, without Azure."""

import asyncio
import hashlib
import json
import time
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa


@pytest.mark.quick
@pytest.mark.parametrize(
    "fault",
    [
        "activation_hold",
        "publisher_grant",
        "publisher_claim",
        "expiry",
        "cancel",
        "connect",
        "late_response",
        "lost_response",
        "async_start",
        "stop_rotation_ack",
        "large_start",
        "large_identity",
        "large_check",
        "model",
        "pii",
        "receipt",
        "claim",
        None,
    ],
)
def test_authenticated_synthetic_job(monkeypatch, fault, capsys):
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "tests"))
    import synthetic_protocol as protocol
    from synthetic_control import azure
    from synthetic_control.admission import Continuity, Unproven
    from synthetic_evaluation import supervisor, worker
    from synthetic_fixtures import (
        RUN_CONTROL_SHA,
        OversizedResponse,
        arm_responses,
        portable_timer,
        synthetic_environment,
    )
    from test_synthetic_worker import responses

    record = synthetic_environment()
    sizing, release = record["sizing"], record["release"]
    sizing["schedule"]["model_calls"] = 1
    release.update(
        profile="smoke",
        expected_counts={"cases": 1, "checks": 3},
        expected_calls={"model": 1, "detection": 1, "pii": 1},
    )
    release["fixture_hash"] = hashlib.sha256(worker.FIXTURE.read_bytes()).hexdigest()
    started = arm_responses()["start"]
    job = started["id"].split("/executions/")[0]
    settings = {
        "AZURE_CLIENT_ID": "job-client",
        "AZURE_TENANT_ID": "tenant",
        "CONTROL_ORIGIN": "https://fixture-control.test.swedencentral.azurecontainerapps.io",
        "CONTROL_AUDIENCE": "control-api",
        "MODEL_ENDPOINT": "https://model.openai.azure.com",
        "MODEL_PRIVATE_IP": "10.0.0.1",
        "MODEL_DEPLOYMENT": "gpt-6-luna",
        "LANGUAGE_ENDPOINT": "https://language.cognitiveservices.azure.com",
        "LANGUAGE_PRIVATE_IP": "10.0.0.2",
        "LANGUAGE": "en",
        "RELEASE": json.dumps(release),
        "SCHEDULE": json.dumps(sizing["schedule"]),
        "WORKLOAD_LIMITS": json.dumps(sizing["workloads"]["ci"]),
        "SIZING_FINGERPRINT": sizing["fingerprint"],
    }
    controller = {
        **settings,
        "AZURE_CLIENT_ID": "control-client",
        "ADMISSION": "frozen",
        "RUN_CONTROL_SHA": RUN_CONTROL_SHA,
        "COST_CONTROLS": json.dumps(sizing["cost_controls"]),
        "JOB_SETTINGS": json.dumps(settings),
        "JOB_ID": job,
        "JOB_IDENTITY": "job-identity",
        "JOB_PRINCIPAL": "job",
        "DISPATCH_PRINCIPAL": "caller",
        "REPOSITORY_OWNER": "101",
        "CONTROL_STATE": "https://fixture.blob.core.windows.net/admission",
        "CONTROL_PRIVATE_IP": "10.0.0.3",
        "IDENTITY_ENDPOINT": "http://localhost/identity",
        "IDENTITY_HEADER": "fixture",
    }
    monkeypatch.setattr(azure, "ENV", controller)
    for key, value in {**controller, **settings}.items():
        monkeypatch.setenv(key, value)
    ctl = azure.configure()
    assert ctl.record["sizing"]["workloads"] == {"ci": sizing["workloads"]["ci"]}
    template = {
        "containers": [
            {
                "name": "supervisor",
                "image": release["image"] + "@" + release["digest"],
                "resources": {"cpu": 0.5, "memory": "1Gi"},
                "command": ["python", "-m", "synthetic_evaluation.supervisor"],
                "env": [{"name": k, "value": v} for k, v in sorted(settings.items())],
            }
        ]
    }
    tokens = azure.Tokens()
    app = azure.Service(ctl, tokens)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        jwt.PyJWKClient,
        "get_signing_key_from_jwt",
        lambda *_: SimpleNamespace(key=key.public_key()),
    )
    now = int(time.time())

    def sign(iss, aud, **claims):
        return jwt.encode(
            {"iss": iss, "aud": aud, "iat": now, "nbf": now, "exp": now + 300, **claims},
            key,
            algorithm="RS256",
        )

    def principal(name):
        return sign(tokens.issuer, "control-api", tid="tenant", oid=name, idtyp="app")

    binding = {
        "execution_ref": "a" * 32,
        "nonce": "b" * 32,
        "run_id": 105,
        "attempt": 1,
        "run_control_sha": RUN_CONTROL_SHA,
        "release": release,
        "fingerprint": sizing["fingerprint"],
        "requested_at": now,
        "deadline": now + 1800,
    }
    state = {
        "frozen": False,
        "used": {},
        "exposure": 0,
        "rate_history": [],
        "run": None,
        "fence": 0,
        "alerts_verified": True,
        "reviewed": protocol.digest(ctl.record),
    }
    version = 1
    lease = str(uuid5(NAMESPACE_URL, controller["CONTROL_STATE"] + '/slot.json#"1"'))
    initial = state.copy()

    def witness(target):
        """An offline stand-in for the independent verifier that #250 must authorize."""
        slot = controller["CONTROL_STATE"] + "/slot.json"

        def observe(challenge):
            issued = target.now()
            return {
                "scope": {
                    "deployment": protocol.digest(target.record),
                    "environment": "int-evaluation",
                    "controller": controller["AZURE_CLIENT_ID"],
                    "job": job,
                    "slot": slot,
                    "release": protocol.digest(target.record["release"]),
                },
                "version": {"generation": version, "etag": f'"{version}"', "lease": lease},
                "state_digest": protocol.digest(state),
                "freshness": {
                    "challenge": challenge,
                    "issued_at": issued,
                    "expires_at": issued + 30,
                },
            }

        return Continuity("int-evaluation", controller["AZURE_CLIENT_ID"], slot, observe)

    assert ctl.continuity is None
    ctl.continuity = witness(ctl)
    interrupt_rotation = False
    drop_stop_rotation_ack = fault == "stop_rotation_ack"
    providers, posts = [], []
    oversized = OversizedResponse(65536 if fault == "large_start" else 16384)
    addresses = {
        "model": settings["MODEL_PRIVATE_IP"],
        "language": settings["LANGUAGE_PRIVATE_IP"],
        "fixture": controller["CONTROL_PRIVATE_IP"],
    }
    monkeypatch.setattr(
        protocol.socket,
        "getaddrinfo",
        lambda host, *_args, **_kw: [
            (None, None, None, None, (addresses[host.split(".")[0]], 443))
        ],
    )

    def private(host, ip, method, path, headers, data, before_send, *, metadata=None):
        nonlocal version, state, lease, drop_stop_rotation_ack
        assert ip == addresses[host.split(".")[0]]
        if ip == "10.0.0.3":
            if "If-Match" in headers:
                if headers["If-Match"] != f'"{version}"':
                    raise ValueError("stale")
                if headers.get("x-ms-lease-id") != lease:
                    raise ValueError("lease mismatch")
            if path == "/admission/slot.json?comp=lease":
                assert method == "PUT" and not data and headers["x-ms-lease-action"] == "change"
                if interrupt_rotation:
                    raise protocol.PreconditionFailed()
                lease = headers["x-ms-proposed-lease-id"]
                assert lease == str(
                    uuid5(NAMESPACE_URL, controller["CONTROL_STATE"] + f'/slot.json#"{version}"')
                )
                if (
                    drop_stop_rotation_ack
                    and state["run"]
                    and state["run"].get("stop_delivery") == "possibly_sent"
                ):
                    drop_stop_rotation_ack = False
                    raise TimeoutError()
                return b"", f'"{version}"'
            assert path == "/admission/slot.json"
            if metadata is not None:
                metadata["modified"] = azure.formatdate(now, usegmt=True)
            if method == "PUT":
                assert "If-Match" in headers
                state = json.loads(data)
                version += 1
            return protocol.encoded(state), f'"{version}"'
        assert method == "POST"
        before_send()
        assert state["run"]["sending"] in state["run"]["pending_calls"]
        kind = state["run"]["pending_calls"][state["run"]["sending"]]
        assert json.loads(data) == worker.payloads()[kind]
        assert host == settings[("MODEL" if kind == "model" else "LANGUAGE") + "_ENDPOINT"][8:]
        providers.append(kind)
        if fault == kind == "model":
            return b'{"model":"sentinel",' + protocol.encoded(responses()[kind])[1:], ""
        response = responses()[kind]
        if fault == kind == "pii":
            response["results"]["documents"][0]["entities"].append({"text": "sentinel"})
        return protocol.encoded(response), ""

    monkeypatch.setattr(azure, "private_request", private)
    monkeypatch.setattr(worker, "private_request", private)
    async_client = httpx.AsyncClient

    async def service(request):
        async with async_client(transport=httpx.ASGITransport(app=app)) as client:
            return await client.send(request)

    def transport(request):
        url = request.url
        if url.host == "localhost":
            assert request.headers["x-identity-header"] == "fixture"
            resource = url.params["resource"]
            if resource == azure.ARM + "/" and state["run"] and not posts:
                if fault == "large_identity":
                    return httpx.Response(200, stream=oversized)
                if fault == "expiry":
                    ctl.now = lambda: binding["deadline"]
                if fault == "cancel":
                    ctl.cancel_dispatch(binding)
            assert (
                url.params["client_id"]
                == {
                    "api://control-api": "job-client",
                    "https://cognitiveservices.azure.com": "job-client",
                    "https://storage.azure.com/": "control-client",
                    "https://management.azure.com/": "control-client",
                }[resource]
            )
            return httpx.Response(
                200,
                json={
                    "resource": resource,
                    "client_id": url.params["client_id"],
                    "access_token": principal("job")
                    if resource == "api://control-api"
                    else "fixture",
                },
            )
        if url.host == "management.azure.com":
            assert url.params["api-version"] == "2026-07-01" and not request.content
            if request.method == "POST":
                if url.path == job + "/start" and fault == "connect":
                    ctl.now = lambda: binding["deadline"]
                if trace := request.extensions.get("trace"):
                    trace("http11.send_request_headers.started", {})
                if url.path.endswith("/stop"):
                    assert state["run"]["stop_intent"]
                    assert state["run"]["stop_delivery"] == "possibly_sent"
                posts.append(url.path)
                if url.path == job + "/start":
                    if fault == "late_response":
                        ctl.now = lambda: binding["deadline"]
                    if fault == "lost_response":
                        raise TimeoutError()
                    if fault == "async_start":
                        return httpx.Response(
                            202,
                            headers={
                                "Location": "https://management.azure.com/fixture-operation",
                                "Retry-After": "1",
                            },
                        )
                    if fault == "large_start":
                        return httpx.Response(200, stream=oversized)
                return httpx.Response(200, json=started)
            if url.path == job:
                return httpx.Response(
                    200,
                    json={
                        "id": job,
                        "properties": {
                            "template": template,
                            "configuration": {
                                "triggerType": "Manual",
                                "replicaTimeout": 1800,
                                "replicaRetryLimit": 0,
                                "manualTriggerConfig": {
                                    "replicaCompletionCount": 1,
                                    "parallelism": 1,
                                },
                            },
                        },
                        "identity": {
                            "type": "UserAssigned",
                            "userAssignedIdentities": {"job-identity": {}},
                        },
                    },
                )
            assert url.path == started["id"]
            return httpx.Response(
                200,
                json={
                    **started,
                    "properties": {
                        "status": "Running",
                        "template": template,
                    },
                },
            )
        assert str(url).startswith(settings["CONTROL_ORIGIN"])
        if fault == "receipt" and url.path == "/v1/receipt":
            raw = request.content.replace(b'"model":true', b'"model":"sentinel","model":true')
            assert raw != request.content
            request = httpx.Request(
                "POST",
                url,
                content=raw,
                headers={"Authorization": request.headers["Authorization"]},
            )
        with monkeypatch.context() as control_env:
            control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
            response = asyncio.run(service(request))
        if fault == "claim" and url.path == "/v1/claim":
            raw = b'{"fence":"sentinel",' + response.content[1:]
            return httpx.Response(200, content=raw)
        if fault == "large_check" and url.path == "/v1/check":
            return httpx.Response(200, stream=oversized)
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content
        )

    class AsyncOversized(httpx.AsyncByteStream):
        async def __aiter__(self):
            for chunk in oversized:
                yield chunk

        async def aclose(self):
            oversized.close()

    async def azure_transport(request):
        if trace := request.extensions.pop("trace", None):
            if request.url.path == job + "/start" and fault == "connect":
                ctl.now = lambda: binding["deadline"]
            await trace("http11.send_request_headers.started", {})
        response = await asyncio.to_thread(transport, request)
        if response.stream is oversized:
            return httpx.Response(response.status_code, stream=AsyncOversized())
        return response

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(async_client, transport=httpx.MockTransport(azure_transport))
    )
    monkeypatch.setattr(
        httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(transport))
    )

    def dispatch(path, body, name="caller", audience=None, method="POST"):
        grant = sign(
            azure.GITHUB,
            audience or protocol.audience("control-api", method, path, binding, body),
            sub="repo:PerfectThymeTech@101/allegro@1430241032:environment:int-evaluation",
            repository_id="1430241032",
            repository_owner_id="101",
            ref="refs/heads/main",
            environment="int-evaluation",
            workflow_ref=f"PerfectThymeTech/allegro/{release['workflow']}@refs/heads/main",
            workflow_sha=release["control_sha"]
            if fault == "publisher_claim"
            else binding["run_control_sha"],
            sha=binding["run_control_sha"],
            event_name="workflow_dispatch",
            run_id=str(binding["run_id"]),
            run_attempt="1",
            runner_environment="github-hosted",
        )
        with httpx.Client() as client:
            return client.request(
                method,
                settings["CONTROL_ORIGIN"] + path,
                json=body if method == "POST" else None,
                headers={"Authorization": "Bearer " + principal(name), "X-Run-Grant": grant},
            )

    if fault == "activation_hold":
        assert dispatch("/v1/runs", binding).status_code == 403
        assert not state["used"] and not posts
        state.update(frozen=True, consumers=0)
        with monkeypatch.context() as control_env:
            control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
            with pytest.raises(Unproven):
                azure.configure().maintenance("unfreeze")
            with pytest.raises(ValueError, match="synthetic_activation_blocked"):
                ctl.maintenance("unfreeze")
            assert ctl.maintenance("freeze")["frozen"]
        assert state["frozen"] and not posts
        return

    # Exercise the post-qualification path only against the offline adapters.
    monkeypatch.setattr(protocol, "ACTIVATION_BLOCKERS", ())
    if fault in ("publisher_grant", "publisher_claim"):
        if fault == "publisher_grant":
            binding["run_control_sha"] = release["control_sha"]
        assert dispatch("/v1/runs", binding).status_code == 403
        assert not state["used"] and not posts
        return
    with monkeypatch.context() as control_env, pytest.raises(ValueError, match="stale"):
        control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
        assert ctl.store.read()[2] == now
        ctl.store.write(state, '"0"')
    assert dispatch("/v1/runs", binding, "job").status_code == 403
    assert dispatch("/v1/runs", binding, audience="other").status_code == 403
    binding.update(run_id=104, execution_ref="c" * 32, nonce="d" * 32)
    cancel = "/v1/runs/" + binding["execution_ref"] + "/cancel"
    assert dispatch(cancel, binding, audience="other").status_code == 403
    assert dispatch(cancel, {**binding, "execution_ref": "e" * 32}).status_code == 403
    assert not state["used"]
    # Every process start is untrusted: without a verifier nothing admits or cancels.
    app.control = azure.configure()
    assert dispatch("/v1/runs", binding).status_code == 403
    assert dispatch(cancel, binding).status_code == 403
    assert not state["used"] and not posts
    app.control = ctl
    assert dispatch(cancel, binding).status_code == 200

    def check_recovery():
        nonlocal state, version, lease
        saved = state, version, lease
        with monkeypatch.context() as control_env:
            control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
            recovered = azure.configure()
            if state["run"] is not None:
                # Another owner's run is never read for repair or resumption without proof.
                with pytest.raises(Unproven):
                    recovered.read()
                recovered.continuity = witness(recovered)
            assert recovered.read()[0] == state
            # An interrupted handoff leaves a new ETag but the previous lease.
            version += 1
            with pytest.raises(ValueError, match="lease mismatch"):
                azure.configure().read()
            state, version = initial, 1
            with pytest.raises(ValueError, match="lease mismatch"):
                azure.configure().start(binding)
            state, version, lease = saved

    check_recovery()
    assert dispatch("/v1/runs", binding).status_code == 403
    binding.update(run_id=105, execution_ref="a" * 32, nonce="b" * 32)
    assert not posts
    if fault in (
        "expiry",
        "cancel",
        "connect",
        "late_response",
        "lost_response",
        "async_start",
        "large_start",
        "large_identity",
    ):
        assert dispatch("/v1/runs", binding).status_code == 403
        run = state["run"]
        assert run["status"] == "fail" and not providers
        if fault in ("large_start", "large_identity"):
            assert oversized.events == ["limit", "overflow", "closed"]
            assert "sentinel" not in str(capsys.readouterr())
        if fault in ("expiry", "cancel", "connect", "large_identity"):
            assert not posts and run["cleanup"] == "confirmed" and run["host_id"] is None
            assert "terminated_at" not in run
        else:
            assert run["cleanup"] == "quarantined"
            assert posts == [job + "/start"] + (
                [started["id"] + "/stop"] if fault == "late_response" else []
            )
        assert dispatch("/v1/runs", binding).status_code == 403
        assert posts.count(job + "/start") <= 1
        if fault == "async_start":
            assert run["host_id"] is None
            fresh = {**binding, "run_id": 106, "execution_ref": "e" * 32, "nonce": "f" * 32}
            assert dispatch("/v1/runs", fresh).status_code == 403
            assert posts == [job + "/start"]
        return
    assert dispatch("/v1/runs", binding).status_code == 200
    check_recovery()
    if fault == "stop_rotation_ack":
        from synthetic_control.execution import reconcile

        cancel = "/v1/runs/" + binding["execution_ref"] + "/cancel"
        assert dispatch(cancel, binding).status_code == 403
        assert not drop_stop_rotation_ack and posts == [job + "/start"]
        # The committed checkpoint lost its acknowledgement: never prove it unsent.
        assert state["run"]["stop_delivery"] == "possibly_sent"
        assert state["run"]["cleanup"] == "quarantined"
        with monkeypatch.context() as control_env:
            control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
            seen = version
            reconcile(azure.configure())  # A fresh process proves neither the slot nor a Stop.
            assert posts == [job + "/start"] and version == seen
            for _ in range(2):
                reconcile(ctl)
        assert posts == [job + "/start"]
        assert state["run"]["stop_delivery"] == "possibly_sent"
        assert state["run"]["cleanup"] == "quarantined"
        return
    addresses["model"] = "192.0.2.1"
    with pytest.raises(ValueError):
        worker.send("model", worker.payloads()["model"], lambda: None)
    addresses["model"] = settings["MODEL_PRIVATE_IP"]
    assert not providers

    def evaluate(data, message):
        client = worker.Client(message, worker.send, time.time, data["deadline"])
        return worker.score({k: client.call(k, v) for k, v in worker.payloads().items()})

    if not hasattr(supervisor.signal, "setitimer"):
        portable_timer(supervisor, monkeypatch)
    outcome = supervisor.run(started["name"], supervisor.post, evaluate)
    if fault:
        assert outcome == 1 and state["run"]["receipt"] is None
        if fault == "large_check":
            assert oversized.events == ["limit", "overflow", "closed"]
            # The control reply was unusable, but the payload was never sent.
            run = state["run"]
            assert not providers and not run["pending_calls"] and not run.get("sending")
            assert run["incomplete"] and run["model_calls"] == 1 and not run.get("completed")
            assert "sentinel" not in str(capsys.readouterr())
            return
        expected = {"claim": [], "model": ["model"]}.get(fault, ["model", "detection", "pii"])
        assert providers == expected
        assert "sentinel" not in str(capsys.readouterr())
        return
    assert outcome == 0
    assert state["run"]["receipt"] and sorted(providers) == ["detection", "model", "pii"]
    path = "/v1/runs/" + binding["execution_ref"]
    assert dispatch(path, {}, method="GET").json() == {
        "status": "pending",
        "execution_ref": binding["execution_ref"],
    }
    projection = protocol.digest(protocol.summary(binding, "pass"))
    assert dispatch(path + "/confirm", {"projection": projection}).status_code == 403
    assert "decision" not in state["run"]
    app.control = azure.configure()
    cancel = "/v1/runs/" + binding["execution_ref"] + "/cancel"
    assert dispatch(cancel, binding).status_code == 403
    assert posts == [job + "/start"]
    app.control.continuity = witness(app.control)
    assert dispatch(cancel, binding).status_code == 200
    assert posts == [job + "/start", started["id"] + "/stop"]
    assert state["run"]["cleanup"] != "confirmed"
    interrupt_rotation = True
    with monkeypatch.context() as control_env:
        control_env.setenv("AZURE_CLIENT_ID", controller["AZURE_CLIENT_ID"])
        before = version
        with pytest.raises(ValueError, match="synthetic_continuity_lost"):
            app.control.store.write(state, f'"{version}"')
        assert version == before + 1
        with pytest.raises(ValueError, match="lease mismatch"):
            azure.configure().read()


class DeploymentSlot:
    """A deployment-only initializer and the narrower leased controller transport."""

    def __init__(self, origin):
        self.url = origin + "/slot.json"
        self.state = {}
        self.tag = self.lease = None
        self.acquisitions = 0
        self.verified = False

    def create(self):
        from synthetic_protocol import PreconditionFailed

        if self.tag is not None:  # If-None-Match: *
            raise PreconditionFailed()
        self.tag = '"initial"'
        self.state = {
            "frozen": True,
            "alerts_verified": False,
            "run": None,
            "fence": 0,
            "exposure": 0,
            "consumers": 0,
            "charges": [],
            "rate_history": [],
            "used": {},
        }
        return self.tag

    def acquire(self, tag, proposed, duration):
        from synthetic_protocol import PreconditionFailed

        assert duration == -1
        if self.tag != tag or self.lease is not None:
            raise PreconditionFailed()
        self.acquisitions += 1
        self.lease = proposed
        return proposed

    def initialize(self, blob, fault):
        tag = self.create()
        if fault == "stale":
            self.tag = '"concurrent"'
        proposed = str(uuid5(NAMESPACE_URL, self.url + "#" + tag))
        acquired = self.acquire(tag, proposed, -1)
        if fault == "lost":
            raise TimeoutError()
        assert acquired == proposed
        if fault == "readback":
            self.tag = '"changed"'
        state, current, _ = blob.read()
        assert current == tag and state == self.state
        self.verified = True

    def controller_request(
        self, host, ip, method, path, headers, data, before_send, *, metadata=None
    ):
        from synthetic_protocol import PreconditionFailed, encoded

        assert "x-ms-lease-action" not in headers or headers["x-ms-lease-action"] == "change"
        if method == "HEAD":
            return b"", self.tag
        if (
            not self.lease
            or headers["If-Match"] != self.tag
            or headers["x-ms-lease-id"] != self.lease
        ):
            raise PreconditionFailed()
        if path == "/admission/slot.json?comp=lease":
            assert method == "PUT" and headers["x-ms-lease-action"] == "change"
            self.lease = headers["x-ms-proposed-lease-id"]
            assert self.lease == str(uuid5(NAMESPACE_URL, self.url + "#" + self.tag))
            return b"", self.tag
        assert path == "/admission/slot.json"
        if method == "GET":
            return encoded(self.state), self.tag
        assert method == "PUT" and self.verified
        self.state, self.tag = json.loads(data), '"updated"'
        return b"", self.tag


@pytest.mark.quick
@pytest.mark.parametrize(
    "fault", [None, "exists", "stale", "lost", "readback", "missing", "restore"]
)
def test_only_deployment_can_initialize_the_frozen_slot(monkeypatch, fault):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "tools"))
    from synthetic_control import azure
    from synthetic_protocol import PreconditionFailed

    origin = "https://fixture.blob.core.windows.net/admission"
    monkeypatch.setattr(azure, "ENV", {"CONTROL_STATE": origin, "CONTROL_PRIVATE_IP": "10.0.0.3"})
    monkeypatch.setattr(azure, "private_host", lambda *_: "fixture.blob.core.windows.net")
    monkeypatch.setattr(azure, "identity", lambda *_: "fixture")
    slot = DeploymentSlot(origin)
    monkeypatch.setattr(azure, "private_request", slot.controller_request)
    if fault == "exists":
        slot.create()
    if fault in {"exists", "stale", "lost", "readback"}:
        with pytest.raises(TimeoutError if fault == "lost" else PreconditionFailed):
            slot.initialize(azure.Blob(), fault)
        assert slot.acquisitions == int(fault in {"lost", "readback"})
        assert slot.state["frozen"] and not slot.state["fence"]
        assert not slot.verified
        return

    slot.initialize(azure.Blob(), fault)
    state, tag, _ = azure.Blob().read()
    assert slot.verified and state["frozen"] and state["fence"] == 0 and state["run"] is None
    azure.Blob().write({**state, "alerts_verified": True}, tag)
    updated, current, _ = azure.Blob().read()
    assert updated["alerts_verified"] and current != tag
    with pytest.raises(PreconditionFailed):
        azure.Blob().write(state, tag)
    if fault == "restore":
        slot.tag, slot.state = tag, state
    if fault == "missing":
        slot.lease = None
    if fault:
        with pytest.raises(PreconditionFailed):
            azure.Blob().read()
    assert slot.acquisitions == 1


@pytest.mark.quick
def test_receipt_precedes_subsecond_exit_without_extending_deadline(monkeypatch):
    from datetime import UTC, datetime

    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "tests"))
    from synthetic_control import azure, execution
    from synthetic_fixtures import (
        RUN_CONTROL_SHA,
        arm_responses,
        fixed_clock,
        synthetic_environment,
    )

    record = synthetic_environment()
    sizing, release = record["sizing"], record["release"]
    sizing["schedule"]["model_calls"] = release["expected_calls"]["model"]
    settings = {
        "RELEASE": json.dumps(release),
        "SIZING_FINGERPRINT": sizing["fingerprint"],
        "SCHEDULE": json.dumps(sizing["schedule"]),
        "WORKLOAD_LIMITS": json.dumps(sizing["workloads"]["ci"]),
    }
    monkeypatch.setattr(
        azure,
        "ENV",
        {
            **settings,
            "ADMISSION": "frozen",
            "JOB_SETTINGS": json.dumps(settings),
            "RUN_CONTROL_SHA": RUN_CONTROL_SHA,
            "COST_CONTROLS": json.dumps(sizing["cost_controls"]),
            "JOB_ID": "job",
            "JOB_IDENTITY": "identity",
        },
    )
    clock = [fixed_clock(539.75).timestamp()]
    monkeypatch.setattr(
        azure, "time", SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0])
    )
    control = azure.configure()
    arm = arm_responses()
    deadline = fixed_clock(1800).timestamp()
    binding = {"release": release, "requested_at": fixed_clock().timestamp(), "deadline": deadline}
    run = {
        "binding": binding,
        "fence": 1,
        "start_owner": control.owner,
        "host_id": arm["start"]["id"],
        "claim": {"hash": "a" * 64},
        "receipt": None,
        "status": "pending",
        "cleanup": "held",
        "stop_at": deadline,
        "pending_calls": {},
        "completed": release["expected_calls"],
        "model_calls": release["expected_calls"]["model"],
    }
    control.operation_ack = control.operation_digest(run)
    receipt = {
        "binding": binding,
        "fence": 1,
        "fixture_hash": release["fixture_hash"],
        "model_version": release["model_version"],
        "counts": release["expected_counts"],
        "checks": {"model": True, "detection": True, "pii": True},
        "complete": True,
        "verdict": "pass",
    }
    execution.finish(control, run, "receipt", receipt)
    props = arm["execution"]["properties"]
    props["status"] = "Succeeded"
    clock[0] += 0.5
    assert execution.successful_exit(run, props, control.now())[0] == fixed_clock(540).timestamp()
    props["endTime"] = datetime.fromtimestamp(clock[0] - 0.6, UTC).isoformat()
    with pytest.raises(ValueError):
        execution.successful_exit(run, props, control.now())
    clock[0] = deadline - 0.5
    with pytest.raises(ValueError):
        control.live(run)


@pytest.mark.quick
@pytest.mark.parametrize("fault", [None, "suite", "profile", "missing", "counts", "calls"])
def test_controller_configures_only_the_reviewed_smoke_profile(monkeypatch, fault):
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "tests"))
    from synthetic_control import azure
    from synthetic_fixtures import RUN_CONTROL_SHA, substitute, synthetic_environment

    record = synthetic_environment()
    sizing = record["sizing"]
    release = substitute(record["release"], fault) if fault else record["release"]
    settings = {
        "RELEASE": json.dumps(release),
        "SIZING_FINGERPRINT": sizing["fingerprint"],
        "SCHEDULE": json.dumps(sizing["schedule"]),
        "WORKLOAD_LIMITS": json.dumps(sizing["workloads"]["ci"]),
    }
    monkeypatch.setattr(
        azure,
        "ENV",
        {
            **settings,
            "ADMISSION": "frozen",
            "JOB_SETTINGS": json.dumps(settings),
            "RUN_CONTROL_SHA": RUN_CONTROL_SHA,
            "COST_CONTROLS": json.dumps(sizing["cost_controls"]),
            "JOB_ID": "job",
            "JOB_IDENTITY": "identity",
        },
    )
    if fault is None:
        assert azure.configure().record["release"] == release
        return
    with pytest.raises(ValueError, match="synthetic_request_refused"):
        azure.configure()


@pytest.mark.quick
@pytest.mark.parametrize("status", [200, 202, 204, 400])
def test_named_stop_uses_arm_transport(monkeypatch, status):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "tools"))
    from synthetic_control import azure

    events = []
    path = "/jobs/fixture/executions/run-1/stop"
    monkeypatch.setattr(azure, "ENV", {"JOB_ID": "/jobs/fixture"})
    monkeypatch.setattr(azure, "identity", lambda _: "fixture")

    async def transport(request):
        assert request.url.host == "management.azure.com" and request.url.path == path
        assert request.method == "POST" and not request.content
        await request.extensions["trace"]("http11.send_request_headers.started", {})
        return httpx.Response(status)

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(transport))
    )
    stop = partial(azure.arm, "POST", path, before_stop=lambda: events.append("checked"))
    if status == 400:
        with pytest.raises(ValueError):
            stop()
    else:
        assert stop() == {}
    assert events == ["checked"]


@pytest.mark.quick
def test_arm_start_checks_once_at_header_write(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "tools"))
    from synthetic_control import azure

    events = []
    monkeypatch.setattr(azure, "ENV", {"JOB_ID": "/jobs/fixture"})
    monkeypatch.setattr(azure, "identity", lambda _: "fixture")

    async def transport(request):
        events.append("connected")
        await request.extensions["trace"]("http11.send_request_headers.started", {})
        events.append("sent")
        return httpx.Response(202)

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(transport))
    )
    assert azure.arm(
        "POST", "/jobs/fixture/start", before_start=lambda: events.append("checked")
    ) == {"status": 202}
    assert events == ["connected", "checked", "sent"]


@pytest.mark.quick
@pytest.mark.parametrize("phase", ["before_checkpoint", "after_checkpoint"])
def test_stop_proves_zero_bytes_only_after_its_checkpoint(monkeypatch, phase):
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    import synthetic_protocol as protocol
    from synthetic_control import azure

    clock = [100.0]
    events = []
    path = "/jobs/fixture/executions/run-1/stop"
    monkeypatch.setattr(protocol, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(azure, "ENV", {"JOB_ID": "/jobs/fixture"})
    monkeypatch.setattr(azure, "identity", lambda _: "fixture")

    async def transport(request):
        if phase == "before_checkpoint":
            clock[0] += 6
        await request.extensions["trace"]("http11.send_request_headers.started", {})
        events.append("sent")
        return httpx.Response(202)

    def checkpoint():
        events.append("checked")
        clock[0] += 6

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(transport))
    )
    with pytest.raises(TimeoutError) as raised:
        azure.arm("POST", path, before_stop=checkpoint)
    # Only an abort after the committed checkpoint and before any header byte proves unsent.
    assert isinstance(raised.value, protocol.PayloadNotSent) == (phase == "after_checkpoint")
    assert events == ([] if phase == "before_checkpoint" else ["checked"])


@pytest.mark.quick
@pytest.mark.parametrize(
    "phase", ["identity_headers", "identity_body", "arm_headers", "arm_body", "ok"]
)
def test_azure_requests_share_one_deadline(monkeypatch, phase):
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    import synthetic_protocol as protocol
    from synthetic_control import azure

    clock = [100.0]
    monkeypatch.setattr(protocol, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setenv("IDENTITY_ENDPOINT", "http://localhost/identity")
    monkeypatch.setenv("IDENTITY_HEADER", "fixture")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setattr(azure, "ENV", {"JOB_ID": "/jobs/fixture"})
    calls, closed = [], []

    class Trickle(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, service, body):
            self.service, self.body = service, body

        def __iter__(self):
            for i in range(4):
                if phase == self.service + "_body":
                    clock[0] += 1
                yield b" " if i < 3 else self.body

        async def __aiter__(self):
            for chunk in self:
                yield chunk

        def close(self):
            closed.append(self.service)

        async def aclose(self):
            self.close()

    def respond(request):
        service = "identity" if request.url.host == "localhost" else "arm"
        calls.append(service)
        clock[0] += 2 if service == "identity" else 0.5
        if phase == service + "_headers":
            clock[0] += 3
        body = (
            {"resource": azure.ARM, "client_id": "client", "access_token": "fixture"}
            if service == "identity"
            else {"id": "/jobs/fixture"}
        )
        return httpx.Response(200, stream=Trickle(service, protocol.encoded(body)))

    for name in ("Client", "AsyncClient"):
        monkeypatch.setattr(
            httpx, name, partial(getattr(httpx, name), transport=httpx.MockTransport(respond))
        )
    if phase == "ok":
        assert azure.arm("GET", "/jobs/fixture") == {"id": "/jobs/fixture"}
    else:
        with pytest.raises(TimeoutError):
            azure.arm("GET", "/jobs/fixture")
    assert calls == (["identity"] if phase.startswith("identity") else ["identity", "arm"])
    assert closed == calls


@pytest.mark.quick
@pytest.mark.parametrize("phase", ["headers", "body"])
def test_azure_deadline_cancels_blocked_io(monkeypatch, phase):
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    import synthetic_protocol as protocol

    events = []

    async def stall():
        try:
            await asyncio.sleep(2)
        except asyncio.CancelledError:
            events.append("cancelled")
            raise
        pytest.fail("the blocked operation was not interrupted")

    class Blocked(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"{"
            await stall()

        async def aclose(self):
            events.append("closed")

    async def respond(request):
        if phase == "headers":
            await stall()
        return httpx.Response(200, stream=Blocked())

    monkeypatch.setattr(
        httpx, "AsyncClient", partial(httpx.AsyncClient, transport=httpx.MockTransport(respond))
    )
    with protocol._azure_deadline.set(time.monotonic() + 0.25), pytest.raises(TimeoutError):
        protocol.azure_response("GET", "https://fixture.invalid", {}, 100)
    assert events == (["cancelled"] if phase == "headers" else ["cancelled", "closed"])


@pytest.mark.quick
@pytest.mark.parametrize(
    "case",
    [
        "direct",
        "bound",
        "redirect",
        "scope",
        "origin",
        "credentials",
        "query",
        "duplicate",
        "substitution",
        "wrong_job",
        "ambiguous",
        "wait",
        "long_wait",
        "large",
        "denied",
        "lost",
        "uncertain",
    ],
)
def test_offline_original_start(monkeypatch, case, capsys, caplog):
    caplog.set_level("INFO", logger="httpx")
    tools = Path(__file__).resolve().parents[3] / "tools"
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "tests"))
    from synthetic_control import azure
    from synthetic_fixtures import OversizedResponse, arm_responses

    child = arm_responses()["start"]
    job = child["id"].split("/executions/")[0]
    handle = "d" * 32
    origin = "https://controller.invalid"
    url = origin + job + "/operations/" + handle
    pending = {"status": "pending", "operation": url, "wait": 2}
    bound = {"status": "bound", **child}
    oversized = OversizedResponse(65536)
    calls, fences = [], []

    def reply(request):
        calls.append((request.method, str(request.url)))
        assert fences == [True] and not request.content
        assert request.headers["Authorization"] == "Bearer offline"
        if request.method == "POST":
            if case == "direct":
                return httpx.Response(200, json=bound)
            if case == "redirect":
                return httpx.Response(307, headers={"Location": url})
            if case == "duplicate":
                return httpx.Response(202, content=b'{"wait":1,' + json.dumps(pending)[1:].encode())
            invalid = {
                "scope": url.replace(job, job + "-other"),
                "origin": url.replace(origin, "https://other.invalid"),
                "credentials": url.replace("://", "://user@"),
                "query": url + "?key=sentinel",
            }
            return httpx.Response(202, json={**pending, "operation": invalid.get(case, url)})
        assert request.extensions["timeout"]["read"] == 3
        if case == "lost":
            raise httpx.ReadTimeout("sentinel " + url)
        if case == "large":
            return httpx.Response(200, stream=oversized)
        if case == "denied":
            return httpx.Response(403, json={"error": "sentinel"})
        result = {
            "substitution": {**pending, "operation": url[:-1] + "e"},
            "wrong_job": {**bound, "id": child["id"].replace(job, job + "-other")},
            "ambiguous": {**bound, "wait": 1},
            "wait": {**pending, "wait": True},
            "long_wait": {**pending, "wait": 61},
            "uncertain": {"status": "uncertain"},
        }.get(case, pending if len(calls) == 2 else bound)
        return httpx.Response(200, json={"operation": url, **result})

    adapter = azure.OfflineStart(reply)

    def resolve():
        first = adapter.start(job, lambda: fences.append(True))
        if case == "direct":
            return first
        assert first.handle == handle and first.wait == 2 and handle not in repr(first)
        result = adapter.read(job, first.handle, 3)
        if case == "bound":
            assert result == first
            return adapter.read(job, first.handle, 3)
        return result

    if case in ("direct", "bound"):
        assert resolve() == child
    else:
        with pytest.raises(ValueError, match="^synthetic_operation_uncertain$"):
            resolve()
    reads = (
        0
        if case in ("direct", "redirect", "scope", "origin", "credentials", "query", "duplicate")
        else 2
        if case == "bound"
        else 1
    )
    with pytest.raises(ValueError):
        adapter.read(job, "../" + handle, 3)
    assert calls == [("POST", origin + job + "/start")] + [("GET", url)] * reads
    if case == "large":
        assert oversized.events == ["limit", "overflow", "closed"]
    captured = capsys.readouterr()
    assert not any(
        s in captured.out + captured.err + caplog.text
        for s in (handle, "Bearer offline", "sentinel")
    )
