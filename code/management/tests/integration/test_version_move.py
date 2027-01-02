"""Two consoles and the routes of the workflow that moves a version between them."""

import asyncio
import copy
import json
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from management_app.adapters.draft_repository import DraftRepository
from management_app.api.configuration import CONFIRMATION_HEADER
from management_app.composition import compose_live_drafts, live_draft_store
from management_app.security import COOKIE, MOVE_PATHS, Principal
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.draft_recovery import SystemClock
from management_app.services.quality_gate import QualityGate
from management_app.services.release_approval import ApprovalPolicy
from management_app.services.revision_changes import compare
from tests.conftest import CosmosStandIn
from tests.contract.test_drafts import command
from tests.contract.test_drafts import publish as publish_draft
from tests.contract.test_version_transfer import edited, file_of, live_id, settings_of
from tests.integration.test_live_composition import reflex_environment as reflex_environment
from tests.integration.test_live_composition import runtime_token
from tests.integration.test_live_drafts import AUDIT_SECONDS, PATH, Sink
from tests.integration.test_live_drafts import console as console
from tests.unit.test_live_settings import DRAFTS, VERSION_MOVE
from tests.unit.test_move_access import CHECK, PUBLISH, app_token
from tests.unit.test_security import ACTOR, ORIGIN, TENANT
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

REPOSITORY = "PerfectThymeTech/allegro"
RULES_TEXT = "A synthetic rule that nobody outside may read"
RESULT = {
    "number",
    "live",
    "result",
    "liveEtag",
    "changes",
    "platformRules",
    "environmentValues",
    "stops",
    "needs",
}


@pytest.fixture
def stage(security, signing_key, validator, configuration_graph):
    """Starts a console for one stage. All of them trust the same sign-in."""
    identity, _ = security
    clients = []

    def start(code, *, approval=False, quality=False):
        store, sink, app = CosmosStandIn(time.time), Sink(), FastAPI()
        access, repository = live_draft_store(
            identity,
            store,
            validator,
            environment_ref=f"stage-{code.lower()}",
            signing_key=signing_key,
            audit_seconds=AUDIT_SECONDS,
            quality_required=quality,
        )
        assert isinstance(repository, DraftRepository)
        asyncio.run(
            repository.writer.initialize(copy.deepcopy(configuration_graph), actor_id="fixture")
        )
        compose_live_drafts(
            app,
            access,
            repository,
            sink,
            SystemClock(),
            approval=ApprovalPolicy(approval, "Configuration.Approver" if approval else None),
            quality=QualityGate(lambda: None, required=True) if quality else None,
            environment=code,
            version_move=REPOSITORY,
        )
        person = Principal(
            str(uuid4()),
            TENANT,
            int(time.time()) + 300,
            ("Configuration.Manager",),
            display_name="Ada",
        )
        ticket = identity.sessions.issue(person)
        client = TestClient(app, base_url=ORIGIN)
        client.__enter__()
        clients.append(client)
        return SimpleNamespace(
            client=client,
            store=store,
            sink=sink,
            app=app,
            auth={
                "Cookie": f"{COOKIE}={ticket.cookie}",
                "Origin": ORIGIN,
                "X-CSRF-Token": ticket.csrf,
            },
            key=signing_key,
        )

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def call(console, step, *, role=CHECK, headers=None, **body):
    auth = {"Authorization": "Bearer " + app_token(console.key, role)}
    return console.client.post(
        f"/v1/move/{step}", headers=auth | (headers or {}), json={"run": "77"} | body
    )


def moved(console, step, **fields):
    answer = call(console, step, **fields)
    assert answer.status_code == 200, answer.text
    assert answer.headers["Cache-Control"] == "private, no-store"
    return answer.json()


def release(console, note=None, **settings):
    """An editor publishes settings in the console."""
    confirmed = console.auth | {CONFIRMATION_HEADER: "confirmed"}
    view = console.client.get(PATH, headers=console.auth).json()
    saved = console.client.put(
        PATH, headers=console.auth, json=command(view, conversationSettings=settings)
    )
    assert saved.status_code == 200, saved.text
    review = console.client.get(PATH + "/review", headers=console.auth).json()
    answer = publish_draft(console.client, confirmed, review, **({"note": note} if note else {}))
    assert answer.status_code == 200, answer.text


def records(console, action):
    return [item for item in console.sink.documents.values() if item["action"] == action]


def live(console):
    return console.store.items[console.store.items["active"]["revisionId"]]


@pytest.fixture
def stages(stage):
    """Version 2 of the source has other settings, and version 3 is live there."""
    source, target = stage("INT"), stage("PRD")
    release(source, idleTimeoutSeconds=45)
    release(source, idleTimeoutSeconds=50)
    return source, target


def test_an_export_has_the_bytes_of_the_editors_export_and_is_recorded(stages):
    source, _ = stages
    newest = live_id(source.client, source.auth)
    expected = file_of(source.client, source.auth, newest)
    source.sink.documents.clear()
    for number in (None, 3):
        fields = {} if number is None else {"number": number}
        assert moved(source, "export", **fields) == {"number": 3, "file": expected}
    first, _second = records(source, "configuration.export")
    assert (first["actor_ref"], first["correlation_id"]) == (ACTOR, "run-77")
    assert (first["revision_id"], first["reason_code"]) == (newest, "version_exported")
    older = json.loads(moved(source, "export", number=2)["file"])
    assert older["configuration"]["conversationSettings"]["idleTimeoutSeconds"] == 45
    for unknown in (4, 999_999_999):
        assert call(source, "export", number=unknown).status_code == 422


def test_a_check_names_the_changes_without_a_text_and_stores_only_its_record(stages):
    source, target = stages
    release(source, voicePlatformRules=RULES_TEXT, idleTimeoutSeconds=50)
    file = moved(source, "export")["file"]
    before = copy.deepcopy(target.store.items)
    answer = moved(target, "check", file=file)
    assert answer.keys() == RESULT
    assert (answer["number"], answer["live"]) == (4, 1)
    assert answer["liveEtag"] == target.store.items["active"]["_etag"]
    assert answer["platformRules"] is True
    assert answer["stops"] == answer["needs"] == answer["environmentValues"] == []
    changes = compare(live(target), live(source))
    assert answer["changes"] == [
        {key: change[key] for key in ("kind", "title", "summary")} for change in changes
    ]
    assert len(answer["changes"]) == 2 and RULES_TEXT not in json.dumps(answer)
    assert target.store.items == before
    (record,) = target.sink.documents.values()
    assert (record["action"], record["reason_code"]) == ("configuration.check", "version_checked")
    assert (record["revision_id"], record["correlation_id"]) == (live(target)["id"], "run-77")
    # The same again is the same result, and the live version has no change.
    assert moved(target, "check", file=file)["result"] == answer["result"]
    same = moved(source, "check", file=file)
    assert same["changes"] == [] and same["platformRules"] is False
    assert same["result"] != answer["result"]


def test_what_is_missing_or_breaks_a_rule_stops(stages, validator):
    source, target = stages
    limits = ConversationLimits({"cedar": "German"}, 1024)
    validator.conversation_limits = lambda: limits
    file = moved(source, "export")["file"]
    missing = moved(target, "check", file=settings_of(file, voice="marin"))
    (sentence,) = missing["stops"]
    assert '"marin"' in sentence and "isn't offered here" in sentence
    assert missing["result"] != moved(target, "check", file=file)["result"]

    def empty_prompt(content):
        content["configuration"]["agents"][0]["prompt"] = [" "]

    blocked = moved(target, "check", file=edited(file, empty_prompt))
    assert any("prompt" in text for text in blocked["stops"])


@pytest.mark.parametrize(
    ("options", "word"),
    [({"quality": True}, "quality check"), ({"approval": True}, "second person")],
)
def test_what_only_a_person_can_do_is_named(stages, stage, options, word):
    source, _ = stages
    answer = moved(stage("TST", **options), "check", file=moved(source, "export")["file"])
    (sentence,) = answer["needs"]
    assert word in sentence and "editor" in sentence
    assert answer["stops"] == [] and answer["changes"]


def test_a_refused_request_has_its_status_and_changes_nothing(stages, caplog):
    source, target = stages
    file = moved(source, "export")["file"]
    newer = edited(file, lambda content: content.update(formatVersion=99))
    address = "https://fixture-user:" + uuid4().hex + "@example.invalid/"
    before = copy.deepcopy((target.store.items, target.sink.documents))
    for step, body, status, code in (
        ("check", {"file": file.replace("50", "51", 1)[:-20]}, 422, "file_damaged"),
        ("check", {"file": newer}, 422, "file_newer"),
        ("check", {"file": "x" * (2 * 1024 * 1024 + 1)}, 413, "configuration_too_large"),
        ("check", {"file": "x" * (6 * 1024 * 1024)}, 413, "configuration_too_large"),
        ("check", {}, 422, "invalid_configuration"),
        ("check", {"file": 5}, 422, "invalid_configuration"),
        ("check", {"file": file, "force": True}, 422, "invalid_configuration"),
        ("check", {"file": file, "run": "7/../8"}, 422, "invalid_configuration"),
        ("export", {"number": 0}, 422, "invalid_configuration"),
        ("export", {"number": "1"}, 422, "invalid_configuration"),
        ("export", {"run": None}, 422, "invalid_configuration"),
    ):
        answer = call(target, step, **body)
        assert (answer.status_code, answer.json()["code"]) == (status, code), (step, answer.text)
        assert answer.headers["Cache-Control"] == "private, no-store"
        assert "sentences" not in answer.json()
    with_secret = edited(
        file, lambda content: content["configuration"]["agents"][0].update(prompt=[address])
    )
    refused = call(target, "check", file=with_secret)
    assert refused.status_code == 422 and refused.json()["sentences"]
    assert "fixture-user" not in refused.text + caplog.text
    assert (target.store.items, target.sink.documents) == before


def test_without_the_audit_log_there_is_no_answer(stages, monkeypatch):
    source, target = stages
    file = moved(source, "export")["file"]

    async def away(**_fields):
        raise RuntimeError("synthetic-private-detail")

    for stage, step, body in ((source, "export", {}), (target, "check", {"file": file})):
        monkeypatch.setattr(stage.sink, "create_item", away)
        answer = call(stage, step, **body)
        assert answer.status_code == 503
        assert "file" not in answer.json() and "synthetic-private" not in answer.text


def test_only_the_check_access_gets_an_answer_and_a_refusal_is_recorded(stages):
    source, target = stages
    file = moved(source, "export")["file"]
    for stage, step, body in ((source, "export", {}), (target, "check", {"file": file})):
        stage.sink.documents.clear()
        for fields, status in (
            ({"role": PUBLISH}, 403),
            ({"role": "Configuration.Manager"}, 403),
            ({"headers": {"Authorization": "******"}}, 401),
            ({"headers": {"Cookie": stage.auth["Cookie"]}}, 401),
            ({"headers": stage.auth | {"Authorization": ""}}, 401),
        ):
            assert call(stage, step, **fields, **body).status_code == status
        assert {item["action"] for item in stage.sink.documents.values()} == {"authorization.check"}
        assert len(stage.sink.documents) == 5


def test_a_draft_of_a_person_stays_and_is_not_named(stages):
    source, target = stages
    view = target.client.get(PATH, headers=target.auth).json()
    saved = target.client.put(
        PATH,
        headers=target.auth,
        json=command(view, conversationSettings={"idleTimeoutSeconds": 30}),
    )
    assert saved.status_code == 200, saved.text
    before = copy.deepcopy(target.store.items)
    answer = moved(target, "check", file=moved(source, "export")["file"])
    assert target.store.items == before
    assert [change["summary"] for change in answer["changes"]] == ["Changed"]


def test_the_routes_exist_only_with_the_setting(stage):
    console = stage("INT")
    paths = {path for path in console.app.openapi()["paths"] if path.startswith("/v1/move/")}
    assert paths and paths <= MOVE_PATHS
    assert call(console, "other").status_code == 404


def test_the_whole_console_has_the_routes_only_if_the_setting_is_there(console):
    async def scenario():
        for changes, status in ((DRAFTS, 403), (DRAFTS | VERSION_MOVE, 200)):
            async with console(changes) as app:
                token = runtime_token(roles=[CHECK], azp=str(uuid4()))
                answer = await app.outside.post(
                    "/v1/move/export",
                    headers={"Authorization": "Bearer " + token},
                    json={"run": "77"},
                )
                assert answer.status_code == status, answer.text
        assert answer.json().keys() == {"number", "file"}

    asyncio.run(scenario())
