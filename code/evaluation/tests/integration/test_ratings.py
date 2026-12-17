"""Only committed, currently authorized rating chains survive recovery."""

import asyncio
from datetime import timedelta

import pytest

from tests.contract.test_ratings import ALL, CRITERION, PATH, RUN, case_rating, page


def test_concurrent_corrections_have_one_successor(dataset_api, cosmos, records, monkeypatch):
    send = dataset_api

    async def run():
        body = await case_rating(send)
        first = await send("POST", PATH, 201, body)
        change = body | {"verdict": "pass", "supersedes": first.json()["id"]}
        commit = cosmos.commit
        barrier = asyncio.Barrier(2)

        async def race(partition, writes):
            if any(key.startswith("op:") for key in writes):
                await barrier.wait()
            await commit(partition, writes)

        with monkeypatch.context() as patch:
            patch.setattr(cosmos, "commit", race)
            results = await asyncio.gather(
                *(send("POST", PATH, (201, 409), change) for _ in range(2))
            )
        assert sorted(r.status_code for r in results) == [201, 409]
        await send("POST", PATH, 409, change)
        items = (await send("GET", page(body["target"]), 200)).json()["items"]
        assert len(items) == 2
        assert items[0]["verdict"] == "fail" and items[1]["supersedes"] == items[0]["id"]
        buckets = [bucket for (bucket, _), doc in records.records.items() if CRITERION in str(doc)]
        assert len(buckets) == 2 and len(set(buckets)) == 1
        assert CRITERION not in str(cosmos.records)

    asyncio.run(run())


def test_interrupted_staging_is_invisible_and_reclaimed(dataset_api, records, clock, restart):
    async def run():
        body = await case_rating(dataset_api)
        before = set(records.records)
        records.fail_next("after_commit", TimeoutError())
        await dataset_api("POST", PATH, 503, body)
        assert set(records.records) > before
        assert (await dataset_api("GET", page(body["target"]), 200)).json()["total"] == 0
        clock.advance(timedelta(minutes=6))
        await restart().recover()
        assert set(records.records) == before

    asyncio.run(run())


def test_reclassification_wins_before_rating_commit(dataset_api, cosmos, records, monkeypatch):
    async def run():
        body = await case_rating(dataset_api)
        key = "head:datasets:" + body["target"]["datasetId"]
        before = set(records.records)
        commit = records.commit

        async def reclassify(partition, writes):
            await commit(partition, writes)
            head = await cosmos.read("tenant", key)
            await cosmos.commit("tenant", {key: (head["_etag"], head | {"policy": "real"})})

        monkeypatch.setattr(records, "commit", reclassify)
        await dataset_api("POST", PATH, 409, body)
        assert set(records.records) == before
        await dataset_api("GET", page(body["target"]), 403)

    asyncio.run(run())


def test_lost_commit_and_outbox_recovery(dataset_api, send, cosmos, audit, restart, monkeypatch):
    async def run():
        body = await case_rating(dataset_api)
        commit = cosmos.commit

        async def lose_response(partition, writes):
            if any(key.startswith("op:") for key in writes):
                cosmos.fail_next("after_commit", TimeoutError())
            await commit(partition, writes)

        monkeypatch.setattr(cosmos, "commit", lose_response)
        audit.fail_next("append", TimeoutError())
        await dataset_api("POST", PATH, 503, body, key="same")
        await restart().recover()
        receipt = await send("POST", PATH, 201, body, key="same")
        events = [e for e in audit.events.values() if e["action"] == "rate"]
        assert len(events) == 1 and events[0]["entityId"] == receipt.json()["id"]
        assert (await send("GET", page(body["target"]), 200)).json()["total"] == 1

    asyncio.run(run())


@pytest.mark.parametrize("revocation", ["real", "deleted"])
def test_inaccessible_targets_block_reads_corrections_and_replay(
    dataset_api, cosmos, records, revocation
):
    send = dataset_api

    async def run():
        body = await case_rating(send)
        receipt = await send("POST", PATH, 201, body, key="same")
        dataset = body["target"]["datasetId"]
        if revocation == "real":
            key = "head:datasets:" + dataset
            head = await cosmos.read("tenant", key)
            await cosmos.commit("tenant", {key: (head["_etag"], head | {"policy": "real"})})
        else:
            await send("DELETE", f"/v1/datasets/{dataset}/versions/v1", 204)
        records.reads.clear()
        await send("POST", PATH, 403, body, key="same", roles=ALL)
        await send("GET", receipt.headers["location"], 403, roles=ALL)
        await send("GET", page(body["target"]), 403, roles=ALL)
        await send("POST", PATH, 403, body | {"supersedes": receipt.json()["id"]}, roles=ALL)
        await send("POST", PATH, 403, body | {"target": RUN}, roles=ALL)
        assert not records.reads

    asyncio.run(run())
