"""Advisory gates for locked Python, frontend and image dependencies.

Runs `pip-audit` against each project's hashed lock, audits the resolved frontend packages and, with
`--images`, scans the built images. Findings rated HIGH or CRITICAL, or without a known rating, fail
the run; LOW and MODERATE ones are only reported. Output is a JSON summary of counts and package
names; it never prints secrets or raw tool output.
"""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import httpx
import json5
from ci import ROOT, check, environment, run
from test_images import SCANNER as SCANNER  # re-exported for verify_terraform.py
from test_images import docker, scan_image

ADVISORY = re.compile(r"(?:CVE-\d{4}-\d+|GHSA-[a-z0-9-]+|PYSEC-\d{4}-\d+)")
SEVERITIES = ("LOW", "MODERATE", "HIGH", "CRITICAL")


def advisory(identifier: str, client: httpx.Client) -> dict:
    """Read one bounded OSV record and check that it is the requested one."""
    if not ADVISORY.fullmatch(identifier):
        raise ValueError("advisory_identifier_invalid")
    with client.stream(
        "GET", "https://api.osv.dev/v1/vulns/" + identifier, follow_redirects=False
    ) as response:
        response.raise_for_status()
        content = bytearray()
        for chunk in response.iter_bytes():
            content.extend(chunk)
            if len(content) > 256 * 1024:
                raise ValueError("advisory_too_large")
    record = json.loads(content)
    if record["id"] != identifier:
        raise ValueError("advisory_mismatch")
    return record


def severity(identifier: str, client: httpx.Client) -> str:
    """Return the rating, for an unrated PYSEC or CVE record the highest of its GitHub aliases."""
    try:
        record = advisory(identifier, client)
        ratings = [record.get("database_specific", {}).get("severity")]
        if ratings == [None] and not identifier.startswith("GHSA-"):
            ratings = [
                advisory(alias, client)["database_specific"]["severity"]
                for alias in record.get("aliases", [])
                if alias.startswith("GHSA-")
            ]
        return SEVERITIES[max(SEVERITIES.index(rating) for rating in ratings)]
    except httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError:
        return "UNKNOWN"


def blocking(kind: str, findings: list[dict], client: httpx.Client) -> bool:
    """Rate and print every finding; only LOW and MODERATE ones don't block."""
    for finding in findings:
        finding["severity"] = severity(finding["id"], client)
    if findings:
        print(json.dumps({kind: findings}))
    return any(finding["severity"] not in ("LOW", "MODERATE") for finding in findings)


def audit_frontend(lock: Path, client: httpx.Client) -> dict[str, int]:
    data = json5.loads(lock.read_text(encoding="utf-8"))
    coordinates = set()
    for package in data["packages"].values():
        name, separator, version = package[0].rpartition("@")
        if not name or not separator or not version:
            raise RuntimeError("frontend_lock_coordinate_invalid")
        coordinates.add((name, version.removeprefix("v")))
    packages = sorted(coordinates)
    if not packages:
        raise RuntimeError("empty_frontend_audit")
    findings = []
    for offset in range(0, len(packages), 100):
        batch = packages[offset : offset + 100]
        response = client.post(
            "https://api.osv.dev/v1/querybatch",
            json={
                "queries": [
                    {"package": {"name": name, "ecosystem": "npm"}, "version": version}
                    for name, version in batch
                ]
            },
        )
        response.raise_for_status()
        results = response.json().get("results")
        if not isinstance(results, list) or len(results) != len(batch):
            raise RuntimeError("advisory_response_invalid")
        for coordinate, result in zip(batch, results, strict=True):
            vulnerabilities = result.get("vulns", [])
            if not isinstance(vulnerabilities, list) or result.get("next_page_token"):
                raise RuntimeError("advisory_response_invalid")
            for vulnerability in vulnerabilities:
                identifier = vulnerability.get("id", "")
                if not re.fullmatch(r"(?:CVE-\d{4}-\d+|GHSA-[a-z0-9-]+)", identifier):
                    raise RuntimeError("advisory_identifier_invalid")
                findings.append(
                    {"package": coordinate[0], "version": coordinate[1], "id": identifier}
                )
    if blocking("frontend_findings", findings, client):
        raise RuntimeError("frontend_vulnerabilities_detected")
    return {"packages": len(packages), "vulnerabilities": len(findings)}


def audit_python(project: str, temporary: Path) -> dict[str, int | str]:
    requirements = temporary / f"{project}.txt"
    report = temporary / f"{project}.json"
    run(
        "uv",
        "export",
        "--locked",
        "--all-groups",
        "--quiet",
        "--no-emit-project",
        "--project",
        f"code/{project}",
        "--format",
        "requirements-txt",
        "--output-file",
        str(requirements),
    )
    values = environment()
    values["PIP_INDEX_URL"] = values["UV_DEFAULT_INDEX"]
    values.pop("PIP_EXTRA_INDEX_URL", None)
    result = subprocess.run(
        [
            "uv",
            "run",
            "--locked",
            "--project",
            "code/tools",
            "pip-audit",
            "--require-hashes",
            "--disable-pip",
            "--strict",
            "--requirement",
            str(requirements),
            "--format",
            "json",
            "--output",
            str(report),
        ],
        cwd=ROOT,
        env=values,
        check=False,
        timeout=600,
    )
    if not report.exists():
        raise RuntimeError("python_advisory_lookup_failed")
    dependencies = json.loads(report.read_text(encoding="utf-8"))["dependencies"]
    findings = [
        {
            "package": item["name"],
            "version": item["version"],
            "id": vulnerability["id"],
            "fix_versions": vulnerability.get("fix_versions", []),
        }
        for item in dependencies
        for vulnerability in item.get("vulns", [])
    ]
    with httpx.Client(timeout=30, verify=True, trust_env=False, follow_redirects=False) as client:
        blocked = blocking("python_findings", findings, client)
    if (
        result.returncode not in (0, 1)
        or (result.returncode != 0 and not findings)
        or not dependencies
        or any(item.get("skip_reason") for item in dependencies)
        or blocked
    ):
        raise RuntimeError("python_audit_incomplete_or_vulnerable")
    return {
        "project": project,
        "packages": len(dependencies),
        "vulnerabilities": len(findings),
    }


def audit_images() -> dict[str, int]:
    identifier = uuid4().hex
    cache = f"caller-audit-{identifier}"
    images = []
    cache_created = False
    try:
        docker("volume", "create", cache)
        cache_created = True
        for service in ("backend", "management"):
            image = f"caller-{service}:audit-{identifier}"
            docker("build", "--tag", image, f"code/{service}")
            images.append(image)
            scan_image(image, cache, docker)
        builder = f"caller-management-build:audit-{identifier}"
        docker("build", "--target", "build", "--tag", builder, "code/management")
        images.append(builder)
        scan_image(builder, cache, docker)
        return {"images": len(images), "high_or_critical": 0}
    finally:
        try:
            for image in reversed(images):
                docker("image", "rm", image)
        finally:
            if cache_created:
                docker("volume", "rm", cache)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", action="store_true")
    arguments = parser.parse_args()
    check()
    with tempfile.TemporaryDirectory(prefix="caller-audit-") as temporary:
        python = [
            audit_python(project, Path(temporary)) for project in ("backend", "management", "tools")
        ]
    with httpx.Client(timeout=30) as client:
        frontend = audit_frontend(ROOT / "code/management/reflex.lock/bun.lock", client)
    result = {"python": python, "frontend": frontend}
    if arguments.images:
        result["images"] = audit_images()
    print(json.dumps({"result": "dependency_audits_passed", **result}))


if __name__ == "__main__":
    main()
