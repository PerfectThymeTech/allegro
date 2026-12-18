"""Checks published application images in GitHub Container Registry (FR-036, FR-037).

Operations: `tag-free` fails when the tag already exists (tags are never overwritten),
`anonymous-pull` verifies the manifest and its content without credentials, and `digest` prints the
manifest digest. `release-digest` additionally requires a single image manifest for repair.
The registry is only read; nothing is deleted or modified.
"""

import argparse
import hashlib
import json
import os
import re
import signal
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import current_thread, main_thread
from typing import TypedDict, TypeGuard

import httpx

REGISTRY = "https://ghcr.io"
IMAGE = re.compile(r"ghcr\.io/perfectthymetech/allegro/(runtime|management)")
TAG = re.compile(r"sha-[0-9a-f]{40}|v[0-9]+\.[0-9]+\.[0-9]+")
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
DOCKER_MANIFEST = "application/vnd.docker.distribution.manifest.v2+json"
INDEX_TYPES = (
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
)
ACCEPT = ", ".join((INDEX_TYPES[0], OCI_MANIFEST, INDEX_TYPES[1], DOCKER_MANIFEST))
MAX_REGISTRY_DOCUMENT_BYTES = 4 * 1024 * 1024
MAX_TOKEN_BYTES = 64 * 1024
MAX_PULL_BYTES = 4 * 1024**3
MAX_BLOBS = 256
PULL_SECONDS = 300
MANIFEST_SECONDS = 30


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


def pull_deadline() -> float:
    return time.monotonic() + PULL_SECONDS


def manifest_deadline() -> float:
    return time.monotonic() + MANIFEST_SECONDS


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ValueError("pull deadline exceeded")
    return remaining


@contextmanager
def _read_window(deadline: float) -> Iterator[float]:
    # HTTPX timeouts bound inactivity, not a slow stream of headers. On the Ubuntu
    # publisher, interrupt even a read that never yields a chunk to our deadline checks.
    remaining = _remaining(deadline)
    timeout = min(remaining, 15)
    if (
        sys.platform != "linux"
        or current_thread() is not main_thread()
        or signal.getitimer(signal.ITIMER_REAL)[0]
    ):
        yield timeout
        return

    def expired(*_: object) -> None:
        raise ValueError("pull deadline exceeded")

    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, remaining)
        yield timeout
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _read_document(response: httpx.Response, limit: int, deadline: float) -> bytes:
    if response.headers.get("Content-Encoding", "identity") != "identity":
        raise ValueError("unexpected content encoding")
    body = bytearray()
    _remaining(deadline)
    for chunk in response.iter_bytes():
        if len(body) + len(chunk) > limit or time.monotonic() >= deadline:
            raise ValueError("document exceeds pull limits")
        body.extend(chunk)
    _remaining(deadline)
    return bytes(body)


def token(
    client: httpx.Client, name: str, *, authenticated: bool, deadline: float | None = None
) -> str:
    auth = None
    if authenticated and os.environ.get("GITHUB_TOKEN"):
        auth = (os.environ.get("GITHUB_ACTOR", "github-actions"), os.environ["GITHUB_TOKEN"])
    if deadline is None:
        deadline = pull_deadline()
    try:
        with (
            _read_window(deadline) as timeout,
            client.stream(
                "GET",
                f"{REGISTRY}/token",
                params={"service": "ghcr.io", "scope": f"repository:{name}:pull"},
                headers={"Accept-Encoding": "identity"},
                auth=auth,
                follow_redirects=False,
                timeout=timeout,
            ) as response,
        ):
            response.raise_for_status()
            data = strict_json(_read_document(response, MAX_TOKEN_BYTES, deadline))
    except ValueError, RecursionError:
        raise ValueError("published_image_token_invalid") from None
    value = data.get("token") if isinstance(data, dict) else None
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]+", value):
        raise ValueError("published_image_token_invalid")
    return value


def manifest(
    client: httpx.Client,
    name: str,
    tag: str,
    *,
    authenticated: bool,
    deadline: float | None = None,
) -> httpx.Response:
    if deadline is None:
        deadline = manifest_deadline()
    bearer = token(client, name, authenticated=authenticated, deadline=deadline)
    headers = {"Authorization": f"Bearer {bearer}", "Accept-Encoding": "identity", "Accept": ACCEPT}
    response = _registry_document(
        client, f"{REGISTRY}/v2/{name}/manifests/{tag}", headers, deadline
    )
    _remaining(deadline)
    return response


class TagExists(ValueError):
    """The registry already has the requested immutable tag."""


def _manifest_fields(value: object) -> bool:
    if isinstance(value, dict):
        return any(
            key.lower()
            in {"schemaversion", "mediatype", "config", "layers", "manifests", "fslayers"}
            or _manifest_fields(item)
            for key, item in value.items()
        )
    return isinstance(value, list) and any(_manifest_fields(item) for item in value)


def manifest_missing(response: httpx.Response) -> bool:
    if response.status_code != 404 or "Docker-Content-Digest" in response.headers:
        return False
    if not re.fullmatch(
        r'application/json(?:\s*;\s*charset\s*=\s*(?:utf-8|"utf-8"))?',
        response.headers.get("Content-Type", "").strip(),
        re.IGNORECASE,
    ):
        return False
    try:
        data = strict_json(response.content)
        if _manifest_fields(data):
            return False
    except ValueError, RecursionError:
        return False
    if not isinstance(data, dict) or set(data) != {"errors"}:
        return False
    errors = data["errors"]
    if not isinstance(errors, list) or len(errors) != 1:
        return False
    error = errors[0]
    return (
        isinstance(error, dict)
        and set(error) <= {"code", "message", "detail"}
        and error.get("code") == "MANIFEST_UNKNOWN"
        and isinstance(error.get("message", ""), str)
        and isinstance(error.get("detail", ""), str)
    )


def require_absent(response: httpx.Response, *, package_readable: bool) -> None:
    """A destination can prove presence alone, but absence requires package evidence."""
    if response.status_code == 200:
        raise TagExists("published_image_tag_exists")
    if not package_readable or not manifest_missing(response):
        raise ValueError("published_image_lookup_failed")


def tag_free(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    name = repository(image, tag)
    deadline = manifest_deadline()
    value = token(client, name, authenticated=True, deadline=deadline)
    headers = {"Authorization": f"Bearer {value}", "Accept-Encoding": "identity", "Accept": ACCEPT}
    base = f"{REGISTRY}/v2/{name}"
    try:
        listing = _registry_document(client, f"{base}/tags/list", headers, deadline)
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
        if tag in tags:
            raise TagExists("published_image_tag_exists")
        response = _registry_document(client, f"{base}/manifests/{tag}", headers, deadline)
        require_absent(response, package_readable=True)
        _remaining(deadline)
    except TagExists:
        raise
    except ValueError, RecursionError, httpx.HTTPError, httpx.InvalidURL:
        raise ValueError("published_image_lookup_failed") from None
    return {"result": "tag_free", "image": image, "tag": tag}


def manifest_digest(response: httpx.Response) -> str:
    value = response.headers.get("Docker-Content-Digest", "")
    if response.status_code != 200 or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("published_image_digest_unavailable")
    return value


class UnsupportedManifest(ValueError):
    """A single remote scan cannot establish coverage of this manifest."""


class Descriptor(TypedDict):
    mediaType: str
    digest: str
    size: int


def _descriptor(value: object, types: tuple[str, ...]) -> TypeGuard[Descriptor]:
    return (
        isinstance(value, dict)
        and value.get("mediaType") in types
        and isinstance(value.get("digest"), str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value["digest"]) is not None
        and type(value.get("size")) is int
        and value["size"] > 0
    )


def _manifest_document(response: httpx.Response) -> tuple[str, dict[str, object]]:
    digest = manifest_digest(response)
    types = response.headers.get_list("Content-Type")
    if len(types) != 1 or "," in types[0] or len(response.content) > MAX_REGISTRY_DOCUMENT_BYTES:
        raise UnsupportedManifest("published_image_manifest_unsupported")
    media_type = types[0].partition(";")[0].strip().lower()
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
        or any(key.lower() == "artifacttype" for key in document)
    ):
        raise UnsupportedManifest("published_image_manifest_unsupported")
    return digest, document


def _image_blobs(document: dict[str, object]) -> list[Descriptor]:
    media_type = document["mediaType"]
    layers: tuple[str, ...]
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
    configuration = document.get("config")
    entries = document.get("layers")
    if (
        any(key.lower() == "manifests" for key in document)
        or not _descriptor(configuration, (config,))
        or not isinstance(entries, list)
        or not 1 <= len(entries) < MAX_BLOBS
        or not all(_descriptor(layer, layers) for layer in entries)
    ):
        raise UnsupportedManifest("published_image_manifest_unsupported")
    blobs = [configuration, *entries]
    if sum(blob["size"] for blob in blobs) > MAX_PULL_BYTES:
        raise UnsupportedManifest("published_image_manifest_unsupported")
    return blobs


def release_digest(response: httpx.Response) -> str:
    """Bind a single image manifest to the exact bytes Trivy and Buildx will use."""
    digest, document = _manifest_document(response)
    _image_blobs(document)
    return digest


def _registry_document(
    client: httpx.Client, url: str, headers: dict[str, str], deadline: float
) -> httpx.Response:
    with (
        _read_window(deadline) as timeout,
        client.stream(
            "GET", url, headers=headers, follow_redirects=False, timeout=timeout
        ) as response,
    ):
        if response.status_code not in (200, 404):
            raise ValueError("published_image_digest_unavailable")
        body = _read_document(response, MAX_REGISTRY_DOCUMENT_BYTES, deadline)
        return httpx.Response(response.status_code, headers=response.headers, content=body)


def _pull_blob(
    client: httpx.Client, url: str, headers: dict[str, str], blob: Descriptor, deadline: float
) -> None:
    for attempt in range(2):
        with (
            _read_window(deadline) as timeout,
            client.stream(
                "GET", url, headers=headers, follow_redirects=False, timeout=timeout
            ) as response,
        ):
            if attempt == 0 and response.status_code in (302, 307):
                # GHCR serves blobs from a separate host. Never forward registry authorization.
                location = httpx.URL(response.headers.get("Location", ""))
                if (
                    location.scheme != "https"
                    or location.host != "pkg-containers.githubusercontent.com"
                    or location.port is not None
                    or location.userinfo
                ):
                    raise ValueError("unexpected blob redirect")
                url = str(location)
                headers = {"Accept-Encoding": "identity"}
                continue
            if (
                response.status_code != 200
                or response.headers.get("Content-Encoding", "identity") != "identity"
            ):
                raise ValueError("blob unavailable")
            digest = hashlib.sha256()
            size = 0
            _remaining(deadline)
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > blob["size"] or time.monotonic() >= deadline:
                    raise ValueError("blob exceeds pull limits")
                digest.update(chunk)
            _remaining(deadline)
            if size != blob["size"] or "sha256:" + digest.hexdigest() != blob["digest"]:
                raise ValueError("blob mismatch")
            return


class AnonymousPullFailed(ValueError):
    """A validated manifest is evidence of the tag, not proof of a complete pull."""

    def __init__(self, observed: str | None):
        super().__init__("published_image_not_anonymously_pullable")
        self.observed = observed


def anonymous_pull(
    client: httpx.Client,
    image: str,
    tag: str,
    *,
    deadline: float | None = None,
    historical_copy: bool = False,
) -> dict[str, str]:
    name = repository(image, tag)
    base = f"{REGISTRY}/v2/{name}"
    if deadline is None:
        deadline = pull_deadline()
    observed = None
    try:
        bearer = token(client, name, authenticated=False, deadline=deadline)
        headers = {"Authorization": f"Bearer {bearer}", "Accept-Encoding": "identity"}
        manifest_headers = {**headers, "Accept": ACCEPT}
        response = _registry_document(client, f"{base}/manifests/{tag}", manifest_headers, deadline)
        digest, document = _manifest_document(response)
        if historical_copy and tag.startswith("sha-") and document["mediaType"] in INDEX_TYPES:
            # Historical int copies may be indexes. Release versions remain single-manifest only.
            children = document.get("manifests")
            if (
                not isinstance(children, list)
                or not 1 <= len(children) <= 16
                or "config" in document
                or "layers" in document
            ):
                raise ValueError("invalid index")
            blobs = []
            for child in children:
                if not _descriptor(child, (OCI_MANIFEST, DOCKER_MANIFEST)):
                    raise ValueError("invalid child descriptor")
                url = f"{base}/manifests/{child['digest']}"
                response = _registry_document(client, url, manifest_headers, deadline)
                actual, manifest_data = _manifest_document(response)
                if (
                    actual != child["digest"]
                    or len(response.content) != child["size"]
                    or manifest_data["mediaType"] != child["mediaType"]
                ):
                    raise ValueError("child manifest mismatch")
                blobs.extend(_image_blobs(manifest_data))
            if len(blobs) > MAX_BLOBS or sum(blob["size"] for blob in blobs) > MAX_PULL_BYTES:
                raise ValueError("index exceeds pull limits")
        else:
            blobs = _image_blobs(document)
        observed = digest
        for blob in blobs:
            _pull_blob(client, f"{base}/blobs/{blob['digest']}", headers, blob, deadline)
        _remaining(deadline)
    except ValueError, httpx.HTTPError, httpx.InvalidURL:
        raise AnonymousPullFailed(observed) from None
    report = {"result": "anonymous_pull_ok", "image": image, "tag": tag, "digest": digest}
    if not historical_copy:
        report["config"] = blobs[0]["digest"]
    return report


def digest(
    client: httpx.Client, image: str, tag: str, *, deadline: float | None = None
) -> dict[str, str]:
    response = manifest(client, repository(image, tag), tag, authenticated=False, deadline=deadline)
    return {"result": "digest", "image": image, "tag": tag, "digest": manifest_digest(response)}


def release_readback(
    client: httpx.Client, image: str, tag: str, *, deadline: float | None = None
) -> str | None:
    """Return None only for confirmed absence, leaving time for the failure summary."""
    if deadline is None:
        deadline = manifest_deadline()
    response = manifest(client, repository(image, tag), tag, authenticated=False, deadline=deadline)
    value = None if manifest_missing(response) else release_digest(response)
    _remaining(deadline)
    return value


def release_tag_digest(client: httpx.Client, image: str, tag: str, *, deadline: float) -> str:
    value = release_readback(client, image, tag, deadline=deadline)
    if value is None:
        raise ValueError("published_image_digest_unavailable")
    return value


def repair_source(client: httpx.Client, image: str, tag: str) -> dict[str, str]:
    return {
        "result": "release_digest",
        "image": image,
        "tag": tag,
        "digest": release_tag_digest(client, image, tag, deadline=pull_deadline()),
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
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    try:
        owned = client is None
        http = client or httpx.Client(timeout=30, follow_redirects=False, trust_env=False)
        try:
            report = OPERATIONS[arguments.operation](http, arguments.image, arguments.tag)
        finally:
            if owned:
                http.close()
    except (ValueError, httpx.HTTPError) as error:
        if summary and isinstance(error, AnonymousPullFailed) and error.observed:
            with Path(summary).open("a", encoding="utf-8") as target:
                target.write(
                    f"- `{arguments.image}:{arguments.tag}` observed digest `{error.observed}`, "
                    "verified=no (anonymous pull failed)\n"
                )
        message = (
            str(error)
            if isinstance(error, ValueError)
            and re.fullmatch(r"published_image_[a-z_]+", str(error))
            else "published_image_lookup_failed"
        )
        print(json.dumps({"result": "published_image_check_failed", "reason": message}))
        return 2
    print(json.dumps(report, sort_keys=True))
    if arguments.operation == "anonymous-pull" and (output := os.environ.get("GITHUB_OUTPUT")):
        with Path(output).open("a", encoding="utf-8") as target:
            target.write(f"digest={report['digest']}\nconfig={report['config']}\n")
    if summary and arguments.operation in ("anonymous-pull", "digest"):
        verification = ", verified=yes" if arguments.operation == "anonymous-pull" else ""
        with Path(summary).open("a", encoding="utf-8") as target:
            target.write(
                f"- `{report['image']}:{report['tag']}` digest `{report['digest']}`{verification}\n"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
