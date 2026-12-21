"""Trusted main checks for synthetic builds, publisher handoff and protected delivery."""

import hashlib
import io
import json
import re
import subprocess
import tarfile
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from synthetic_evidence import (
    COMMIT,
    DIGEST,
    positive_int,
    release_profile_errors,
    structure_errors,
    valid_run_control,
)
from validate_environment import strict_object
from verify_published_images import manifest

type Record = dict[str, Any]
type Fetch = Callable[[str], Any]
REPO = "PerfectThymeTech/allegro"
API = "https://api.github.com/repos/" + REPO
CONTROL = "ghcr.io/perfectthymetech/allegro/synthetic-control"
LIMIT = 256 * 1024 * 1024
OCI = "application/vnd.oci.image."


def require(condition: object) -> None:
    if not condition:
        raise ValueError("synthetic_publication_invalid")


def sha(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def pages(fetch: Fetch, path: str) -> list[Any]:
    result = []
    for page in range(1, 101):
        items = fetch(f"{path}?per_page=100&page={page}")
        require(isinstance(items, list) and len(items) <= 100)
        result.extend(items)
        if len(items) < 100:
            return result
    raise ValueError("incomplete_reviews")


def account_id(user: Record, *, types: tuple[str, ...]) -> int:
    identity = user["id"]
    require(user["type"] in types and positive_int(identity) and user["login"])
    return int(identity)


def human(user: Record) -> int:
    return account_id(user, types=("User",))


def author_id(user: Record) -> int:
    return account_id(user, types=("User", "Bot"))


def review(release: Record, data: Record) -> int:
    pull, commit = data["pull"], data["commit"]
    for side in ("base", "head"):
        repo = pull[side]["repo"]
        require(repo["id"] == 1430241032 and repo["full_name"] == REPO)
    require(pull["number"] == release["pr"] and pull["base"]["ref"] == "main")
    require(commit["sha"] == pull["head"]["sha"] == release["source_sha"])
    authors = {author_id(pull["user"]), author_id(commit["author"])}
    effective: dict[int, Record] = {}
    seen = set()
    for entry in sorted(
        data["reviews"], key=lambda x: (datetime.fromisoformat(x["submitted_at"]), x["id"])
    ):
        require(entry["id"] not in seen and positive_int(entry["id"]))
        seen.add(entry["id"])
        if entry["state"] == "COMMENTED":
            continue
        require(entry["state"] in ("APPROVED", "DISMISSED", "CHANGES_REQUESTED"))
        effective[human(entry["user"])] = entry
    require(all(item["state"] != "CHANGES_REQUESTED" for item in effective.values()))
    permission = data["permission"]
    reviewer = human(permission["user"])
    require(reviewer not in authors and permission["permission"] in ("admin", "write", "maintain"))
    approval = effective.get(reviewer, {})
    require(
        approval.get("state") == "APPROVED"
        and approval["id"] == release["review_id"]
        and approval["commit_id"] == commit["sha"]
    )
    return int(approval["id"])


def github(client: httpx.Client, token: str) -> Fetch:
    require(token)

    def fetch(path: str) -> Any:
        headers = {"Authorization": "Bearer " + token, "Accept-Encoding": "identity"}
        with client.stream("GET", f"{API}/{path}", headers=headers) as response:
            require(response.status_code == 200)
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity")
            body = bytearray()
            for chunk in response.iter_bytes():
                require(len(body) + len(chunk) <= 4 * 1024**2)
                body.extend(chunk)
        result = json.loads(body, object_pairs_hook=strict_object)
        if path.startswith("actions/workflows/synthetic-control.yml/runs?"):
            page = int(path.rsplit("&page=", 1)[1])
            require(positive_int(result["total_count"]))
            require(("next" in response.links) == (page * 100 < result["total_count"]))
        elif "next" in response.links:
            require(isinstance(result, list) and len(result) == 100 and "per_page=100" in path)
        return result

    return fetch


def recheck(fetch: Fetch, release: Record) -> None:
    require(not structure_errors({"mode": "retire", "release": release}))
    require(not release_profile_errors(release))
    path = f"pulls/{release['pr']}"
    reviews = pages(fetch, path + "/reviews")
    selected = [r for r in reviews if r["id"] == release["review_id"]]
    require(len(selected) == 1)
    login = selected[0]["user"]["login"]
    require(re.fullmatch("[A-Za-z0-9-]{1,39}", login))
    review(
        release,
        {
            "reviews": reviews,
            "permission": fetch(f"collaborators/{login}/permission"),
            "commit": fetch("commits/" + release["source_sha"]),
            "pull": fetch(path),
        },
    )


def check_permissions(job: str, permissions: Record) -> None:
    allowed = {"build": {"contents": "read"}, "publish": {"actions": "read", "packages": "write"}}
    require(job in allowed and permissions == allowed[job])


def artifact_binding(release: Record, artifact: Record) -> None:
    require(
        artifact["expired"] is False
        and artifact["id"] == release["artifact_id"]
        and artifact["digest"] == release["checksum"]
        and artifact["workflow_run"]["id"] == release["run_id"]
        and artifact["workflow_run"]["head_sha"] == release["control_sha"]
    )


def verify_image(
    release: Record,
    artifact: Record,
    proof: Record,
    raw: bytes,
    blob: Callable[[str], bytes],
    *,
    controller: bool = False,
) -> str:
    if controller:
        require(
            release["image"] == CONTROL
            and release["source_sha"] == release["control_sha"]
            and COMMIT.fullmatch(release["source_sha"])
            and release["attempt"] == 1
            and "fixture_hash" not in release
        )
    else:
        require(not structure_errors({"mode": "retire", "release": release}))
        require(not release_profile_errors(release))
    require(proof == release and sha(raw) == release["digest"] and len(raw) <= 65536)
    artifact_binding(release, artifact)
    document = json.loads(raw, object_pairs_hook=strict_object)
    require(
        set(document) == {"schemaVersion", "mediaType", "config", "layers"}
        and document["mediaType"] == OCI + "manifest.v1+json"
        and document["schemaVersion"] == 2
        and 0 < len(document["layers"]) <= 64
    )
    total = 0
    for index, item in enumerate([document["config"], *document["layers"]]):
        require(
            set(item) == {"mediaType", "digest", "size"}
            and DIGEST.fullmatch(item["digest"])
            and positive_int(item["size"])
        )
        total += item["size"]
        require(total <= LIMIT)
        body = blob(item["digest"])
        require(len(body) == item["size"] and sha(body) == item["digest"])
        if index:
            require(item["mediaType"] in (OCI + "layer.v1.tar", OCI + "layer.v1.tar+gzip"))
            continue
        require(item["mediaType"] == OCI + "config.v1+json" and len(body) <= 65536)
        config = json.loads(body, object_pairs_hook=strict_object)
        require(config["os"] == "linux" and config["architecture"] == "amd64")
        labels = config["config"]["Labels"]
        require(
            labels["org.opencontainers.image.revision"] == release["source_sha"]
            and labels.get("allegro.fixture") == release.get("fixture_hash")
            and labels.get("allegro.profile") == release.get("profile")
        )
    return str(document["config"]["digest"])


def verify_scan(data: bytes, scanner: str, image_id: str) -> None:
    require(len(data) <= 4 * 1024**2)
    try:
        report = json.loads(data, object_pairs_hook=strict_object)
        require(report["SchemaVersion"] == 2 and report["Metadata"]["ImageID"] == image_id)
        # Trivy omits Results for a clean secret-only scan.
        results = report.get("Results", [])
        require(isinstance(results, list))
        alpine = False
        for entry in results:
            require(isinstance(entry["Target"], str) and entry["Target"])
            require(entry.get("Vulnerabilities", []) == [] and entry.get("Secrets", []) == [])
            if entry.get("Class") == "os-pkgs" and entry.get("Type") == "alpine":
                alpine = True
        require(scanner == "secret" or alpine)
    except ValueError, KeyError, TypeError, RecursionError:
        raise ValueError("synthetic_scan_incomplete_or_failed") from None


def scan_archive(
    raw: bytes, release: Record, artifact: Record, *, controller: bool = False
) -> bytes:
    """Publisher input is a single raw OCI tar (archive upload without ZIP wrapping)."""
    require(len(raw) <= LIMIT and sha(raw) == release["checksum"])
    files: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for item in archive:
            if item.isdir() and item.name in ("blobs", "blobs/sha256"):
                continue
            require(
                item.isfile()
                and not item.sparse
                and item.name not in files
                and len(files) < 68
                and 0 < item.size <= LIMIT
                and re.fullmatch(r"index\.json|oci-layout|blobs/sha256/[0-9a-f]{64}", item.name)
            )
            stream = archive.extractfile(item)
            if stream is None:
                raise ValueError("missing_oci_entry")
            files[item.name] = stream.read()
    layout = json.loads(files.pop("oci-layout"), object_pairs_hook=strict_object)
    require(layout == {"imageLayoutVersion": "1.0.0"})
    index = json.loads(files.pop("index.json"), object_pairs_hook=strict_object)
    require(index["schemaVersion"] == 2 and len(index["manifests"]) == 1)
    descriptor = index["manifests"][0]
    require(
        set(descriptor) <= {"mediaType", "size", "digest", "platform"}
        and descriptor["mediaType"] == OCI + "manifest.v1+json"
        and descriptor["digest"] == release["digest"]
    )

    def take(digest: str) -> bytes:
        return files.pop("blobs/sha256/" + digest[7:])

    prepared = take(release["digest"])
    require(descriptor["size"] == len(prepared))
    image_id = verify_image(release, artifact, release, prepared, take, controller=controller)
    require(not files)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "image.tar"
        path.write_bytes(raw)
        for scanners, severity in (
            ("vuln", "HIGH,CRITICAL"),
            ("secret", "UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL"),
        ):
            with tempfile.TemporaryFile() as report:
                subprocess.run(
                    [
                        "trivy",
                        "image",
                        "--input",
                        str(path),
                        "--scanners",
                        scanners,
                        "--severity",
                        severity,
                        "--format",
                        "json",
                        "--exit-code",
                        "1",
                    ],
                    check=True,
                    timeout=300,
                    stdout=report,
                    stderr=subprocess.DEVNULL,
                )
                report.seek(0)
                verify_scan(report.read(4 * 1024**2 + 1), scanners, image_id)
    return prepared


def registry(client: httpx.Client, image: str, digest: str) -> None:
    require(DIGEST.fullmatch(digest))
    response = manifest(client, image.removeprefix("ghcr.io/"), digest, authenticated=False)
    require(
        response.status_code == 200
        and len(response.content) <= 65536
        and response.headers.get("Docker-Content-Digest") == sha(response.content) == digest
    )


def publisher(fetch: Fetch, run: Record, source: str, workflow: str, binding: str) -> None:
    """Only a main workflow's successful post-scan job can establish this binding."""
    require(
        run["event"] == "workflow_dispatch"
        and run["head_branch"] == "main"
        and run["head_sha"] == source
        and run["run_attempt"] == 1
        and run["path"] == workflow
        and run["repository"]["id"] == 1430241032
        and run["conclusion"] == "success"
        and positive_int(run["id"])
    )
    jobs = fetch(f"actions/runs/{run['id']}/attempts/1/jobs?per_page=100")
    require(len(jobs["jobs"]) == jobs["total_count"])
    matches = [item for item in jobs["jobs"] if item["name"] == f"verified-{binding}"]
    require(
        len(matches) == 1
        and matches[0]["conclusion"] == "success"
        and matches[0]["head_sha"] == source
        and matches[0]["labels"] == ["ubuntu-24.04"]
    )


def promotion_reviewer(fetch: Fetch, control: Record, fingerprint: str, author: int) -> int:
    source, digest = control["source_sha"], control["digest"]
    workflow = "synthetic-control.yml"
    path = f"actions/workflows/{workflow}/runs?head_sha={source}&status=success"
    expected = f"synthetic-control {source} {digest} {fingerprint} permissions exposure"
    seen: set[int] = set()
    matches: list[int] = []
    total = None
    # GitHub limits filtered run searches to 1,000 results. Never select from a prefix.
    for page in range(1, 11):
        result = fetch(f"{path}&per_page=100&page={page}")
        if total is None:
            total = result["total_count"]
            require(positive_int(total) and total <= 1000)
        runs = result["workflow_runs"]
        require(result["total_count"] == total and len(runs) == min(100, total - len(seen)))
        for run in runs:
            identity = run["id"]
            require(positive_int(identity) and identity not in seen)
            seen.add(identity)
            reviews = fetch(f"actions/runs/{identity}/approvals")
            approvals = [
                item
                for item in reviews
                if any(env["name"] == "int" for env in item["environments"])
            ]
            if not any(item["comment"] == expected for item in approvals):
                continue
            require(len(approvals) == 1 and approvals[0]["state"] == "approved")
            reviewer = human(approvals[0]["user"])
            require(reviewer in control["reviewers"] and reviewer != author)
            publisher(fetch, run, source, ".github/workflows/" + workflow, digest[7:])
            matches.append(reviewer)
        if len(seen) == total:
            require(len(matches) == 1)
            return matches[0]
    raise ValueError("incomplete_promotions")


def verify_delivery(variables: Record, fingerprint: str, main: str, token: str) -> Record:
    app = variables["app_environment"]
    release = app["synthetic_evaluation"]["release"]
    control = app["synthetic_controller"]
    source, digest = control["source_sha"], control["digest"]
    require(valid_run_control(main, release))
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        fetch = github(client, token)
        branch = fetch("branches/main")
        require(branch["protected"] is True and branch["commit"]["sha"] == main)
        recheck(fetch, release)
        run = fetch(f"actions/runs/{release['run_id']}")
        require(run["id"] == release["run_id"])
        artifact_binding(release, fetch(f"actions/artifacts/{release['artifact_id']}"))
        binding = sha(json.dumps(release, sort_keys=True, separators=(",", ":")).encode())[7:]
        publisher(fetch, run, release["control_sha"], release["workflow"], binding)
        registry(client, release["image"], release["digest"])
        author = author_id(fetch("commits/" + source)["author"])
        reviewer = promotion_reviewer(fetch, control, fingerprint, author)
        registry(client, CONTROL, digest)
    return {
        "release": release,
        "run_control_sha": main,
        "controller_digest": digest,
        "controller_sha": source,
        "controller_author": author,
        "controller_reviewer": reviewer,
        "reviewed_configuration": fingerprint,
        "reviewed_permissions": True,
        "reviewed_exposure": True,
    }
