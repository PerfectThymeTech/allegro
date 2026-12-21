"""Protected dispatch must not confuse a launch, projection or stale reply with success."""

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx
import pytest
from synthetic_fixtures import (
    RUN_CONTROL_SHA,
    OversizedResponse,
    fixed_clock,
    github_responses,
    protected_promotion,
    redaction_sentinels,
    successful_exit,
    synthetic_environment,
)
from test_synthetic_controller import control as control
from test_synthetic_controller import original as original
from test_synthetic_publication import image
from test_synthetic_worker import responses
from test_terraform_delivery import delivery_case as delivery_case
from test_terraform_delivery import evaluation_case as evaluation_case
from test_terraform_delivery import execution_case as execution_case


@pytest.mark.parametrize(
    "holds",
    [
        ("async_start_binding",),
        ("preservation_plan",),
        ("async_start_binding", "preservation_plan"),
    ],
)
def test_activation_holds_block_reservation_and_unfreeze(control, monkeypatch, holds):
    import synthetic_protocol

    monkeypatch.setattr(synthetic_protocol, "ACTIVATION_BLOCKERS", holds)
    control.store.value["consumers"] = 0
    for frozen in (False, True):
        control.store.value["frozen"] = frozen
        before = control.store.read()
        with pytest.raises(ValueError, match="^synthetic_activation_blocked$"):
            if frozen:
                control.maintenance("unfreeze")
            else:
                control.reserve_slot(control.binding)
        assert control.store.read() == before
        assert not control.calls


@pytest.fixture
def caller(monkeypatch):
    tools = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "scripts"))
    from scripts import synthetic_control

    return synthetic_control


@pytest.fixture
def hosted(caller, execution_case, evaluation_case, monkeypatch, request):
    import synthetic_publication as publication
    from synthetic_evidence import sizing_fingerprint

    _, inputs, values, *_ = execution_case
    inputs = replace(inputs, environment="int")
    _, deliver, commands, record, _, _, _, app = evaluation_case
    release, control = record["release"], app["synthetic_controller"]
    github = github_responses()
    main = values["GITHUB_SHA"]
    owner = {"type": "User", "id": 103, "login": "owner"}
    actor = github["pull"]["user"]
    dispatch = github["dispatch"]
    dispatch.update(actor=actor, created_at=datetime.now(UTC).isoformat())
    today = datetime.now(UTC).date().isoformat()
    for item in record["evidence"]:
        item["observed"] = today
    for workload in record["sizing"]["workloads"].values():
        for source in workload["sources"]:
            source["observed"] = today
    record["sizing"]["prices"]["observed"] = today
    monkeypatch.setattr(evaluation_case[0], "utc_today", lambda: datetime.now(UTC).date())
    images = {release["image"]: b"evaluation", publication.CONTROL: b"control"}
    release["digest"], control["digest"] = map(publication.sha, images.values())
    record["sizing"]["fingerprint"] = sizing_fingerprint(
        record, inputs.variables["environment"]["subscription_id"]
    )
    config = inputs.fingerprint
    source = control["source_sha"]
    promotion = {
        **dispatch,
        "id": 106,
        "path": ".github/workflows/synthetic-control.yml",
        "head_sha": source,
        "conclusion": "success",
    }

    def approval(comment, environment="int"):
        return {
            "user": owner,
            "comment": comment,
            "state": "approved",
            "environments": [{"name": environment}],
        }

    def jobs(sha, key):
        return {
            "total_count": 1,
            "jobs": [
                {
                    "name": "verified-" + key,
                    "head_sha": sha,
                    "labels": ["ubuntu-24.04"],
                    "conclusion": "success",
                }
            ],
        }

    api = {
        "branches/main": {"protected": True, "commit": {"sha": main}},
        "pulls/101": github["pull"],
        "pulls/101/reviews?per_page=100&page=1": github["reviews"],
        "commits/" + release["source_sha"]: github["commit"],
        "commits/" + source: {"author": actor},
        "collaborators/fixture-reviewer/permission": github["permission"],
        "collaborators/fixture-author/permission": {"user": actor, "permission": "write"},
        "actions/artifacts/104": github["artifact"],
        "actions/runs/103": {
            **dispatch,
            "id": 103,
            "head_sha": release["control_sha"],
            "conclusion": "success",
        },
        "actions/runs/103/attempts/1/jobs?per_page=100": jobs(
            release["control_sha"], caller.digest(release)
        ),
        (
            f"actions/workflows/synthetic-control.yml/runs?head_sha={source}"
            "&status=success&per_page=100&page=1"
        ): {
            "total_count": 1,
            "workflow_runs": [promotion],
        },
        "actions/runs/106/attempts/1/jobs?per_page=100": jobs(source, control["digest"][7:]),
        "actions/runs/106/approvals": [
            approval(
                f"synthetic-control {source} {control['digest']} {config} permissions exposure"
            )
        ],
        "actions/runs/123/approvals": [approval(f"synthetic-plan {config} run-control {main}")],
        "actions/runs/105": dispatch,
        "actions/runs/105/approvals": [
            approval(caller.approval_key(dispatch, record), caller.ENVIRONMENT)
        ],
        "environments/int-evaluation": {
            "can_admins_bypass": False,
            "deployment_branch_policy": {"custom_branch_policies": True},
            "protection_rules": [
                {
                    "type": "required_reviewers",
                    "prevent_self_review": True,
                    "reviewers": [{"type": "User", "reviewer": owner}],
                }
            ],
        },
        "environments/int-evaluation/deployment-branch-policies": {
            "total_count": 1,
            "branch_policies": [{"name": "main", "type": "branch"}],
        },
    }
    origin = "https://fixture-control.test.swedencentral.azurecontainerapps.io"
    domain = "test.swedencentral.azurecontainerapps.io"
    manifest = {
        "environment": "int",
        "resource_group_name": app["resource_group_name"],
        "services": {
            "container_environment": (
                f"/subscriptions/{inputs.variables['environment']['subscription_id']}"
                f"/resourceGroups/{app['resource_group_name']}/providers/Microsoft.App"
                f"/managedEnvironments/{app['container_apps']['environment_name']}"
            )
        },
        "container_apps": {
            name: {"name": value["app_name"], "host": value["app_name"] + "." + domain}
            for name, value in app["container_apps"].items()
            if name in ("runtime", "management")
        },
    }
    fault = getattr(request, "param", "")
    oversized = fault.startswith("oversize:")
    host = fault.removeprefix("oversize:")
    stream = OversizedResponse(4 * 1024**2 if host == "api.github.com" else 16384)
    audiences, routes, binding = [], [], {}

    def respond(request):
        url = str(request.url)
        if oversized and request.url.host == host and not request.url.path.endswith("/cancel"):
            routes.append(request.url.path)
            if request.url.path == "/v1/runs":
                binding.update(json.loads(request.content))
            return httpx.Response(200, stream=stream, headers={"Cache-Control": "no-store"})
        if url.startswith(publication.API + "/"):
            assert request.headers["authorization"] == "Bearer " + values["GITHUB_TOKEN"]
            path = url.removeprefix(publication.API + "/")
            if path not in api:
                return httpx.Response(404)
            headers = {}
            if (
                path.startswith("actions/workflows/")
                and path.endswith("&page=1")
                and api[path]["total_count"] > 100
            ):
                headers["Link"] = f'<{url[:-1]}2>; rel="next"'
            return httpx.Response(200, json=api[path], headers=headers)
        if request.url.host == "ghcr.io":
            if request.url.path == "/token":
                assert "authorization" not in request.headers
                return httpx.Response(200, json={"token": "anonymous"})
            repo, digest = request.url.path.removeprefix("/v2/").split("/manifests/")
            return httpx.Response(
                200, content=images["ghcr.io/" + repo], headers={"Docker-Content-Digest": digest}
            )
        if request.url.host == "token.actions.githubusercontent.com":
            audiences.append(request.url.params["audience"])
            return httpx.Response(200, json={"value": "fixture-assertion"})
        if request.url.host == "login.microsoftonline.com":
            assert audiences == ["api://AzureADTokenExchange"]
            assert b"client_assertion=fixture-assertion" in request.content
            return httpx.Response(200, json={"access_token": "fixture-access"})
        assert url.startswith(origin + "/v1/runs")
        path = request.url.path
        routes.append(path)
        body = json.loads(request.content or b"{}")
        if path == "/v1/runs":
            binding.update(body)
        assert request.headers["authorization"].split() == ["Bearer", "fixture-access"]
        assert request.headers["x-run-grant"] == "fixture-assertion"
        assert audiences[-1] == caller.audience(
            control["api_client_id"], request.method, path, binding, body
        )
        result = caller.summary(binding, "pass")
        if path == "/v1/runs":
            result = {"status": "pending", "execution_ref": binding["execution_ref"]}
        elif request.method == "GET":
            result = {"status": "pending", "projection": result}
        elif path.endswith("/cancel"):
            assert body == binding
            return httpx.Response(200, json={"ok": True}, headers={"Cache-Control": "no-store"})
        else:
            assert path.endswith("/confirm") and body == {"projection": caller.digest(result)}
        if (fault == "projection" and request.method == "GET") or (
            fault == "confirm" and path.endswith("/confirm")
        ):
            raw = caller.encoded(result).replace(b'"passed":1', b'"passed":"sentinel","passed":1')
            return httpx.Response(200, content=raw, headers={"Cache-Control": "no-store"})
        return httpx.Response(200, json=result, headers={"Cache-Control": "no-store"})

    monkeypatch.setattr(
        httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(respond))
    )
    for key, value in {
        **values,
        "GITHUB_RUN_ID": "105",
        "GITHUB_WORKFLOW_SHA": RUN_CONTROL_SHA,
        "GITHUB_WORKFLOW_REF": f"{publication.REPO}/{release['workflow']}@refs/heads/main",
    }.items():
        monkeypatch.setenv(key, value)

    def apply(plan):
        api["actions/runs/123/approvals"].append(
            approval(f"synthetic-apply {config} run-control {main} {plan}")
        )
        return deliver("apply", plan)

    raw = caller.encoded(manifest)
    approval_record = protected_promotion(inputs.variables, raw)

    def current():
        return 7, approval_record.copy()

    def run(*, destination=origin, deployed=raw, authority=current, extra=None):
        target = {"operation": "run", "pr": release["pr"], "sha": release["source_sha"]}
        if extra:
            target.update(extra)
        api["branches/main"]["commit"]["sha"] = dispatch["head_sha"]
        monkeypatch.setenv("GITHUB_SHA", dispatch["head_sha"])
        result = caller.dispatch(
            inputs.variables,
            target,
            destination,
            "dispatch-client",
            deployed_manifest=deployed,
            read_promotion=authority,
        )
        if oversized:
            assert stream.events == ["limit", "overflow", "closed"]
        return result

    run.raw = raw
    run.promotion = approval_record
    return api, images, deliver, apply, run, routes, commands


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize(
    "fault", ["other_domain", "path", "missing", "control_sha", "workflow_sha"]
)
def test_dispatch_rejects_unbound_destination_before_token(hosted, caller, monkeypatch, fault):
    api, _, _, _, run, routes, _ = hosted
    monkeypatch.setattr(caller, "oidc", lambda *_: pytest.fail("credential requested"))
    options = {}
    if fault == "missing":
        options["deployed"] = None
    elif fault == "control_sha":
        api["actions/runs/105"]["head_sha"] = "e" * 40
        monkeypatch.setenv("GITHUB_WORKFLOW_SHA", "e" * 40)
    elif fault == "workflow_sha":
        monkeypatch.setenv("GITHUB_WORKFLOW_SHA", "c" * 40)
    else:
        domain = "other" if fault == "other_domain" else "test"
        suffix = "/extra" if fault == "path" else ""
        options["destination"] = (
            f"https://fixture-control.{domain}.swedencentral.azurecontainerapps.io{suffix}"
        )
    assert run(**options)["status"] == "fail"
    assert not routes


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize("promoted", [None, "0" * 40, "c" * 40, "E" * 40])
def test_dispatch_never_defaults_to_publisher(hosted, caller, monkeypatch, promoted):
    _, _, _, _, run, routes, _ = hosted
    monkeypatch.setattr(caller, "oidc", lambda *_: pytest.fail("credential requested"))
    run.promotion["run_control_sha"] = promoted
    assert run()["status"] == "fail"
    assert not routes


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize("fault", ["suite", "profile", "missing", "fixture", "counts", "calls"])
def test_dispatch_refuses_unreviewed_profile_before_token(
    hosted, caller, evaluation_case, monkeypatch, fault
):
    from synthetic_evidence import sizing_fingerprint
    from synthetic_fixtures import substitute

    *_, run, routes, _ = hosted
    record = evaluation_case[3]
    monkeypatch.setattr(caller, "oidc", lambda *_: pytest.fail("credential requested"))
    record["release"] = substitute(record["release"], fault)
    subscription = record["evidence"][0]["value_or_ref"]["subscription_id"]
    record["sizing"]["fingerprint"] = sizing_fingerprint(record, subscription)
    assert run()["status"] == "fail"
    assert not routes


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize(
    "fault",
    [
        "absent",
        "unavailable",
        "stale",
        "environment",
        "deployment",
        "controller",
        "workflow",
        "release_digest",
        "fingerprint",
        "api_client_id",
        "repository_id",
        "malformed_hash",
        "oversized",
        "whitespace",
        "replacement",
        "matching_input",
        "ambiguous",
    ],
)
def test_authenticate_original_manifest_before_parsing_or_io(hosted, caller, monkeypatch, fault):
    _, _, _, _, run, routes, _ = hosted
    monkeypatch.setattr(httpx, "Client", lambda **_: pytest.fail("outbound request"))
    if fault != "ambiguous":
        monkeypatch.setattr(caller, "decoded", lambda _: pytest.fail("unverified parse"))
    options = {}
    if fault == "absent":
        options["authority"] = None
    elif fault == "unavailable":

        def unavailable():
            raise OSError("unavailable")

        options["authority"] = unavailable
    elif fault == "stale":
        run.promotion["version"] -= 1
    elif fault == "malformed_hash":
        run.promotion["manifest_sha256"] = "x" * 64
    elif fault in ("replacement", "matching_input"):
        raw = run.raw.replace(b".test.swedencentral", b".other.swedencentral")
        options.update(
            deployed=raw,
            destination="https://fixture-control.other.swedencentral.azurecontainerapps.io",
        )
        if fault == "matching_input":
            options["extra"] = {"manifest_sha256": hashlib.sha256(raw).hexdigest()}
    elif fault == "whitespace":
        options["deployed"] = run.raw + b"\n"
    elif fault in ("oversized", "ambiguous"):
        raw = (
            b" " * 65536 + run.raw
            if fault == "oversized"
            else b'{"environment":"int",' + run.raw[1:]
        )
        run.promotion["manifest_sha256"] = hashlib.sha256(raw).hexdigest()
        options["deployed"] = raw
    else:
        run.promotion[fault] = "other"
    assert run(**options)["status"] == "fail"
    assert not routes


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
def test_superseded_promotion_during_review_cannot_request_tokens(hosted, caller, monkeypatch):
    _, _, _, _, run, routes, _ = hosted
    monkeypatch.setattr(caller, "oidc", lambda *_: pytest.fail("credential requested"))
    versions = iter([7, 8])

    def current():
        version = next(versions)
        return version, {**run.promotion, "version": version}

    assert run(authority=current)["status"] == "fail"
    assert not routes and not list(versions)


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize(
    "hosted",
    [
        "oversize:api.github.com",
        "oversize:token.actions.githubusercontent.com",
        "oversize:login.microsoftonline.com",
        "oversize:fixture-control.test.swedencentral.azurecontainerapps.io",
    ],
    indirect=True,
)
def test_dispatch_stops_reading_at_limit(hosted, capsys):
    _, _, _, _, run, routes, _ = hosted
    assert run()["status"] == "fail"
    if routes[0] == "/v1/runs":
        assert len(routes) == 2 and routes[1].endswith("/cancel")
    else:
        assert len(routes) == 1
    assert "sentinel" not in str(capsys.readouterr())


@pytest.mark.parametrize(
    "url",
    [
        "https://other.actions.githubusercontent.com/fixture",
        "https://token.actions.githubusercontent.com:9443/fixture",
        "https://user@token.actions.githubusercontent.com/fixture",
        "https://token.actions.githubusercontent.com/fixture#fragment",
        "http://token.actions.githubusercontent.com/fixture",
    ],
)
def test_oidc_rejects_untrusted_authority_before_credentials(caller, monkeypatch, url):
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_URL", url)
    monkeypatch.setenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN", "fixture")
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: pytest.fail("request sent"))
    ) as client:
        with pytest.raises(ValueError, match="synthetic_request_refused"):
            caller.oidc(client, "api://AzureADTokenExchange")


@pytest.mark.parametrize("encoding", ["identity", "gzip"])
def test_bounded_response_checks_encoding_and_exact_limit(caller, encoding):
    stream = OversizedResponse(16384)

    def respond(request):
        assert request.headers["Accept-Encoding"] == "identity"
        return httpx.Response(200, stream=stream, headers={"Content-Encoding": encoding})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        request = client.build_request("GET", "https://fixture.invalid/")
        if encoding == "identity":
            _, body = caller.bounded_response(client, request, 16384 + len(b"sentinel{}"))
            assert body == b" " * 16384 + b"sentinel{}"
        else:
            with pytest.raises(ValueError):
                caller.bounded_response(client, request)
            assert stream.events == ["closed"]


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize("hosted", ["projection", "confirm"], indirect=True)
def test_ambiguous_count_cannot_pass(hosted, capsys):
    _, _, _, _, run, routes, _ = hosted
    result = run()
    assert result["status"] == "fail" and result["counts"] == {"passed": 0, "failed": 1}
    assert routes.count("/v1/runs") == 1 and routes[-1].endswith("/cancel")
    assert "sentinel" not in str((result, capsys.readouterr()))


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "bot_author",
        "multi_page",
        "missing_page",
        "ambiguous",
        "stale",
        "wrong_job",
        "wrong_author",
        "wrong_workflow",
        "duplicate",
    ],
)
def test_configuration_specific_promotion(hosted, fault):
    api, _, deliver, apply, _, _, commands = hosted
    path = next(key for key in api if key.startswith("actions/workflows/"))
    current = api[path]["workflow_runs"][0]
    approval = api["actions/runs/106/approvals"][0]
    old = {**approval, "comment": "synthetic-control previous configuration"}
    count = 100 if fault in ("multi_page", "missing_page") else 1
    others = [{**current, "id": 200 + i} for i in range(count)]
    for other in others:
        api[f"actions/runs/{other['id']}/approvals"] = [old]
    api[path] = {"total_count": count + 1, "workflow_runs": others}
    if count == 1:
        others.append(current)
    elif fault != "missing_page":
        api[path[:-1] + "2"] = {"total_count": 101, "workflow_runs": [current]}
    if fault == "ambiguous":
        api["actions/runs/200/approvals"] = [approval]
        api["actions/runs/200/attempts/1/jobs?per_page=100"] = api[
            "actions/runs/106/attempts/1/jobs?per_page=100"
        ]
    elif fault == "stale":
        api["actions/runs/106/approvals"] = [old]
    elif fault == "wrong_job":
        api["actions/runs/106/attempts/1/jobs?per_page=100"]["jobs"][0]["name"] = "other"
    elif fault == "wrong_author":
        api["commits/" + current["head_sha"]]["author"] = approval["user"]
    elif fault == "bot_author":
        api["commits/" + current["head_sha"]]["author"]["type"] = "Bot"
    elif fault == "wrong_workflow":
        current["path"] = "other"
    elif fault == "duplicate":
        others[0] = current
    if fault in ("none", "bot_author", "multi_page"):
        assert apply(deliver()["plan_sha256"])["result"] == "terraform_plan_applied"
    else:
        with pytest.raises(ValueError, match="synthetic_delivery_denied"):
            deliver()
        assert not any(c[:2] == ["terraform", "plan"] for c in commands)


@pytest.mark.parametrize("evaluation_case", ["http"], indirect=True)
@pytest.mark.parametrize(
    "fault",
    ["none", "review", "artifact", "job", "registry", "promotion", "actor", "approval", "policy"],
)
def test_hosted_adapters(hosted, fault):
    api, images, deliver, apply, run, routes, commands = hosted
    plan = deliver()["plan_sha256"]
    if fault == "review":
        api["collaborators/fixture-reviewer/permission"]["permission"] = "read"
    elif fault == "artifact":
        api["actions/artifacts/104"]["expired"] = True
    elif fault == "job":
        api.pop("actions/runs/103/attempts/1/jobs?per_page=100")
    elif fault == "registry":
        images[next(iter(images))] = b"changed"
    elif fault == "promotion":
        api["actions/runs/106/approvals"].clear()
    if fault in ("review", "artifact", "job", "registry", "promotion"):
        with pytest.raises(ValueError, match="synthetic_delivery_denied"):
            apply(plan)
        assert not any(c[:2] == ["terraform", "apply"] for c in commands)
        return
    assert apply(plan)["result"] == "terraform_plan_applied"
    if fault == "actor":
        api["collaborators/fixture-author/permission"]["permission"] = "read"
    elif fault == "approval":
        api["actions/runs/105/approvals"][0]["comment"] += "changed"
    elif fault == "policy":
        api["environments/int-evaluation"]["can_admins_bypass"] = True
    result = run()
    if fault == "none":
        assert result["status"] == "pass"
        path = "/v1/runs/" + result["execution_ref"]
        assert routes == ["/v1/runs", path, path + "/confirm"]
    else:
        assert result == {"status": "fail", "counts": {"passed": 0, "failed": 1}}
        assert not routes


@pytest.mark.parametrize(
    "fault",
    [
        "attempt",
        "branch",
        "event",
        "workflow",
        "sha",
        "control_sha",
        "override",
        "review",
        "queue",
        "suite",
        "missing",
        "none",
    ],
)
def test_only_original_approved_dispatch(caller, fault):
    from synthetic_fixtures import substitute

    record = synthetic_environment()
    run = github_responses()["dispatch"]
    inputs = {"operation": "run", "pr": 101, "sha": record["release"]["source_sha"]}
    approval = caller.approval_key(run, record)
    if fault == "attempt":
        run["run_attempt"] = 2
    elif fault == "branch":
        run["head_branch"] = "feature"
    elif fault == "event":
        run["event"] = "pull_request"
    elif fault == "workflow":
        run["path"] = ".github/workflows/images.yml"
    elif fault == "sha":
        inputs["sha"] = "0" * 40
    elif fault == "control_sha":
        run["head_sha"] = "e" * 40
        approval = caller.approval_key(run, record)
    elif fault == "override":
        inputs["command"] = "override"
    elif fault == "review":
        record["release"]["digest"] = "sha256:" + "0" * 64
    elif fault in ("suite", "missing"):
        record["release"] = substitute(record["release"], fault)
        approval = caller.approval_key(run, record)
    now = fixed_clock(1800 if fault == "queue" else 200).timestamp()
    if fault == "none":
        grant = caller.grant(run, inputs, record, approval, now, RUN_CONTROL_SHA)
        assert grant["run_control_sha"] == RUN_CONTROL_SHA != grant["release"]["control_sha"]
        assert grant["deadline"] == fixed_clock(1800).timestamp()
    else:
        with pytest.raises(ValueError):
            caller.grant(run, inputs, record, approval, now, RUN_CONTROL_SHA)


def test_each_http_action_has_a_distinct_non_reusable_audience(caller):
    binding = caller.new_binding(github_responses()["dispatch"], synthetic_environment())
    path = f"/v1/runs/{binding['execution_ref']}/cancel"
    audience = caller.audience("api", "POST", path, binding, {})
    assert audience.startswith("allegro:int-evaluation:v1:")
    for key, value in (("nonce", "new"), ("run_id", 106), ("deadline", 0)):
        assert caller.audience("api", "POST", path, {**binding, key: value}, {}) != audience
    assert caller.audience("other", "POST", path, binding, {}) != audience
    assert caller.audience("api", "GET", path, binding, {}) != audience
    assert caller.audience("api", "POST", path, binding, {"override": 1}) != audience


@pytest.mark.parametrize(
    "fault", ["start", "id", "extra", "stale", "substitute", "lost", "late", "early_pass", "none"]
)
def test_only_timely_joint_confirmation_passes(caller, fault, capsys):
    record = synthetic_environment()
    binding = caller.new_binding(github_responses()["dispatch"], record)
    clock = [fixed_clock(300).timestamp()]
    calls = []
    result = caller.summary(binding, "pass")
    sentinel = redaction_sentinels()["output"]

    def request(method, path, body):
        calls.append(path)
        if path == "/v1/runs":
            return {"status": "pending", "execution_ref": binding["execution_ref"]}
        if path.endswith("/cancel"):
            assert body == binding
            return {}
        if path.endswith("/confirm"):
            assert body == {"projection": caller.digest(result)}
            if fault == "lost":
                raise TimeoutError(sentinel)
            if fault == "late":
                clock[0] = binding["deadline"]
            if fault == "substitute":
                return {**result, "commit_sha": "d" * 40}
            return result
        if fault == "start":
            return {"status": "Started"}
        if fault == "id":
            return {"execution_ref": "old"}
        if fault == "early_pass":
            return result
        projection = result.copy()
        if fault == "extra":
            projection["sample"] = sentinel
        if fault == "stale":
            projection["execution_ref"] = "old"
        return {"status": "pending", "projection": projection}

    report = caller.observe(binding, request, lambda: clock[0], lambda _: None)
    assert report["status"] == ("pass" if fault == "none" else "fail")
    assert set(report) == set(result)
    assert sentinel not in str(report) + str(capsys.readouterr())
    if fault != "none":
        assert calls[-1] == f"/v1/runs/{binding['execution_ref']}/cancel"


@pytest.fixture
def promoted_profile(caller, evaluation_case, control, monkeypatch):
    import synthetic_plan
    import synthetic_publication as publication
    from synthetic_evidence import sizing_fingerprint

    from synthetic_evaluation import worker

    delivery, deliver, commands, record, proof, status, plan_data, _ = evaluation_case
    github = github_responses()
    release, sizing = record["release"], record["sizing"]
    assert release["fixture_hash"] == hashlib.sha256(worker.FIXTURE.read_bytes()).hexdigest()
    publication.review(release, github)
    manifest, layers = image(release)
    proof["release"] = release.copy()
    sizing["schedule"]["model_calls"] = release["expected_calls"]["model"]
    subscription = record["evidence"][0]["value_or_ref"]["subscription_id"]
    sizing["fingerprint"] = sizing_fingerprint(record, subscription)
    container = {"image": f"{release['image']}@{release['digest']}"}
    job = {"name": record["names"]["job"], "template": [{"container": [container]}]}
    plan_data["resource_changes"].append(
        {"address": synthetic_plan.JOB, "change": {"actions": ["create"], "after": job}}
    )
    verified = []

    def verify(inputs, _values):
        candidate = inputs.variables["app_environment"]["synthetic_evaluation"]["release"]
        publication.review(candidate, github)
        publication.verify_image(
            candidate, github["artifact"], proof["release"], manifest, layers.__getitem__
        )
        verified.append(candidate["digest"])
        return {**proof, "reviewed_configuration": inputs.fingerprint}

    monkeypatch.setattr(delivery, "evaluation_publication", verify)
    plan = deliver()["plan_sha256"]
    assert deliver("apply", plan)["result"] == "terraform_plan_applied"
    assert verified == [release["digest"]] * 2
    assert sum(cmd[:2] == ["terraform", "apply"] for cmd in commands) == 1

    # Simulate the deployed template and separately initialized, frozen control record.
    control.record = {**record, "run_control_sha": RUN_CONTROL_SHA}
    control.sizing = sizing
    props = control.responses["execution"]["properties"]
    for template in (control.expected["properties"]["template"], props["template"]):
        template["containers"][0]["image"] = container["image"]
    props["status"] = "Running"
    control.store.value.update(frozen=True, reviewed=caller.digest(control.record), consumers=0)
    status.update(control.maintenance("freeze"), resources={synthetic_plan.JOB: control.job})
    assert deliver("unfreeze", plan, preflight=True)["frozen"]
    assert not control.maintenance("unfreeze")["frozen"]
    dispatch = github["dispatch"]
    inputs = {"operation": "run", "sha": release["source_sha"], "pr": release["pr"]}
    binding = caller.grant(
        dispatch,
        inputs,
        record,
        caller.approval_key(dispatch, record),
        control.now(),
        RUN_CONTROL_SHA,
    )
    return binding, deliver, plan


@pytest.mark.parametrize("scenario", ["success", "pending", "cancel", "runner_loss", "extra_field"])
def test_offline_smoke_journey(
    promoted_profile, caller, control, scenario, monkeypatch, capsys, request
):
    from synthetic_control import execution
    from synthetic_evaluation import supervisor, worker

    binding, deliver, plan = promoted_profile
    release = binding["release"]
    props = control.responses["execution"]["properties"]
    ref = binding["execution_ref"]
    path = f"/v1/runs/{ref}"
    sentinel = redaction_sentinels()["output"]
    if scenario == "pending":
        adapter = request.getfixturevalue("original")
        monkeypatch.setenv("SCHEDULE", json.dumps(control.sizing["schedule"]))

        def advance(seconds):
            assert not control.store.value["run"]["claim"]
            control.clock[0] += seconds
            control.reconcile()

        monkeypatch.setattr(supervisor.time, "sleep", advance)
        monkeypatch.setattr(supervisor, "conservative_clock", lambda: control.now)
    success = scenario in ("success", "pending")
    waits = []

    def wait(seconds):
        waits.append(seconds)
        control.clock[0] += seconds

    monkeypatch.setenv("RELEASE", json.dumps(release))
    monkeypatch.setenv("SIZING_FINGERPRINT", binding["fingerprint"])
    monkeypatch.setenv("MODEL_DEPLOYMENT", "gpt-6-luna")
    monkeypatch.setenv("LANGUAGE", "en")

    def job_request(operation, body):
        if operation == "claim":
            return control.claim(body) if "signature" in body else control.challenge(body)
        return control.message(operation, body)

    def evaluate(grant, message):
        worker.smoke_limit(release, control.sizing["workloads"]["ci"], control.sizing["schedule"])

        def transport(kind, payload, before_send):
            before_send()
            return {**responses()[kind], "diagnostic": sentinel}

        client = worker.Client(message, transport, control.now, grant["deadline"])
        return worker.score({k: client.call(k, v) for k, v in worker.payloads().items()})

    def dispatch(method, route, body):
        if route == "/v1/runs":
            return control.start(body)
        if route == path + "/cancel":
            control.cancel(binding)
            return {}
        if route == path + "/confirm":
            return execution.confirm(control, binding, body)
        assert method == "GET" and route == path
        if scenario == "cancel":
            raise InterruptedError(sentinel)
        if scenario == "pending" and not waits:
            pending = execution.observe(control, binding)
            assert pending == {"status": "pending", "execution_ref": ref}
            assert not control.store.value["run"]["claim"]
            return pending
        with monkeypatch.context() as clock:
            clock.setattr(supervisor.time, "time", control.now)
            assert supervisor.run(control.responses["start"]["name"], job_request, evaluate) == 0
        assert "projection" not in execution.observe(control, binding)
        successful_exit(control)
        result = execution.observe(control, binding)
        if scenario == "extra_field":
            result["projection"]["output"] = sentinel
        return result

    if scenario == "runner_loss":
        control.start(binding)
        control.clock[0] = binding["deadline"]
        control.reconcile()
        assert control.store.value["run"]["decided_at"] == binding["deadline"]
    else:
        report = caller.observe(binding, dispatch, control.now, wait)
        assert report == {
            "status": "pass" if success else "fail",
            "commit_sha": release["source_sha"],
            "image_digest": release["digest"],
            "model_version": release["model_version"],
            "execution_ref": ref,
            "counts": {"passed": int(success), "failed": int(not success)},
        }

    props["status"] = "Running"
    control.reconcile()
    with pytest.raises(ValueError):
        control.maintenance("freeze")
    posts = [path for method, path, _ in control.calls if method == "POST"]
    expected = [control.job + "/start"]
    if scenario == "pending":
        assert waits == [5]
        adapter.start.assert_called_once()
        adapter.read.assert_called_once()
        assert control.store.value["run"]["stop_at"] == binding["deadline"]
        expected = []
    if not success:
        expected.append(control.responses["start"]["id"] + "/stop")
    assert posts == expected
    control.clock[0] = binding["deadline"] + 60
    props["status"] = "Succeeded"
    if scenario in ("cancel", "runner_loss"):
        props["endTime"] = fixed_clock(1850).isoformat()
    control.reconcile()
    assert control.store.value["run"]["status"] == ("pass" if success else "fail")
    frozen = control.maintenance("freeze")
    assert frozen["idle"] and frozen["frozen"]
    dispatch = {
        **github_responses()["dispatch"],
        "id": 106,
        "created_at": fixed_clock(1860).isoformat(),
    }
    fresh = caller.new_binding(dispatch, control.record)
    with pytest.raises(ValueError):
        control.start(fresh)
    # A rollback requires a fresh protected plan, not a second apply of the old one.
    with pytest.raises(ValueError, match="synthetic_existing_resource"):
        deliver("apply", plan, approve=False)
    assert sentinel not in str(capsys.readouterr())


@pytest.mark.parametrize("fault", [None, "fixture", "profile", "counts", "settlements"])
@pytest.mark.parametrize("pending", [False, True])
def test_isolated_suite_receipt_double_to_verdict(control, fault, pending, request):
    """No #192 gate admits a suite: this double only keeps the shared receipt protocol."""
    from synthetic_fixtures import suite_release

    from synthetic_control import execution
    from synthetic_protocol import Signer, digest, summary

    release = suite_release()
    control.record["release"] = release
    control.record["sizing"]["schedule"]["model_calls"] = release["expected_calls"]["model"]
    control.store.value["reviewed"] = digest(control.record)
    control.responses["execution"]["properties"]["status"] = "Running"
    binding = {**control.binding, "release": release}
    if pending:
        adapter = request.getfixturevalue("original")
    control.start(binding)
    if pending:
        control.clock[0] += 1
        control.reconcile()
        adapter.start.assert_called_once()
        adapter.read.assert_called_once()
        assert control.store.value["run"]["binding"] == binding
    signer = Signer(control.responses["start"]["name"])
    claim = control.claim(signer.prove(control.challenge(signer.identity)))
    for kind, count in {"model": 2, "detection": 3, "pii": 2}.items():
        for _ in range(count - int(kind == "detection" and fault == "settlements")):
            control.clock[0] += 1
            permit = control.message("reserve", signer.message("reserve", {"kind": kind}))
            operation = {"operation_id": permit["operation_id"]}
            control.message("check", signer.message("check", operation))
            control.message(
                "settle", signer.message("settle", {**operation, "outcome": "completed"})
            )
    receipt = {
        "binding": binding,
        "fence": claim["fence"],
        "fixture_hash": release["fixture_hash"],
        "model_version": release["model_version"],
        "counts": {"cases": 2, "checks": 7},
        "checks": {"model": True, "detection": True, "pii": True},
        "complete": True,
        "verdict": "pass",
    }
    if fault == "fixture":
        receipt["fixture_hash"] = "0" * 64
    elif fault == "profile":
        receipt["binding"] = {**binding, "release": {**release, "profile": "smoke"}}
    elif fault == "counts":
        receipt["counts"] = {"cases": 1, "checks": 3}
    signed = signer.message("receipt", receipt)
    verdict = summary(binding, "pass")
    confirmation = {"projection": digest(verdict)}
    if fault:
        with pytest.raises(ValueError):
            control.message("receipt", signed)
        successful_exit(control)
        assert "projection" not in execution.observe(control, binding)
        with pytest.raises(ValueError):
            execution.confirm(control, binding, confirmation)
    else:
        assert control.message("receipt", signed) == {"ok": True}
        assert "projection" not in execution.observe(control, binding)
        successful_exit(control)
        assert execution.observe(control, binding)["projection"] == verdict
        assert execution.confirm(control, binding, confirmation) == verdict
        with pytest.raises(ValueError):
            execution.confirm(control, binding, confirmation)
