"""Promote the public runtime and management commit manifests as one release."""

import os
import re
import subprocess
import sys
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

import httpx
import scan_publication
import verify_published_images as verifier

IMAGES = ("runtime", "management")
ROOT = "ghcr.io/perfectthymetech/allegro"


@dataclass(frozen=True)
class Candidate:
    name: str
    digest: str

    @property
    def repository(self) -> str:
        return f"{ROOT}/{self.name}"

    @property
    def reference(self) -> str:
        return f"{self.repository}@{self.digest}"


def resolve(client, source, version):
    candidates = []
    blockers = []
    for image in IMAGES:
        name = verifier.repository(f"{ROOT}/{image}", source)
        try:
            response = verifier.manifest(client, name, source, authenticated=False)
            if verifier.manifest_missing(response):
                blockers.append(f"{image}: missing commit image")
                continue
            digest = verifier.manifest_digest(response)
        except ValueError, httpx.HTTPError:
            blockers.append(f"{image}: commit image unavailable")
            continue
        try:
            verifier.require_absent(verifier.manifest(client, name, version, authenticated=False))
        except verifier.TagExists:
            blockers.append(f"{image}: version already exists")
        except ValueError, httpx.HTTPError:
            blockers.append(f"{image}: version lookup inconclusive")
        else:
            candidates.append(Candidate(image, digest))
    return candidates, blockers


def main(*, client=None, run=subprocess.run):
    sha = os.environ.get("GITHUB_SHA", "")
    version = os.environ.get("RELEASE_VERSION", "")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary:
        print("Missing job summary", file=sys.stderr)
        return 2
    with Path(summary).open("a", encoding="utf-8") as report:
        if (
            not re.fullmatch(r"[0-9a-f]{40}", sha)
            or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", version)
            or len(version) > 128
            or os.environ.get("GITHUB_REF") != f"refs/tags/{version}"
            or os.environ.get("TRIVY") != scan_publication.SCANNER
        ):
            print("Release preflight failed: invalid inputs", file=report)
            return 2
        source = f"sha-{sha}"
        http = (
            nullcontext(client)
            if client is not None
            else httpx.Client(timeout=15, follow_redirects=False, trust_env=False)
        )
        with http as registry:
            candidates, blockers = resolve(registry, source, version)
            if not blockers:
                for candidate in candidates:
                    status = scan_publication.scan(candidate.reference, run)
                    if status != "clean":
                        blockers.append(f"{candidate.name}: {status}")
            if blockers:
                print("Release preflight failed; no writes", *blockers, sep="\n\n", file=report)
                return 2
            return 2


if __name__ == "__main__":
    sys.exit(main())
