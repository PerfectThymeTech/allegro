"""Synthetic content-addressed images for offline registry tests."""

import hashlib
import json

import httpx

DOCKER = "application/vnd.docker.distribution.manifest.v2+json"
OCI = "application/vnd.oci.image.manifest.v1+json"
INDEX = "application/vnd.oci.image.index.v1+json"
LIST = "application/vnd.docker.distribution.manifest.list.v2+json"


def digest_of(content):
    return "sha256:" + hashlib.sha256(content).hexdigest()


def descriptor(media_type, content):
    return {"mediaType": media_type, "digest": digest_of(content), "size": len(content)}


CONFIGS = {digit: json.dumps({"id": digit}).encode() for digit in "abcdef"}
LAYERS = [b"first layer", b"last layer"]
BLOBS = {digest_of(content): content for content in [*CONFIGS.values(), *LAYERS]}


def image_manifest(media_type, digit):
    if media_type == DOCKER:
        config = "application/vnd.docker.container.image.v1+json"
        layer = "application/vnd.docker.image.rootfs.diff.tar.gzip"
    else:
        config = "application/vnd.oci.image.config.v1+json"
        layer = "application/vnd.oci.image.layer.v1.tar+gzip"
    return {
        "schemaVersion": 2,
        "mediaType": media_type,
        "config": descriptor(config, CONFIGS[digit]),
        "layers": [descriptor(layer, content) for content in LAYERS],
    }


def manifest_response(document, media_type):
    body = document if isinstance(document, bytes) else json.dumps(document).encode()
    headers = {"Docker-Content-Digest": digest_of(body)}
    if media_type:
        headers["Content-Type"] = media_type
    return httpx.Response(200, headers=headers, content=body)


SOURCES = {
    "runtime": manifest_response(image_manifest(DOCKER, "b"), DOCKER),
    "management": manifest_response(image_manifest(OCI, "c"), OCI),
}
DIGESTS = {image: response.headers["Docker-Content-Digest"] for image, response in SOURCES.items()}
