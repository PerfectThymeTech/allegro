"""Promote the public runtime and management commit manifests as one release."""

import os
import re
import subprocess
import sys
import time
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

import httpx
import scan_publication
import verify_published_images as verifier
from copy_process import CopyStopUnconfirmed, run_copy

IMAGES = ("runtime", "management")
ROOT = "ghcr.io/perfectthymetech/allegro"
JOB_SECONDS = 45 * 60
REPORT_RESERVE_SECONDS = 120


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


def resolve(client, source, version, *, deadline):
    def lookup(name, tag):
        return verifier.manifest(
            client,
            name,
            tag,
            authenticated=False,
            deadline=min(deadline, verifier.manifest_deadline()),
        )

    candidates = []
    blockers = []
    missing_source = False
    for image in IMAGES:
        if time.monotonic() >= deadline:
            blockers.append(f"{image}: release deadline reached before lookup")
            continue
        name = verifier.repository(f"{ROOT}/{image}", source)
        digest = None
        try:
            response = lookup(name, source)
            if verifier.manifest_missing(response):
                missing_source = True
                blockers.append(f"{image}: missing commit image")
            else:
                digest = verifier.release_digest(response)
        except verifier.UnsupportedManifest:
            blockers.append(f"{image}: unsupported or ambiguous commit manifest")
        except ValueError, httpx.HTTPError, httpx.InvalidURL:
            blockers.append(f"{image}: commit image unavailable")

        try:
            verifier.require_absent(lookup(name, version), package_readable=digest is not None)
        except verifier.TagExists:
            blockers.append(f"{image}: version already exists")
        except ValueError, httpx.HTTPError, httpx.InvalidURL:
            blockers.append(f"{image}: version lookup inconclusive")
        else:
            if digest is not None:
                candidates.append(Candidate(image, digest))
    if missing_source:
        blockers.append(
            f"Wait for `main` to publish `{source}` for both images, "
            "then rerun this release only if both version tags are free and all other blockers "
            "are resolved. Inspect any existing version before recovery."
        )
    return candidates, blockers


def reconcile(client, candidate, version, outcome, deadline, *, timed_out):
    """A failed Buildx invocation can still have committed the manifest."""
    outcome.write = "unknown"
    if time.monotonic() >= deadline:
        return
    try:
        observed = verifier.release_readback(
            client,
            candidate.repository,
            version,
            deadline=min(deadline, verifier.manifest_deadline()),
        )
    except ValueError, httpx.HTTPError, httpx.InvalidURL:
        # An unreadable response is not evidence that the write failed.
        return
    if observed is None:
        # A request already accepted by the registry can finish after the local timeout.
        if not timed_out:
            outcome.write = "absent"
    else:
        outcome.observed = observed
        if observed == candidate.digest:
            outcome.write = "written"


def promote(client, candidate, source, version, outcome, copy, deadline):
    image = candidate.repository
    remaining = deadline - time.monotonic()
    if remaining < 1:
        outcome.reason = "release deadline reached"
        return
    try:
        copy(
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
            timeout=min(300, remaining),
        )
    except CopyStopUnconfirmed:
        outcome.write = "unknown"
        outcome.reason = "copy termination unconfirmed"
        return
    except (OSError, subprocess.SubprocessError) as error:
        timed_out = isinstance(error, subprocess.TimeoutExpired)
        outcome.reason = "copy timed out" if timed_out else "copy failed"
        reconcile(client, candidate, version, outcome, deadline, timed_out=timed_out)
        return

    outcome.write = "written"
    if time.monotonic() >= deadline:
        outcome.reason = "release deadline reached"
        return
    deadline = min(deadline, verifier.pull_deadline())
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
    except ValueError, httpx.HTTPError, httpx.InvalidURL:
        return
    outcome.verified = pulled == outcome.observed == outcome.current == candidate.digest
    outcome.reason = "verified" if outcome.verified else "digest mismatch"


def publish(client, candidates, source, version, report, copy, deadline):
    print(f"### Release `{version}` from `{source}`\n", file=report)
    for candidate in candidates:
        print(f"- {candidate.name}: scanned `{candidate.digest}`", file=report)
    report.flush()

    outcomes = {candidate.name: Outcome() for candidate in candidates}
    for candidate in candidates:
        outcome = outcomes[candidate.name]
        promote(client, candidate, source, version, outcome, copy, deadline)
        if not outcome.verified:
            break

    success = all(outcome.verified for outcome in outcomes.values())
    if success:
        status = "verified"
    elif any(outcome.write == "written" for outcome in outcomes.values()):
        status = "partial publication"
    elif any(outcome.write == "unknown" for outcome in outcomes.values()):
        status = "uncertain write"
    elif all(outcome.write == "not attempted" for outcome in outcomes.values()):
        status = "no writes"
    else:
        status = "write failed"
    print(f"\nRelease: **{status}**\n", file=report)
    if not success and time.monotonic() >= deadline:
        print("Release deadline reached; no further writes.\n", file=report)
    for name, outcome in outcomes.items():
        print(
            f"- {name}: write={outcome.write}, verified={'yes' if outcome.verified else 'no'}, "
            f"version=`{outcome.observed}`, commit=`{outcome.current}` ({outcome.reason})",
            file=report,
        )
    return 0 if success else 2


def main(*, client=None, run=subprocess.run, copy=run_copy):
    sha = os.environ.get("GITHUB_SHA", "")
    version = os.environ.get("RELEASE_VERSION", "")
    started = os.environ.get("RELEASE_STARTED", "")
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
            or not re.fullmatch(r"[0-9]{1,12}", started)
            or int(started) > time.monotonic()
        ):
            print("Release preflight failed: invalid inputs", file=report)
            return 2
        source = f"sha-{sha}"
        deadline = int(started) + JOB_SECONDS - REPORT_RESERVE_SECONDS
        http = (
            nullcontext(client)
            if client is not None
            else httpx.Client(timeout=15, follow_redirects=False, trust_env=False)
        )
        with http as registry:
            candidates, blockers = resolve(registry, source, version, deadline=deadline)
            if not blockers:
                for candidate in candidates:
                    status = scan_publication.scan(candidate.reference, run, deadline=deadline)
                    if status != "clean":
                        blockers.append(f"{candidate.name}: {status}")
                    if time.monotonic() >= deadline:
                        blockers.append("Release deadline reached")
                        break
            if blockers:
                print("Release preflight failed; no writes", *blockers, sep="\n\n", file=report)
                return 2
            return publish(registry, candidates, source, version, report, copy, deadline)


if __name__ == "__main__":
    sys.exit(main())
