"""Visibility precedes navigation counts, selection and paging."""

import asyncio

import pytest

from evaluation.settings import ADMIN, EDITOR, READER
from tests.contract.test_schema import Validator
from tests.http import API
from tests.samples import DATA

pytestmark = pytest.mark.quick
TESTER = ["Test.User"]
CALLER = API["components"]["schemas"]["Caller"]["examples"][0] | {"judges": []}
JUDGE = API["components"]["schemas"]["Judge"]["examples"][0]
ASSETS = Validator(
    {
        "components": API["components"],
        **API["components"]["responses"]["Assets"]["content"]["application/json"]["schema"],
    }
)


def test_tester_paging_and_complete_read_only_definitions(send):
    async def run():
        ids = set()
        for i in range(101):
            receipt = await send("POST", "/v1/callers", 201, CALLER | {"name": f"Caller {i}"})
            ids.add(receipt.json()["id"])
        judge = await send("POST", "/v1/judges", 201, JUDGE)
        first = (await send("GET", "/v1/callers", 200, roles=TESTER)).json()
        ASSETS.validate(first)
        assert first["total"] == 101 and len(first["items"]) == 100
        assert first["counts"] == {"callers": 101, "judges": 1, "datasets": 0}
        query = "?cursor=" + first["nextCursor"]
        last = (await send("GET", "/v1/callers" + query, 200, roles=TESTER)).json()
        assert len(last["items"]) == 1 and last["nextCursor"] is None
        assert {x["id"] for x in first["items"] + last["items"]} == ids
        assert last["counts"] == first["counts"]
        await send("GET", "/v1/judges" + query, 422)
        await send("GET", "/v1/callers" + query, 422, sub="another")
        await send("GET", "/v1/callers" + query + "&limit=10", 422)
        for invalid in ("limit=0", "limit=101", "limit=1&limit=2", "cursor=", "owner=other"):
            await send("GET", "/v1/callers?" + invalid, 422)
        for kind, asset, body in (
            ("callers", receipt.json()["id"], CALLER | {"name": "Caller 100"}),
            ("judges", judge.json()["id"], JUDGE),
        ):
            path = f"/v1/{kind}/{asset}"
            read = await send("GET", path, 200, roles=TESTER)
            assert read.json()["content"] == body
            await send("POST", f"/v1/{kind}", 403, body, roles=TESTER)
            await send(
                "POST", path + "/versions", 403, body, etag=read.headers["etag"], roles=TESTER
            )
            await send("DELETE", path, 403, roles=TESTER)

    asyncio.run(run())


def test_protected_heads_members_and_draft_bases_are_not_counted(send, restricted, cosmos, records):
    async def run():
        await restricted()
        await restricted("member", member=True)
        await restricted("private", draft=True)
        old = await send("POST", "/v1/datasets", 201, DATA)
        asset = old.json()["id"]
        draft = {"kind": "datasets", "changes": {"name": "private"}}
        base = {"assetId": asset, "baseEtag": old.headers["etag"]}
        await send("POST", "/v1/drafts", 201, draft | base)
        cosmos.records["tenant", "head:datasets:" + asset]["policy"] = "real"
        mine = await send("POST", "/v1/drafts", 201, draft)
        await send("POST", "/v1/drafts", 201, draft, sub="other")
        visible = await send("POST", "/v1/datasets", 201, DATA)
        records.reads.clear()
        for roles in (TESTER, [ADMIN], [EDITOR, READER, ADMIN, *TESTER]):
            counts = (await send("GET", "/v1/counts", 200, roles=roles)).json()
            assert counts == {"callers": 0, "datasets": 1, "judges": 0}
            page = (await send("GET", "/v1/datasets?limit=1", 200, roles=roles)).json()
            ASSETS.validate(page)
            assert page["counts"] == counts and page["total"] == 1 and page["nextCursor"] is None
            assert page["items"][0]["id"] == visible.json()["id"]
            assert page["items"][0]["pinnable"] is True
            await send("GET", "/v1/datasets/original/versions", 403, roles=roles)
        drafts = (await send("GET", "/v1/drafts", 200)).json()
        assert drafts["total"] == 1 and drafts["items"] == [mine.json()]
        assert not {"originalv1", "memberv1", "privatev1"}.intersection(records.reads)
        for roles in (TESTER, [ADMIN], [READER]):
            await send("GET", "/v1/drafts", 403, roles=roles)
        for path in ("counts", "callers", "datasets", "judges", f"datasets/{asset}/versions"):
            await send("GET", "/v1/" + path, 403, roles=[READER])

    asyncio.run(run())


def test_number_order_and_deleted_history_do_not_inflate_counts(send):
    async def run():
        receipt = await send("POST", "/v1/datasets", 201, DATA)
        asset = "/v1/datasets/" + receipt.json()["id"]
        path = asset + "/versions"
        for _ in range(10):
            receipt = await send("POST", path, 201, DATA, etag=receipt.headers["etag"])
        await send("DELETE", path + "/v11", 204)
        history = (await send("GET", path, 200, roles=TESTER)).json()
        ASSETS.validate(history)
        assert [item["version"] for item in history["items"]] == [f"v{i}" for i in range(11, 0, -1)]
        assert history["items"][0]["counts"] == {"cases": 0}
        assert history["counts"]["datasets"] == 1
        page = (await send("GET", "/v1/datasets", 200)).json()
        assert page["items"] == history["items"][1:2]
        await send("DELETE", asset, 204)
        removed = (await send("GET", path, 200)).json()
        assert removed["total"] == 11 and removed["counts"]["datasets"] == 0
        assert all("deletedAt" in item for item in removed["items"])

    asyncio.run(run())
