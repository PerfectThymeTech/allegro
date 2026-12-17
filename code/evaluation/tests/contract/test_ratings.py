"""Exercise signed rating requests against synthetic and inaccessible targets."""

import asyncio
import json
from urllib.parse import urlencode

import pytest

from evaluation.api import create_app
from evaluation.settings import ADMIN, EDITOR, READER
from tests.contract.test_schema import schema
from tests.http import API, sender
from tests.samples import DATA, FRESH, TEXT

pytestmark = pytest.mark.quick
PATH = "/v1/ratings"
JUDGE = API["components"]["schemas"]["Judge"]["examples"][0]
ALL = [EDITOR, "Test.User", ADMIN, READER]
CRITERION = "Synthetic criterion: do not log"
RUN = {"runId": "run", "itemId": "item"}


def page(target, **params):
    return PATH + "?" + urlencode({"target": json.dumps(target), **params})


async def case_rating(send):
    created = await send("POST", "/v1/datasets", 201, DATA | {"cases": [FRESH | TEXT]})
    snapshot = (await send("GET", created.headers["location"], 200)).json()
    judge = await send("POST", "/v1/judges", 201, JUDGE)
    return {
        "judgeId": judge.json()["id"],
        "judgeVersion": "v1",
        "criterion": CRITERION,
        "target": {
            "datasetId": snapshot["id"],
            "version": "v1",
            "caseId": snapshot["content"]["cases"][0],
        },
        "verdict": "fail",
    }


def check_event(audit, response, action, actor, entity=""):
    correlation = response.headers["X-Correlation-ID"]
    events = [e for e in audit.events.values() if e["correlationId"] == correlation]
    assert len(events) == 1
    assert events[0] == {
        "actor": actor,
        "action": action,
        "kind": "ratings",
        "entityId": entity,
        "version": "",
        "outcome": "denied" if response.is_error else "success",
        "correlationId": correlation,
        "time": events[0]["time"],
    }
    assert CRITERION not in str(audit.events)


@pytest.mark.parametrize("role", [EDITOR, "Test.User"])
def test_correction_replay_and_target_pages(dataset_api, audit, restricted, clock, role):
    send = dataset_api
    user = {"sub": "rater", "roles": [role]}

    async def run():
        body = await case_rating(send)
        await restricted()
        first = await send("POST", PATH, 201, body, key="original", **user)
        rating_id = first.json()["id"]
        assert first.json() == {"id": rating_id}
        assert first.headers["location"] == PATH + "/" + rating_id
        check_event(audit, first, "rate", "rater", rating_id)
        count = len(audit.events)
        replay = await send("POST", PATH, 201, body, key="original", **user)
        assert replay.json() == first.json() and len(audit.events) == count
        change = body | {"supersedes": rating_id, "verdict": "pass"}
        await send("POST", PATH, 409, change, key="original", **user)
        await send("POST", PATH, 422, change, sub="other")
        correction = await send("POST", PATH, 201, change, **user)
        check_event(audit, correction, "rate", "rater", correction.json()["id"])
        items = []
        for receipt, content in ((first, body), (correction, change)):
            location = receipt.headers["location"]
            read = await send("GET", location, 200, roles=[ADMIN])
            check_event(audit, read, "read", "editor", receipt.json()["id"])
            schema(API, "Rating").validate(read.json())
            assert read.json() == content | receipt.json() | {
                "rater": "rater",
                "time": clock.now().isoformat(),
            }
            items.append(read.json())
            await send("GET", location, 403, roles=[READER])
        query = page(body["target"], limit=1)
        result = (await send("GET", query, 200, **user)).json()
        schema(API, "Page").validate(result)
        assert result["counts"] == {"datasets": 1, "judges": 1, "callers": 0}
        assert result["total"] == 2 and result["items"] == items[:1]
        more = query + "&cursor=" + result["nextCursor"]
        last = (await send("GET", more, 200, **user)).json()
        assert last["items"] == items[1:] and last["nextCursor"] is None
        await send("GET", more, 422, sub="other")
        await send("GET", query, 403, roles=[READER])
        for bad in (PATH, query + "&limit=1", query + "&cursor=wrong", page(RUN, limit=101)):
            await send("GET", bad, 422)

    asyncio.run(run())


def test_exact_judge_version_and_closed_input(dataset_api):
    send = dataset_api

    async def run():
        body = await case_rating(send)
        judge = "/v1/judges/" + body["judgeId"]
        etag = (await send("GET", judge, 200)).headers["etag"]
        await send("POST", judge + "/versions", 201, JUDGE | {"scale": "one_to_five"}, etag=etag)
        await send("POST", PATH, 201, body)
        wrong = await send("POST", PATH, 422, body | {"judgeVersion": "v2"})
        assert wrong.json()["code"] == "invalid_rating" and CRITERION not in wrong.text
        await send("POST", PATH, 422, body | {"judgeVersion": "v3"})
        await send("POST", PATH, 422, body | {"rater": "fake"})
        await send("POST", PATH, 422, body | {"target": body["target"] | {"real": False}})
        await send("DELETE", judge, 204)
        await send("POST", PATH, 422, body)

    asyncio.run(run())


def test_denied_attempts_are_audited_without_content(dataset_api, restricted, audit, blob):
    send = dataset_api

    async def run():
        body = await case_rating(send)
        for roles in ([], [ADMIN], [READER], [ADMIN, READER]):
            denied = await send("POST", PATH, 403, body, roles=roles)
            check_event(audit, denied, "rate", "editor")
        await restricted()
        await restricted("member", member=True)
        blob.reads.clear()
        for target in (
            RUN,
            body["target"] | {"caseId": "missing"},
            body["target"] | {"version": "v2"},
            {"datasetId": "original", "version": "v1", "caseId": "case"},
            {"datasetId": "member", "version": "v1", "caseId": "case"},
        ):
            denied = await send("POST", PATH, 403, body | {"target": target}, roles=ALL)
            check_event(audit, denied, "rate", "editor")
            denied = await send("GET", page(target), 403, roles=ALL)
            check_event(audit, denied, "read", "editor")
        assert not blob.reads

    asyncio.run(run())


def test_trusted_run_visibility_is_rechecked(settings, cosmos, records, clock, assertion, audit):
    classifications = {("editor", "run", "item"): "synthetic"}

    async def resolve(actor, run, item):
        return classifications.get((actor.subject, run, item))

    app = create_app(settings, cosmos, records, audit, clock.now, resolve_run=resolve)
    send = sender(app, assertion)

    async def run():
        judge = await send("POST", "/v1/judges", 201, JUDGE | {"scale": "one_to_five"})
        body = {
            "judgeId": judge.json()["id"],
            "judgeVersion": "v1",
            "criterion": CRITERION,
            "target": RUN,
            "score": 3,
        }
        receipt = await send("POST", PATH, 201, body, key="rating", roles=ALL)
        url = receipt.headers["location"]
        detail = (await send("GET", url, 200)).json()
        assert detail["score"] == 3 and detail["target"] == RUN
        assert (await send("GET", page(RUN), 200)).json()["items"] == [detail]
        await send("GET", url, 403, sub="other")
        for classification in ("real", None, "unknown"):
            classifications["editor", "run", "item"] = classification
            denied = await send("GET", url, 403, roles=ALL)
            check_event(audit, denied, "read", "editor", detail["id"])
            await send("GET", page(RUN), 403, roles=ALL)
            for change in (body, body | {"supersedes": detail["id"]}):
                refused = await send("POST", PATH, 403, change, roles=ALL)
                check_event(audit, refused, "rate", "editor")
            await send("POST", PATH, 403, body, key="rating", roles=ALL)

    asyncio.run(run())
