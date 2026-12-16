"""Checks published application images in GitHub Container Registry (FR-036, FR-037).

Operations: `tag-free` fails when the tag already exists (tags are never overwritten),
`anonymous-pull` proves the manifest can be fetched without credentials, and `digest` prints the
manifest digest. `release-digest` additionally requires a single image manifest for repair.
The registry is only read; nothing is deleted or modified.
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import httpx

REGISTRY = "https://ghcr.io"
IMAGE = re.compile(r"ghcr\.io/perfectthymetech/allegro/(runtime|management)")
TAG = re.compile(r"sha-[0-9a-f]{40}|v[0-9]+\.[0-9]+\.[0-9]+")
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
DOCKER_MANIFEST = "application/vnd.docker.distribution.manifest.v2+json"
ACCEPT = ", ".join(
    (
        "application/vnd.oci.image.index.v1+json",
        OCI_MANIFEST,
        "application/vnd.docker.distribution.manifest.list.v2+json",
        DOCKER_MANIFEST,
    )
)


def repository(image: str, tag: str) -> str:
    match = IMAGE.fullmatch(image)
    if match is None or TAG.fullmatch(tag) is None:
        raise ValueError("published_image_reference_invalid")
    return image.removeprefix("ghcr.io/")


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def _reject_constant(_: str) -> None:
    raise ValueError("invalid JSON constant")


def strict_json(content: str | bytes) -> object:
    """Reject ambiguous evidence anywhere in a registry response or scan report."""
    return json.loads(content, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)


def token(client: httpx.Client, name: str, *, authenticated: bool) -> str:
    auth = None
    if authenticated and os.environ.get("GITHUB_TOKEN"):
        auth = (os.environ.get("GITHUB_ACTOR", "github-actions"), os.environ["GITHUB_TOKEN"])
    response = client.get(
        f"{REGISTRY}/token",
        params={"service": "ghcr.io", "scope": f"repository:{name}:pull"},
        auth=auth,
    )
    response.raise_for_status()
    try:
        data = strict_json(response.content)
    except ValueError, RecursionError:
        raise ValueError("published_image_token_invalid") from None
    value = data.get("token") if isinstance(data, dict) else None
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]+", value):
        raise ValueError("published_image_token_invalid")
    return value


def manifest(client: httpx.Client, name: str, tag: str, *, authenticated: bool) -> httpx.Response:
    bearer = token(client, name, authenticated=authenticated)
    return client.get(
        f"{REGISTRY}/v2/{name}/manifests/{tag}",
        headers={"Authorization": f"Bearer {bearer}", "Accept": ACCEPT},
    )


class TagExists(ValueError):
    """The registry already has the requested immutable tag."""


def manifest_missing(response: httpx.Response) -> bool:
    if response.status_code != 404 or "Docker-Content-Digest" in response.headers:
        return False
    try:
        data = strict_json(response.content)
    except ValueError, RecursionError:
        return False
    errors = data.get("errors") if isinstance(data, dict) else None
    return (
        isinstance(errors, list)
        and len(errors) == 1
        and isinstance(errors[0], dict)
        and errors[0].get("code") == "MANIFEST_UNKNOWN"
    )


def require_absent(response: httpx.Response) -> None:
    """Check a destination after proving read access to the same package."""
    if response.status_code == 200:
        raise TagExists("published_image_tag_exists")
    if not manifest_missing(response):
        raise ValueError("published_image_lookup_failed")


def tag_free(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    name = repository(image, tag)
    value = token(client, name, authenticated=True)
    headers = {"Authorization": "Bearer " + value, "Accept": ACCEPT}
    listing = client.get(f"{REGISTRY}/v2/{name}/tags/list", headers=headers)
    try:
        data = strict_json(listing.content)
        if not isinstance(data, dict):
            raise ValueError
        tags = data.get("tags")
        if (
            listing.status_code != 200
            or data.get("name") != name
            or not isinstance(tags, list)
            or not all(
                isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9_][\w.-]{0,127}", t, re.ASCII)
                for t in tags
            )
        ):
            raise ValueError
    except ValueError, RecursionError:
        raise ValueError("published_image_lookup_failed") from None
    if tag in tags:
        raise TagExists("published_image_tag_exists")
    require_absent(client.get(f"{REGISTRY}/v2/{name}/manifests/{tag}", headers=headers))
    return {"result": "tag_free", "image": image, "tag": tag}


def manifest_digest(response: httpx.Response) -> str:
    value = response.headers.get("Docker-Content-Digest", "")
    if response.status_code != 200 or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("published_image_digest_unavailable")
    return value


class UnsupportedManifest(ValueError):
    """A single remote scan cannot establish coverage of this manifest."""


def _image_blob(value: object, types: tuple[str, ...]) -> bool:
    return (
        isinstance(value, dict)
        and value.get("mediaType") in types
        and isinstance(value.get("digest"), str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value["digest"]) is not None
        and type(value.get("size")) is int
        and value["size"] > 0
    )


def release_digest(response: httpx.Response) -> str:
    """Bind a single image manifest to the exact bytes Trivy and Buildx will use."""
    digest = manifest_digest(response)
    types = response.headers.get_list("Content-Type")
    if len(types) != 1 or "," in types[0]:
        raise UnsupportedManifest("published_image_manifest_unsupported")
    media_type = types[0].partition(";")[0].strip().lower()
    if media_type == DOCKER_MANIFEST:
        config = "application/vnd.docker.container.image.v1+json"
        layers = ("application/vnd.docker.image.rootfs.diff.tar.gzip",)
    elif media_type == OCI_MANIFEST:
        config = "application/vnd.oci.image.config.v1+json"
        layers = (
            "application/vnd.oci.image.layer.v1.tar",
            "application/vnd.oci.image.layer.v1.tar+gzip",
            "application/vnd.oci.image.layer.v1.tar+zstd",
        )
    else:
        raise UnsupportedManifest("published_image_manifest_unsupported")
    try:
        document = strict_json(response.content)
    except ValueError, RecursionError:
        raise UnsupportedManifest("published_image_manifest_unsupported") from None
    if (
        digest != "sha256:" + hashlib.sha256(response.content).hexdigest()
        or not isinstance(document, dict)
        or type(document.get("schemaVersion")) is not int
        or document.get("schemaVersion") != 2
        or document.get("mediaType") != media_type
        or any(key.lower() in ("manifests", "artifacttype") for key in document)
        or not _image_blob(document.get("config"), (config,))
        or not isinstance(document.get("layers"), list)
        or not document["layers"]
        or not all(_image_blob(layer, layers) for layer in document["layers"])
    ):
        raise UnsupportedManifest("published_image_manifest_unsupported")
    return digest


def anonymous_pull(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    name = repository(image, tag)
    response = manifest(client, name, tag, authenticated=False)
    if response.status_code != 200:
        raise ValueError("published_image_not_anonymously_pullable")
    return {"result": "anonymous_pull_ok", "image": image, "tag": tag}


def digest(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    name = repository(image, tag)
    response = manifest(client, name, tag, authenticated=False)
    return {"result": "digest", "image": image, "tag": tag, "digest": manifest_digest(response)}


def repair_source(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    response = manifest(client, repository(image, tag), tag, authenticated=False)
    return {
        "result": "release_digest",
        "image": image,
        "tag": tag,
        "digest": release_digest(response),
    }


OPERATIONS = {
    "tag-free": tag_free,
    "anonymous-pull": anonymous_pull,
    "digest": digest,
    "release-digest": repair_source,
}


def main(argv: list[str] | None = None, client: httpx.Client | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", choices=tuple(OPERATIONS), required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--tag", required=True)
    arguments = parser.parse_args(argv)
    try:
        owned = client is None
        http = client or httpx.Client(timeout=30, follow_redirects=False, trust_env=False)
        try:
            report = OPERATIONS[arguments.operation](http, arguments.image, arguments.tag)
        finally:
            if owned:
                http.close()
    except (ValueError, httpx.HTTPError) as error:
        message = (
            str(error)
            if isinstance(error, ValueError)
            and re.fullmatch(r"published_image_[a-z_]+", str(error))
            else "published_image_lookup_failed"
        )
        print(json.dumps({"result": "published_image_check_failed", "reason": message}))
        return 2
    print(json.dumps(report, sort_keys=True))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and arguments.operation == "digest":
        with Path(summary).open("a", encoding="utf-8") as target:
            target.write(f"- `{report['image']}:{report['tag']}` digest `{report['digest']}`\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
