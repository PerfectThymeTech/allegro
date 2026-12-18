"""Trusted main dispatch helper, imported by the separately reviewed hosted workflow."""

import hashlib
import os
import re
import time
from collections.abc import Callable
from datetime import datetime
from urllib.parse import urlsplit

import httpx
from synthetic_evidence import evidence_errors, positive_int, structure_errors, valid_run_control
from synthetic_publication import REPO, Fetch, github, human, recheck

from synthetic_protocol import (
    Record,
    audience,
    bounded_response,
    decoded,
    digest,
    encoded,
    reference,
    require,
    summary,
)

type Request = Callable[[str, str, Record], Record]
type PromotionReader = Callable[[], tuple[int, Record]]
ENVIRONMENT = "int-evaluation"
ASSERTION_TYPE = "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"


def approval_key(run: Record, record: Record) -> str:
    return "synthetic-run " + digest([run["id"], run["run_attempt"], run["head_sha"], record])


def new_binding(run: Record, record: Record) -> Record:
    created = datetime.fromisoformat(run["created_at"])
    require(created.tzinfo is not None)
    start = int(created.timestamp())
    return {
        "run_id": run["id"],
        "attempt": run["run_attempt"],
        "run_control_sha": run["head_sha"],
        "requested_at": start,
        "deadline": start + 1800,
        "release": record["release"],
        "fingerprint": record["sizing"]["fingerprint"],
        "execution_ref": reference(),
        "nonce": reference(),
    }


def grant(
    run: Record, inputs: Record, record: Record, approval: str, now: float, run_control_sha: str
) -> Record:
    release = record["release"]
    require(not structure_errors({"mode": "retire", "release": release}))
    require(
        run["event"] == "workflow_dispatch"
        and run["head_branch"] == "main"
        and run["path"] == release["workflow"]
        and run["repository"]["full_name"] == REPO
        and run["repository"]["id"] == release["repository_id"]
        and valid_run_control(run_control_sha, release)
        and run["head_sha"] == run_control_sha
        and positive_int(run["id"])
        and type(run["run_attempt"]) is int
        and run["run_attempt"] == 1
        and run["id"] != release["run_id"]
        and approval == approval_key(run, record)
        and encoded(inputs)
        == encoded({"operation": "run", "pr": release["pr"], "sha": release["source_sha"]})
    )
    binding = new_binding(run, record)
    schedule = record["sizing"]["schedule"]
    needed = sum(
        schedule[key]
        for key in (
            "startup_seconds",
            "evaluation_seconds",
            "verification_seconds",
            "cancellation_margin_seconds",
        )
    )
    require(binding["requested_at"] <= now and now + needed < binding["deadline"])
    return binding


def observe(
    binding: Record,
    request: Request,
    clock: Callable[[], float] = time.time,
    wait: Callable[[float], None] = time.sleep,
) -> Record:
    path = "/v1/runs/" + binding["execution_ref"]
    success = summary(binding, "pass")
    pending = {"status": "pending", "execution_ref": binding["execution_ref"]}
    confirmed = False
    try:
        require(clock() < binding["deadline"])
        require(request("POST", "/v1/runs", binding) == pending)
        for _ in range(360):
            require(clock() < binding["deadline"])
            response = request("GET", path, {})
            if response == pending:
                wait(5)
                continue
            require(
                encoded(response) == encoded({"status": "pending", "projection": success})
                and clock() < binding["deadline"]
            )
            final = request("POST", path + "/confirm", {"projection": digest(success)})
            require(encoded(final) == encoded(success) and clock() < binding["deadline"])
            confirmed = True
            return success
    except Exception:
        pass
    finally:
        if not confirmed:
            try:
                request("POST", path + "/cancel", binding)
            except Exception:
                pass
    return summary(binding, "fail")


def protected_review(fetch: Fetch, run: Record, owners: list[int]) -> str:
    branch = fetch("branches/main")
    require(branch["protected"] is True and branch["commit"]["sha"] == run["head_sha"])
    env = fetch("environments/" + ENVIRONMENT)
    rules = [rule for rule in env["protection_rules"] if rule["type"] == "required_reviewers"]
    require(
        env["can_admins_bypass"] is False
        and len(rules) == 1
        and rules[0]["prevent_self_review"] is True
        and env["deployment_branch_policy"]["custom_branch_policies"] is True
    )
    policies = fetch(f"environments/{ENVIRONMENT}/deployment-branch-policies")
    require(
        policies["total_count"] == len(policies["branch_policies"]) == 1
        and policies["branch_policies"][0]["name"] == "main"
        and policies["branch_policies"][0]["type"] == "branch"
    )
    reviewers = {
        human(entry["reviewer"]) for entry in rules[0]["reviewers"] if entry["type"] == "User"
    }
    require(len(reviewers) == len(rules[0]["reviewers"]) and reviewers <= set(owners))
    history = fetch(f"actions/runs/{run['id']}/approvals")
    reviews = [
        item
        for item in history
        if any(entry["name"] == ENVIRONMENT for entry in item["environments"])
    ]
    require(
        len(reviews) == 1
        and reviews[0]["state"] == "approved"
        and human(reviews[0]["user"]) in reviewers - {human(run["actor"])}
    )
    actor = run["actor"]["login"]
    require(re.fullmatch("[a-zA-Z0-9-]{1,39}", actor))
    permission = fetch(f"collaborators/{actor}/permission")
    require(
        human(permission["user"]) == human(run["actor"])
        and permission["permission"] in ("admin", "write", "maintain")
    )
    return str(reviews[0]["comment"])


def oidc(client: httpx.Client, target: str) -> str:
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    parts = urlsplit(url)
    require(
        parts.scheme == "https"
        and parts.netloc == "token.actions.githubusercontent.com"
        and parts.path.startswith("/")
        and not parts.fragment
    )
    request = client.build_request(
        "GET",
        httpx.URL(url).copy_add_param("audience", target),
        headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]},
    )
    response, body = bounded_response(client, request)
    require(response.status_code == 200)
    return str(decoded(body)["value"])


def deployed_origin(variables: Record, manifest: Record) -> str:
    """Derive the controller's exact ACA domain from protected deployment output."""
    app = variables["app_environment"]
    env = variables["environment"]
    environment_id = (
        f"/subscriptions/{env['subscription_id']}/resourceGroups/{app['resource_group_name']}"
        f"/providers/Microsoft.App/managedEnvironments/{app['container_apps']['environment_name']}"
    )
    require(
        manifest["environment"] == env["name"] == "int"
        and manifest["resource_group_name"] == app["resource_group_name"]
        and manifest["services"]["container_environment"].lower() == environment_id.lower()
    )
    domains = set()
    for key in ("runtime", "management"):
        deployed = manifest["container_apps"][key]
        name, _, domain = deployed["host"].partition(".")
        require(
            name == deployed["name"] == app["container_apps"][key]["app_name"]
            and re.fullmatch(r"[a-z0-9-]+\.swedencentral\.azurecontainerapps\.io", domain)
        )
        domains.add(domain)
    require(len(domains) == 1)
    return f"https://{app['synthetic_evaluation']['names']['controller']}.{domains.pop()}"


def verified_promotion(
    variables: Record, dispatch_client: str, raw: bytes, read_promotion: PromotionReader
) -> bytes:
    """The injected protected reader authenticates the current version and promotion."""
    require(type(raw) is bytes and 0 < len(raw) <= 65536)
    version, promotion = read_promotion()
    app, env = variables["app_environment"], variables["environment"]
    record, control = app["synthetic_evaluation"], app["synthetic_controller"]
    release = record["release"]
    require(positive_int(version) and env["name"] == "int")
    expected = encoded(
        {
            "repository_id": release["repository_id"],
            "owner_id": control["owner_id"],
            "environment": "int",
            "subscription_id": env["subscription_id"],
            "tenant_id": env["tenant_id"],
            "resource_group": app["resource_group_name"],
            "deployment": app["container_apps"]["environment_name"],
            "version": version,
            "controller": record["names"]["controller"],
            "api_client_id": control["api_client_id"],
            "controller_digest": control["digest"],
            "dispatch_client": dispatch_client,
            "workflow": release["workflow"],
            "release_digest": release["digest"],
            "fingerprint": record["sizing"]["fingerprint"],
            "run_control_sha": os.environ["GITHUB_SHA"],
            "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        }
    )
    require(encoded(promotion) == expected)
    return expected


def dispatch(
    variables: Record,
    inputs: Record,
    origin: str,
    dispatch_client: str,
    *,
    deployed_manifest: bytes | None = None,
    read_promotion: PromotionReader | None = None,
) -> Record:
    """No live promotion reader is wired. Neither dispatch nor transport can assert trust."""
    try:
        if deployed_manifest is None or read_promotion is None:
            raise ValueError("synthetic_promotion_unavailable")
        app = variables["app_environment"]
        record, control = app["synthetic_evaluation"], app["synthetic_controller"]
        tenant = variables["environment"]["tenant_id"]
        api = control["api_client_id"]
        run_control_sha = os.environ["GITHUB_SHA"]
        require(
            record["mode"] == "enabled"
            and not evidence_errors(record, variables["environment"]["subscription_id"])
            and valid_run_control(run_control_sha, record["release"])
            and os.environ["GITHUB_WORKFLOW_SHA"] == run_control_sha
            and re.fullmatch("[a-f0-9-]{36}", tenant)
            and os.environ["RUNNER_ENVIRONMENT"] == "github-hosted"
            and os.environ["GITHUB_RUN_ATTEMPT"] == "1"
            and os.environ["GITHUB_REPOSITORY_OWNER_ID"] == control["owner_id"]
            and os.environ["GITHUB_REF"] == "refs/heads/main"
            and os.environ["GITHUB_WORKFLOW_REF"]
            == f"{REPO}/{record['release']['workflow']}@refs/heads/main"
        )
        promotion = verified_promotion(
            variables, dispatch_client, deployed_manifest, read_promotion
        )
        require(origin == deployed_origin(variables, decoded(deployed_manifest)))
        with httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client:
            fetch = github(client, os.environ["GITHUB_TOKEN"])
            run_id = int(os.environ["GITHUB_RUN_ID"])
            run = fetch(f"actions/runs/{run_id}")
            require(run["id"] == run_id and run["head_sha"] == os.environ["GITHUB_SHA"])
            review = protected_review(fetch, run, control["reviewers"])
            recheck(fetch, record["release"])
            binding = grant(run, inputs, record, review, time.time(), run_control_sha)
            require(
                verified_promotion(variables, dispatch_client, deployed_manifest, read_promotion)
                == promotion
            )
            exchange_request = client.build_request(
                "POST",
                f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                data={
                    "client_id": dispatch_client,
                    "scope": "api://" + api + "/.default",
                    "grant_type": "client_credentials",
                    "client_assertion": oidc(client, "api://AzureADTokenExchange"),
                    "client_assertion_type": ASSERTION_TYPE,
                },
            )
            exchange, data = bounded_response(client, exchange_request)
            require(exchange.status_code == 200)
            authorization = "Bearer " + decoded(data)["access_token"]

            def request(method: str, path: str, body: Record) -> Record:
                token = oidc(client, audience(api, method, path, binding, body))
                operation = client.build_request(
                    method,
                    origin + path,
                    content=encoded(body) if method == "POST" else None,
                    headers={
                        "Authorization": authorization,
                        "X-Run-Grant": token,
                        "Content-Type": "application/json",
                    },
                )
                response, result = bounded_response(client, operation)
                require(
                    response.status_code == 200
                    and response.headers.get("Cache-Control") == "no-store"
                )
                return decoded(result)

            return observe(binding, request)
    except Exception:
        return {"status": "fail", "counts": {"passed": 0, "failed": 1}}
