"""Exporting and importing a version from a live console, with the rights of a real sign-in."""

import asyncio
import json

from tests.contract.test_drafts import command, publish
from tests.integration.test_live_composition import Cosmos
from tests.integration.test_live_composition import reflex_environment as reflex_environment
from tests.integration.test_live_drafts import CHANGED, EDITOR, PATH, TESTER
from tests.integration.test_live_drafts import console as console
from tests.integration.test_live_drafts import desk as desk
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

EXPORT, IMPORT = PATH + "/export", PATH + "/import"


def exports(sink):
    return [item for item in sink.documents.values() if item["action"] == "configuration.export"]


def test_only_an_editor_exports_and_no_name_leaves_the_console(desk):
    editor, tester = desk.sign_in("Erika Mustermann", EDITOR), desk.sign_in("Tester", TESTER)
    view = desk.client.get(PATH, headers=editor).json()
    saved = command(view, conversationSettings=CHANGED)
    assert desk.client.put(PATH, headers=editor, json=saved).status_code == 200
    review = desk.client.get(PATH + "/review", headers=editor).json()
    assert publish(desk.client, editor, review).status_code == 200
    asked = {"revision": desk.client.get(PATH, headers=editor).json()["base"]}
    assert desk.client.get(EXPORT, headers=tester, params=asked).status_code == 403
    assert not exports(desk.sink)
    answer = desk.client.get(EXPORT, headers=editor, params=asked)
    assert answer.status_code == 200, answer.text
    assert json.loads(answer.json()["file"])["configuration"]["conversationSettings"] == CHANGED
    assert "Erika" not in answer.text and "Mustermann" not in answer.text
    assert [item["revision_id"] for item in exports(desk.sink)] == [asked["revision"]]


def test_the_live_console_names_its_own_environment_and_uses_its_audit_log(console):
    async def scenario():
        async with console() as app:
            base = (await app.client.get(PATH)).json()["base"]
            answer = await app.client.get(EXPORT, params={"revision": base})
            assert answer.status_code == 200, answer.text
            assert answer.json()["name"] == "allegro-int-r1.json"
            assert json.loads(answer.json()["file"])["environment"] == "INT"
            (record,) = exports(Cosmos.shared["configuration-audit"])
            assert record["ttl"] == 7776000
            outside = await app.outside.get(EXPORT, params={"revision": base})
            assert "file" not in outside.text

    asyncio.run(scenario())


def test_only_an_editor_imports_and_the_file_becomes_only_their_draft(desk):
    editor, tester = desk.sign_in("Erika Mustermann", EDITOR), desk.sign_in("Tester", TESTER)
    colleague = desk.sign_in("Max Mustermann", EDITOR)
    view = desk.client.get(PATH, headers=editor).json()
    saved = command(view, conversationSettings=CHANGED)
    assert desk.client.put(PATH, headers=editor, json=saved).status_code == 200
    review = desk.client.get(PATH + "/review", headers=editor).json()
    assert publish(desk.client, editor, review).status_code == 200
    first = json.loads(
        desk.client.get(EXPORT, headers=editor, params={"revision": view["base"]}).json()["file"]
    )
    body = {"file": json.dumps(first)}
    for refused in (tester, {"Origin": editor["Origin"]}):
        assert desk.client.put(IMPORT, headers=refused, json=body).status_code in (401, 403)
    checked = desk.client.put(IMPORT, headers=editor, json=body).json()
    assert checked["revisionNumber"] == 1 and checked["changes"]
    assert checked["blockers"] == checked["missing"] == []
    shown = {key: checked[key] for key in ("result", "version", "operation", "liveEtag")}
    confirmed = desk.client.put(IMPORT, headers=editor, json=body | shown | {"replace": False})
    assert confirmed.status_code == 200, confirmed.text
    assert desk.client.get(PATH, headers=editor).json()["changes"]
    assert not desk.client.get(PATH, headers=colleague).json()["changes"]
    (record,) = [item for item in desk.sink.documents.values() if item["action"] == "draft.import"]
    assert "Erika" not in json.dumps(record)
