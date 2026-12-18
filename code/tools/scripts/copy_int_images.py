"""Safely copy the historical int image tag to the organization packages.

For tools setup, temporary Docker sign-in, Buildx checks and cleanup, follow
docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags
Preview from the repository root with one of these commands:

Package mirror (only after ci.py prepare succeeds for this checkout):
  uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py

CI or public index:
  uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py

Preview requires read access. Only for an authorized copy after a successful
preview, add --apply to the same command. Obtain write access to both destination
packages and stop other publishers of this tag first: GHCR has no conditional
tag creation, so the final check and write cannot be atomic. This script does
not collect or store credentials.

Both destinations must be public and conclusively absent or already equal before
any copy. Docker's signed-in inspection and anonymous registry results must agree;
an explicit missing-manifest response is accepted only after a public existing
reference proves the repository is accessible. A failed or partial run can be
retried; matching tags are never written. After each image, the existing anonymous
verifier checks pullability and digest. Failures return a nonzero exit status
without exposing registry or Docker errors.
"""

import argparse
import json
import re
import subprocess
import sys

import httpx
import verify_published_images as verifier

OLD = "ghcr.io/marvinbuss/caller-ai"
NEW = "ghcr.io/perfectthymetech/allegro"
TAG = "sha-3d585e3ad303d7553d425da22de721312fb3670e"
IMAGES = ("runtime", "management")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
REGISTRY_TAG = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")


def require_buildx(run):
    try:
        result = run(
            ["docker", "buildx", "version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
    except OSError, subprocess.SubprocessError:
        raise ValueError("buildx_unavailable") from None
    if result.returncode:
        raise ValueError("buildx_unavailable")


def inspect_digest(reference, run, *, allow_missing=False):
    result = run(
        ["docker", "buildx", "imagetools", "inspect", "--format", "{{json .Manifest}}", reference],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode:
        if allow_missing and result.stderr.strip() == f"ERROR: {reference}: not found":
            return None
        raise ValueError(f"inspection_inconclusive: {reference}")
    try:
        manifest = json.loads(result.stdout)
        value = manifest["digest"]
        if not isinstance(value, str) or DIGEST.fullmatch(value) is None:
            raise ValueError
    except ValueError, KeyError, TypeError:
        raise ValueError(f"inspection_inconclusive: {reference}") from None
    return value


def destination_digest(client, image, run):
    name = f"perfectthymetech/allegro/{image}"
    reference = f"{NEW}/{image}:{TAG}"
    inspected = inspect_digest(reference, run, allow_missing=True)
    bearer = verifier.token(client, name, authenticated=False)
    headers = {"Authorization": "Bearer " + bearer, "Accept": verifier.ACCEPT}
    # A missing manifest is meaningful only if an existing public reference is readable.
    listing = client.get(f"{verifier.REGISTRY}/v2/{name}/tags/list", headers=headers)
    if listing.status_code != 200:
        raise ValueError(f"destination_package_inaccessible: {name}")
    try:
        listing_data = listing.json()
        if not isinstance(listing_data, dict) or listing_data.get("name") != name:
            raise ValueError
        tags = listing_data.get("tags")
        if not isinstance(tags, list):
            raise ValueError
        known_tag = next(
            (tag for tag in tags if isinstance(tag, str) and REGISTRY_TAG.fullmatch(tag)), None
        )
        if known_tag is None:
            raise ValueError
    except ValueError, TypeError:
        raise ValueError(f"destination_package_inconclusive: {name}") from None

    known = client.get(f"{verifier.REGISTRY}/v2/{name}/manifests/{known_tag}", headers=headers)
    if (
        known.status_code != 200
        or DIGEST.fullmatch(known.headers.get("Docker-Content-Digest", "")) is None
    ):
        if known_tag == TAG and known.status_code == 404:
            raise ValueError(f"destination_lookup_inconclusive: {reference}")
        raise ValueError(f"destination_package_inconclusive: {name}")

    response = client.get(f"{verifier.REGISTRY}/v2/{name}/manifests/{TAG}", headers=headers)
    if response.status_code == 200:
        digest = response.headers.get("Docker-Content-Digest", "")
        if DIGEST.fullmatch(digest) and digest == inspected:
            return digest
    elif response.status_code == 404:
        try:
            errors = response.json()["errors"]
            if (
                isinstance(errors, list)
                and len(errors) == 1
                and isinstance(errors[0], dict)
                and errors[0].get("code") == "MANIFEST_UNKNOWN"
                and inspected is None
                and TAG not in tags
            ):
                return None
        except ValueError, KeyError, TypeError:
            pass
    raise ValueError(f"destination_lookup_inconclusive: {NEW}/{image}:{TAG}")


def emit(**values):
    print(json.dumps(values, sort_keys=True), flush=True)


def main(argv=None, *, client=None, run=subprocess.run):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--apply", action="store_true", help="copy missing tags after preflight")
    args = parser.parse_args(argv)
    owned = client is None
    client = client or httpx.Client(timeout=30, follow_redirects=False, trust_env=False)
    try:
        require_buildx(run)
        plan = []
        for image in IMAGES:
            digest = inspect_digest(f"{OLD}/{image}:{TAG}", run)
            existing = destination_digest(client, image, run)
            if existing is not None and existing != digest:
                raise ValueError(f"destination_conflict: {NEW}/{image}:{TAG}")
            plan.append((image, digest, existing is None))
        for image, digest, missing in plan:
            emit(
                mode="apply" if args.apply else "preview",
                action="copy" if missing else "skip",
                source=f"{OLD}/{image}@{digest}",
                destination=f"{NEW}/{image}:{TAG}",
            )
        if not args.apply:
            return 0
        for image, digest, missing in plan:
            destination = f"{NEW}/{image}"
            if missing:
                # Recheck to reduce the non-atomic check/create window.
                current = destination_digest(client, image, run)
                if current is not None and current != digest:
                    raise ValueError(f"destination_conflict: {destination}:{TAG}")
                if current is None:
                    result = run(
                        [
                            "docker",
                            "buildx",
                            "imagetools",
                            "create",
                            "--prefer-index=false",
                            "--tag",
                            f"{destination}:{TAG}",
                            f"{OLD}/{image}@{digest}",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=300,
                    )
                    if result.returncode:
                        raise ValueError(f"copy_failed: {destination}:{TAG}")
            verifier.anonymous_pull(client, destination, TAG, historical_copy=True)
            actual = verifier.digest(client, destination, TAG)["digest"]
            if actual != digest:
                raise ValueError(f"destination_digest_mismatch: {destination}:{TAG}")
            emit(result="verified", image=f"{destination}:{TAG}", digest=actual)
        return 0
    except (ValueError, httpx.HTTPError, OSError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, ValueError) else "operation_failed"
        emit(result="failed", reason=reason)
        return 2
    finally:
        if owned:
            client.close()


if __name__ == "__main__":
    sys.exit(main())
