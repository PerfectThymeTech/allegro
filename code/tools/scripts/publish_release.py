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


@dataclass
class Outcome:
    write: str = "not attempted"
    verified: bool = False
    observed: str = "unknown"
    current: str = "unknown"
    reason: str = "not attempted"


def resolve(client, source, version):
    candidates = []
    blockers = []
    missing_source = False
    for image in IMAGES:
        name = verifier.repository(f"{ROOT}/{image}", source)
        try:
            response = verifier.manifest(client, name, source, authenticated=False)
            if verifier.manifest_missing(response):
                missing_source = True
                blockers.append(f"{image}: missing commit image")
                continue
            digest = verifier.release_digest(response)
        except verifier.UnsupportedManifest:
            blockers.append(f"{image}: unsupported or ambiguous commit manifest")
            continue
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
    if missing_source:
        blockers.append(
            f"Wait for `main` to publish `{source}` for both images, "
            "then resolve any other blockers and rerun this release."
        )
    return candidates, blockers


def reconcile(client, candidate, version, outcome):
    """A failed Buildx invocation can still have committed the manifest."""
    outcome.write = "unknown"
    name = verifier.repository(candidate.repository, version)
    try:
        response = verifier.manifest(client, name, version, authenticated=False)
        if verifier.manifest_missing(response):
            outcome.write = "absent"
        elif response.status_code == 200:
            outcome.write = "written"
            outcome.observed = verifier.manifest_digest(response)
    except ValueError, httpx.HTTPError:
        # An unreadable response is not evidence that the write failed.
        return


def promote(client, candidate, source, version, outcome, run):
    image = candidate.repository
    try:
        run(
            [
                "docker",
                "buildx",
                "imagetools",
                "create",
                "--prefer-index=false",
                "--tag",
                f"{image}:{version}",
                candidate.reference,
            ],
            capture_output=True,
            timeout=300,
            check=True,
        )
    except OSError, subprocess.SubprocessError:
        outcome.reason = "copy failed"
        reconcile(client, candidate, version, outcome)
        return

    outcome.write = "written"
    deadline = verifier.pull_deadline()
    try:
        outcome.reason = "anonymous pull failed"
        pulled = verifier.anonymous_pull(client, image, version, deadline=deadline)["digest"]
        outcome.observed = pulled
        outcome.reason = "digest lookup failed"
        outcome.observed = verifier.release_tag_digest(client, image, version, deadline=deadline)
        outcome.current = verifier.release_tag_digest(client, image, source, deadline=deadline)
    except verifier.AnonymousPullFailed as error:
        if error.observed is not None:
            outcome.observed = error.observed
        return
    except ValueError, httpx.HTTPError:
        return
    outcome.verified = pulled == outcome.observed == outcome.current == candidate.digest
    outcome.reason = "verified" if outcome.verified else "digest mismatch"


def publish(client, candidates, source, version, report, run):
    print(f"### Release `{version}` from `{source}`\n", file=report)
    for candidate in candidates:
        print(f"- {candidate.name}: scanned `{candidate.digest}`", file=report)
    report.flush()

    outcomes = {candidate.name: Outcome() for candidate in candidates}
    for candidate in candidates:
        outcome = outcomes[candidate.name]
        promote(client, candidate, source, version, outcome, run)
        if not outcome.verified:
            break

    success = all(outcome.verified for outcome in outcomes.values())
    if success:
        status = "verified"
    elif any(outcome.write == "written" for outcome in outcomes.values()):
        status = "partial publication"
    elif any(outcome.write == "unknown" for outcome in outcomes.values()):
        status = "uncertain write"
    else:
        status = "write failed"
    print(f"\nRelease: **{status}**\n", file=report)
    for name, outcome in outcomes.items():
        print(
            f"- {name}: write={outcome.write}, verified={'yes' if outcome.verified else 'no'}, "
            f"version=`{outcome.observed}`, commit=`{outcome.current}` ({outcome.reason})",
            file=report,
        )
    return 0 if success else 2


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
            return publish(registry, candidates, source, version, report, run)


if __name__ == "__main__":
    sys.exit(main())
