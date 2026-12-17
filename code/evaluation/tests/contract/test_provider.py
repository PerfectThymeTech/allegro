"""Compare real service routes and wire responses with the independently versioned API."""

import asyncio

import pytest

from evaluation.api import create_app
from tests.contract.test_schema import Validator
from tests.http import API
from tests.samples import DATA, FRESH, TEXT

pytestmark = pytest.mark.quick


def test_route_surface(settings, cosmos, records, audit, clock):
    app = create_app(settings, cosmos, records, audit, clock.now)
    routes = app.openapi()["paths"]
    assert {
        (path, method)
        for path, methods in routes.items()
        if path.startswith("/v1/")
        for method in methods
    } == {
        ("/v1" + path, method)
        for path, methods in API["paths"].items()
        for method in methods
        if method != "parameters"
    }


def test_provider_wire_schemas(dataset_api):
    async def check(method, path, status, data=None, **values):
        operation = API["paths"][path][method]
        if data is not None:
            schema = operation["requestBody"]["content"]["application/json"]["schema"]
            Validator({"components": API["components"], **schema}).validate(data)
        response = await dataset_api(method.upper(), "/v1" + path.format(**values), status, data)
        spec = operation["responses"][str(status)]
        if "$ref" in spec:
            spec = API["components"]["responses"][spec["$ref"].split("/")[-1]]
        for header in spec["headers"]:
            assert header in response.headers
        if "content" not in spec:
            assert not response.content
            return None
        schema = spec["content"][response.headers["content-type"]]["schema"]
        Validator({"components": API["components"], **schema}).validate(response.json())
        return response.json()

    async def run():
        data = DATA | {"cases": [TEXT | FRESH]}
        pin = await check("post", "/{kind}", 201, data, kind="datasets")
        asset = {"kind": "datasets", "id": pin["id"], "v": pin["version"]}
        await check("get", "/counts", 200)
        await check("get", "/{kind}", 200, **asset)
        await check("get", "/{kind}/{id}", 200, **asset)
        await check("get", "/{kind}/{id}/versions", 200, **asset)
        version = "/{kind}/{id}/versions/{v}"
        snapshot = await check("get", version, 200, **asset)
        cases = "/datasets/{id}/versions/{v}/cases"
        await check("get", cases, 200, **asset)
        await check(
            "get", cases + "/{caseId}", 200, caseId=snapshot["content"]["cases"][0], **asset
        )
        await check("patch", version, 405, **asset)
        await check("delete", version, 204, **asset)
        await check("get", version, 200, **asset)
        draft = await check("post", "/drafts", 201, {"kind": "judges", "changes": {}})
        await check("get", "/drafts", 200)
        await check("get", "/drafts/{draftId}", 200, **draft)

    asyncio.run(run())
