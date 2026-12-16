"""Gate local commit images and public release digests on the same private Trivy report."""

import os
import re
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path

import httpx
import verify_published_images as verifier

SCANNER = (
    "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"
)
TARGET = re.compile(
    r"ghcr\.io/perfectthymetech/allegro/(runtime|management)"
    r"(:sha-[0-9a-f]{40}|@sha256:[0-9a-f]{64})"
)


def evaluate(output: str) -> str:
    data = verifier.strict_json(output)
    if not isinstance(data, dict) or data.get("SchemaVersion") != 2:
        return "incomplete scan"
    results = data.get("Results")
    if not isinstance(results, list):
        return "incomplete scan"
    alpine = False
    for result in results:
        if not isinstance(result, dict) or not isinstance(result.get("Target"), str):
            return "incomplete scan"
        if not result["Target"].strip():
            return "incomplete scan"
        secrets = result.get("Secrets", [])
        vulnerabilities = result.get("Vulnerabilities", [])
        if not isinstance(secrets, list) or not isinstance(vulnerabilities, list):
            return "incomplete scan"
        if secrets:
            return "secret found"
        for finding in vulnerabilities:
            if not isinstance(finding, dict):
                return "incomplete scan"
            severity = finding.get("Severity")
            if severity in ("HIGH", "CRITICAL"):
                return "blocking vulnerability"
            if severity not in ("UNKNOWN", "LOW", "MEDIUM"):
                return "incomplete scan"
        if result.get("Class") == "os-pkgs" and result.get("Type") == "alpine":
            packages = result.get("Packages")
            if not isinstance(packages, list) or not packages:
                return "incomplete scan"
            for package in packages:
                if not isinstance(package, dict) or not all(
                    isinstance(package.get(key), str) and package[key].strip()
                    for key in ("Name", "Version")
                ):
                    return "incomplete scan"
            alpine = True
    return "clean" if alpine else "incomplete scan"


def scan(target: str, run=subprocess.run, *, deadline: float | None = None) -> str:
    if not TARGET.fullmatch(target) or os.environ.get("TRIVY") != SCANNER:
        return "invalid scan inputs"
    remote = "@" in target
    timeout = 660 if deadline is None else min(660, int(deadline - time.monotonic()))
    if timeout < 1:
        return "release deadline reached"
    command = ["docker", "run", "--rm", "--log-driver=none"]
    if not remote:
        command.extend(["--volume", "/var/run/docker.sock:/var/run/docker.sock"])
    command.extend(
        [
            SCANNER,
            "image",
            "--quiet",
            "--cache-backend",
            "memory",
            "--image-src",
            "remote" if remote else "docker",
            "--scanners",
            "vuln,secret",
            "--list-all-pkgs",
            "--timeout",
            "10m" if timeout >= 600 else f"{timeout}s",
            "--format",
            "json",
            target,
        ]
    )
    try:
        result = run(command, capture_output=True, timeout=timeout, check=True, encoding="utf-8")
        return evaluate(result.stdout)
    except OSError, subprocess.SubprocessError, ValueError, RecursionError:
        return "scan failed"


def repair_scan(target: str, run, client: httpx.Client | None) -> str:
    image, expected = target.split("@")
    http = (
        nullcontext(client)
        if client is not None
        else httpx.Client(timeout=15, follow_redirects=False, trust_env=False)
    )
    try:
        with http as registry:
            response = verifier.manifest(
                registry, image.removeprefix("ghcr.io/"), expected, authenticated=False
            )
            if verifier.release_digest(response) != expected:
                return "manifest digest mismatch"
    except verifier.UnsupportedManifest:
        return "unsupported or ambiguous commit manifest"
    except ValueError, httpx.HTTPError:
        return "commit image unavailable"
    return scan(target, run)


def main(argv=None, *, run=subprocess.run, client=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or not TARGET.fullmatch(args[0]):
        print("Invalid publication scan target", file=sys.stderr)
        return 2
    status = repair_scan(args[0], run, client) if "@" in args[0] else scan(args[0], run)
    message = f"- `{args[0]}`: {status}"
    print(message)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as report:
            print(message, file=report)
    return 0 if status == "clean" else 2


if __name__ == "__main__":
    sys.exit(main())
