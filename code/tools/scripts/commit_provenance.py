"""Check a local Buildx result and retain only public evidence of the verified commit image."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import verify_published_images as verifier

BUILD_TYPE = "https://mobyproject.org/buildkit@v1"
PLATFORM = "linux/amd64"


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError
    return value


def _digest(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError
    return value


def _provenance(metadata: dict[str, Any], sha: str) -> dict[str, object]:
    keys = [key for key in metadata if key.startswith("buildx.build.provenance")]
    if keys not in (["buildx.build.provenance"], [f"buildx.build.provenance/{PLATFORM}"]):
        raise ValueError
    predicate = _object(metadata[keys[0]])
    invocation = _object(predicate["invocation"])
    source = _object(invocation.get("configSource", {}))
    source_digest = _object(source.get("digest", {}))
    materials = predicate["materials"]
    if (
        predicate["buildType"] != BUILD_TYPE
        or (source_digest and source_digest != {"sha1": sha})
        or _object(invocation["environment"])["platform"] != PLATFORM
        or not isinstance(materials, list)
        or not materials
    ):
        raise ValueError
    # Never upload raw Buildx metadata, material URLs, build arguments or environment values.
    digests = []
    for material in materials:
        hashes = _object(_object(material)["digest"])
        if hashes == {"sha1": sha}:
            digests.append("sha1:" + sha)
        elif isinstance(hashes.get("sha256"), str) and len(hashes) == 1:
            digests.append(_digest("sha256:" + hashes["sha256"]))
        else:
            raise ValueError
    return {"buildType": BUILD_TYPE, "platform": PLATFORM, "materials": digests}


def main(argv: list[str] | None = None, *, run=subprocess.run) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--record", action="store_true")
    args = parser.parse_args(argv)
    try:
        image = os.environ["IMAGE"]
        sha = os.environ["GITHUB_SHA"]
        run_id = os.environ["GITHUB_RUN_ID"]
        attempt = os.environ["GITHUB_RUN_ATTEMPT"]
        tag = f"sha-{sha}"
        verifier.repository(image, tag)
        if not all(re.fullmatch(r"[1-9][0-9]*", value) for value in (run_id, attempt)):
            raise ValueError
        directory = Path(os.environ["RUNNER_TEMP"])
        metadata = _object(verifier.strict_json((directory / "buildx.json").read_bytes()))
        provenance = _provenance(metadata, sha)
        inspection = run(
            ["docker", "image", "inspect", "--format", "{{json .}}", f"{image}:{tag}"],
            capture_output=True,
            check=True,
            timeout=30,
        )
        local = _object(verifier.strict_json(inspection.stdout))
        config = _digest(local["Id"])
        labels = _object(_object(local["Config"])["Labels"])
        exported = _digest(metadata["containerimage.digest"])
        if (
            f"{local['Os']}/{local['Architecture']}" != PLATFORM
            or labels["org.opencontainers.image.revision"] != sha
            or labels["io.allegro.build"] != f"{image}:{run_id}:{attempt}"
        ):
            raise ValueError
        # Buildx omits containerimage.config.digest when the containerd driver
        # prefers the manifest digest. In that case verify the local descriptor.
        if "containerimage.config.digest" in metadata:
            if _digest(metadata["containerimage.config.digest"]) != config:
                raise ValueError
        elif exported != config and _object(local["Descriptor"])["digest"] != exported:
            raise ValueError
        for descriptor in (metadata.get("containerimage.descriptor"), local.get("Descriptor")):
            if descriptor is None:
                continue
            descriptor = _object(descriptor)
            if descriptor["mediaType"] not in (verifier.OCI_MANIFEST, verifier.DOCKER_MANIFEST):
                raise ValueError
            if descriptor["digest"] != exported or exported == config:
                raise ValueError
            if _object(descriptor.get("annotations", {})).get("config.digest", config) != config:
                raise ValueError
        if args.record:
            verified = _digest(os.environ["VERIFIED_DIGEST"])
            # Classic Docker exporters can return the image ID instead of a manifest digest.
            if os.environ["VERIFIED_CONFIG"] != config or exported not in (config, verified):
                raise ValueError
            record = {
                "image": image,
                "commit": sha,
                "run_id": run_id,
                "run_attempt": attempt,
                "digest": verified,
                "config": config,
                "provenance": provenance,
            }
            with (directory / "provenance.json").open("x", encoding="utf-8") as output:
                json.dump(record, output, sort_keys=True)
    except KeyError, ValueError, OSError, RecursionError, subprocess.SubprocessError:
        print("Commit image provenance unavailable or inconsistent", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
