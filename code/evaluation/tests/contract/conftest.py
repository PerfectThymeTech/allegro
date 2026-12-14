"""Send signed requests with fresh human assertions to the offline service."""

import json
from uuid import uuid4

import httpx
import pytest

from evaluation.api import create_app
from tests.contract.test_schema import CONTRACT, schema
from tests.doubles import Cosmos

API = json.loads(CONTRACT.read_text(encoding="utf-8"))


@pytest.fixture
def send(settings, cosmos, audit, clock, assertion):
    app = create_app(settings, cosmos, Cosmos(), audit, clock.now)

    async def request(method, target, status, body=None, *, etag=None, key=None, **claims):
        raw = b"" if body is None else json.dumps(body).encode()
        headers = {
            "Authorization": "Bearer " + assertion(method, target, raw, **claims),
            "Content-Type": "application/json",
            "Idempotency-Key": key or uuid4().hex,
        }
        if etag is not None:
            headers["If-Match"] = etag
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://evaluation"
        ) as client:
            response = await client.request(method, target, content=raw, headers=headers)
        expected = status if isinstance(status, tuple) else (status,)
        assert response.status_code in expected, response.text
        assert response.headers["cache-control"] == "no-store"
        if response.status_code >= 400:
            schema(API, "Error").validate(response.json())
        return response

    return request
