"""Two consoles and the routes of the workflow that moves a version between them."""

import asyncio
import copy
import json
import re
import runpy
import threading
import time
from dataclasses import replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient

from management_app.adapters.configuration_repository import graph_document
from management_app.adapters.draft_repository import DraftRepository
from management_app.api.configuration import CONFIRMATION_HEADER
from management_app.composition import compose_live_drafts, live_draft_store
from management_app.security import COOKIE, MOVE_PATHS, Principal
from management_app.services.configuration_publication import runtime_projection
from management_app.services.configuration_validation import ConversationLimits
from management_app.services.draft_recovery import SystemClock
from management_app.services.drafts import DraftService
from management_app.services.quality_gate import QualityGate
from management_app.services.release_approval import ApprovalPolicy
from management_app.services.revision_changes import compare
from management_app.services.version_file import portable
from tests.conftest import CosmosStandIn, with_console_server
from tests.contract.test_drafts import command
from tests.contract.test_drafts import publish as publish_draft
from tests.contract.test_version_transfer import (
    check,
    confirm,
    edited,
    file_of,
    live_id,
    settings_of,
)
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
CLIENT = Path(__file__).resolve().parents[3] / "tools/scripts/move_version.py"
# The sign-in of a person and the list of routes. Neither reads the token.
OPEN_TO_ALL = {"/auth/login", "/auth/callback", "/openapi.json"}
HEALTH = {"/healthz", "/readyz"}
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
            repository=repository,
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


def release(console, note=None, graph=None, **settings):
    """An editor publishes settings or a whole graph in the console."""
    confirmed = console.auth | {CONFIRMATION_HEADER: "confirmed"}
    view = console.client.get(PATH, headers=console.auth).json()
    fields = {"graph": graph} if graph else {"conversationSettings": settings}
    saved = console.client.put(PATH, headers=console.auth, json=command(view, **fields))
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


def checked(console, file):
    """What a publish needs: the file, and the result and live version of its check."""
    answer = moved(console, "check", file=file)
    return {"file": file, "result": answer["result"], "liveEtag": answer["liveEtag"]}


def versions(console):
    return {item.get("revisionNumber") for item in console.store.items.values()} - {None}


def test_a_publish_makes_exactly_the_checked_version_live_once(stages):
    source, target = stages
    release(source, note="A note\nwith two lines", idleTimeoutSeconds=60)
    request = checked(target, moved(source, "export")["file"])
    target.sink.documents.clear()
    answer = moved(target, "publish", role=PUBLISH, **request)
    assert answer.keys() == RESULT and answer["result"] == request["result"]
    assert (answer["number"], answer["live"]) == (4, 1)
    now = live(target)
    assert now["revisionNumber"] == 2
    assert portable(graph_document(now)) == portable(graph_document(live(source)))
    publication = now["publication"]
    assert publication["releaseNote"] == "A note\nwith two lines"
    assert publication["publishedByName"] == "GitHub Actions"
    assert publication["origin"] == {
        "environment": "INT",
        "revisionNumber": 4,
        "changed": False,
        "run": "https://github.com/PerfectThymeTech/allegro/actions/runs/77",
    }
    assert "actions/runs" not in json.dumps(runtime_projection(now))
    assert [item["action"] for item in target.sink.documents.values()] == [
        "configuration.check",
        "draft.import",
        "configuration.publish",
    ]
    assert call(target, "publish", role=PUBLISH, **request).status_code == 409
    assert live(target) == now and versions(target) == {1, 2}


def test_the_same_steps_go_back_to_the_version_before(stages):
    console, _ = stages
    before = moved(console, "export", number=2)["file"]
    moved(console, "publish", role=PUBLISH, **checked(console, before))
    now = live(console)
    assert now["revisionNumber"] == 4 and now["conversationSettings"]["idleTimeoutSeconds"] == 45
    assert now["publication"]["origin"]["revisionNumber"] == 2
    # What is live already isn't published again.
    request = checked(console, moved(console, "export")["file"])
    assert call(console, "publish", role=PUBLISH, **request).status_code == 422
    assert live(console) == now


def test_a_publish_of_anything_else_than_was_checked_changes_nothing(stages, stage, validator):
    source, target = stages
    file = moved(source, "export")["file"]
    request = checked(target, file)
    other = checked(target, moved(source, "export", number=2)["file"])
    quality = stage("TST", quality=True)
    second = stage("ACC", approval=True)

    def empty_prompt(content):
        content["configuration"]["agents"][0]["prompt"] = [" "]

    before = {id(item): copy.deepcopy(item.store.items) for item in (target, quality, second)}
    for stop, body, status in (
        (target, {"file": file}, 409),
        (target, request | {"result": None}, 409),
        (target, request | {"liveEtag": None}, 409),
        (target, request | {"liveEtag": "another"}, 409),
        (target, request | {"result": other["result"]}, 409),
        (target, request | {"file": other["file"]}, 409),
        (target, {key: request[key] for key in ("result", "liveEtag")}, 422),
        (target, checked(target, edited(file, empty_prompt)), 422),
        (quality, checked(quality, file), 422),
        (second, checked(second, file), 422),
    ):
        answer = call(stop, "publish", role=PUBLISH, **body)
        assert answer.status_code == status, answer.text
        assert stop.store.items == before[id(stop)]
    release(target, idleTimeoutSeconds=35)
    now = live(target)
    assert call(target, "publish", role=PUBLISH, **request).status_code == 409
    assert live(target) == now


def test_something_missing_isnt_published(stages, validator):
    source, target = stages
    validator.conversation_limits = lambda: ConversationLimits({"cedar": "German"}, 1024)
    file = settings_of(moved(source, "export")["file"], voice="marin")
    before = copy.deepcopy(target.store.items)
    assert call(target, "publish", role=PUBLISH, **checked(target, file)).status_code == 422
    assert target.store.items == before


def test_a_draft_left_by_a_failed_publish_is_replaced_and_a_persons_stays(stages, monkeypatch):
    source, target = stages
    view = target.client.get(PATH, headers=target.auth).json()
    own = command(view, conversationSettings={"idleTimeoutSeconds": 30})
    assert target.client.put(PATH, headers=target.auth, json=own).status_code == 200
    persons = target.client.get(PATH, headers=target.auth).json()["graph"]
    newest, older = (moved(source, "export", number=number)["file"] for number in (3, 2))

    async def away(*_arguments, **_fields):
        raise RuntimeError("synthetic-private-detail")

    with monkeypatch.context() as patch:
        patch.setattr(DraftRepository, "publish", away)
        answer = call(target, "publish", role=PUBLISH, **checked(target, older))
    assert answer.status_code == 503 and "synthetic-private" not in answer.text
    assert live(target)["revisionNumber"] == 1
    moved(target, "publish", role=PUBLISH, **checked(target, newest))
    assert live(target)["conversationSettings"]["idleTimeoutSeconds"] == 50
    assert target.client.get(PATH, headers=target.auth).json()["graph"] == persons


def test_a_run_never_publishes_what_another_run_has_stored_in_the_same_moment(stages, monkeypatch):
    source, target = stages
    mine, other = (moved(source, "export", number=number)["file"] for number in (2, 3))
    shown, before = moved(target, "check", file=mine), copy.deepcopy(live(target))
    deliver, overtaken = DraftService._deliver, []

    async def meanwhile(self, scope, operation):
        done = await deliver(self, scope, operation)
        if not overtaken:
            overtaken.append(True)
            second = replace(self, run=self.run + "8")
            found, _ = await second.import_file(scope, {"file": other})
            fields = {key: found[key] for key in ("version", "operation", "liveEtag", "result")}
            await second.import_file(scope, fields | {"file": other, "replace": found["draft"]})
        return done

    monkeypatch.setattr(DraftService, "_deliver", meanwhile)
    approved = {key: shown[key] for key in ("result", "liveEtag")}
    answer = call(target, "publish", role=PUBLISH, file=mine, **approved)
    assert answer.status_code == 409 and overtaken and live(target) == before


def test_only_a_version_from_the_workflow_has_a_run(stages):
    source, target = stages
    file = moved(source, "export")["file"]
    moved(target, "publish", role=PUBLISH, **checked(target, file))
    # Publishing in the console once more leaves a version that the release before can read.
    release(target, idleTimeoutSeconds=40)
    assert "origin" not in live(target)["publication"]
    older = moved(source, "export", number=2)["file"]
    shown = check(target.client, target.auth, older).json()
    assert confirm(target.client, target.auth, older, shown).status_code == 200
    review = target.client.get(PATH + "/review", headers=target.auth).json()
    assert publish_draft(target.client, target.auth, review).status_code == 200
    origin = {"environment": "INT", "revisionNumber": 2, "changed": False}
    assert live(target)["publication"]["origin"] == origin


def test_each_access_is_refused_on_every_other_route_of_the_console(console):
    async def scenario():
        async with console(DRAFTS | VERSION_MOVE) as app:
            routes = {
                (method, re.sub(r"{[^}]*}", "x", route.path))
                for route in iter_route_contexts(app.api.routes)
                for method in getattr(route, "methods", None) or ()
                if route.path not in {*MOVE_PATHS, *OPEN_TO_ALL}
            }
            assert len(routes) > 20
            for role in (CHECK, PUBLISH):
                token = runtime_token(roles=[role], azp=str(uuid4()))
                for method, path in sorted(routes):
                    answer = await app.outside.request(
                        method, path, headers={"Authorization": "Bearer " + token}, json={}
                    )
                    allowed = (200,) if path in HEALTH else (401, 403, 404, 405)
                    assert answer.status_code in allowed, (method, path, answer.status_code)
                for path in MOVE_PATHS:
                    answer = await app.outside.post(
                        path, headers={"Authorization": "Bearer " + token}, json={}
                    )
                    own = path.endswith("/publish") == (role == PUBLISH)
                    assert answer.status_code == (422 if own else 403), (path, role)

    asyncio.run(scenario())


@pytest.fixture
def workflow(monkeypatch, tmp_path, capsys):
    """Runs the steps of the workflow over HTTP. Only GitHub and Entra are replaced."""
    client = runpy.run_path(str(CLIENT))
    servers, places, secrets = [], {}, []

    def serve(answer):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                status, content = answer(self.path, self.headers, body)
                self.send_response(status)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            do_POST = do_GET

            def log_message(self, *_arguments):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        servers.append((server, thread))
        return f"https://127.0.0.1:{server.server_port}"

    def sign_in(path, headers, body):
        if path.startswith("/github"):
            assert headers["Authorization"].split() == ["Bearer", "synthetic-request"]
            assert path.endswith("&audience=api://AzureADTokenExchange")
            return 200, b'{"value": "synthetic-proof"}'
        form = {key: value for key, (value,) in parse_qs(body.decode()).items()}
        stage, access = form["client_id"].split("-")
        assert path == f"/{TENANT}/oauth2/v2.0/token"
        assert form["client_assertion"] == "synthetic-proof"
        assert form["scope"] == f"api://{stage}/.default"
        role = {"check": CHECK, "publish": PUBLISH}[access]
        secrets.append(app_token(places[stage].key, role))
        return 200, json.dumps({"access_token": secrets[-1]}).encode()

    def front(console):
        def forward(path, headers, body):
            kept = {name: headers[name] for name in ("Authorization", "Content-Type")}
            answer = console.client.post(path, headers=kept, content=body)
            if path.endswith("/export") and answer.status_code == 200:
                secrets.append(answer.json()["file"])
            return answer.status_code, answer.content

        return serve(forward)

    entra = serve(sign_in)
    # The client speaks only HTTPS. These servers have no certificate.
    client["call"].__globals__.update(ENTRA=entra, HTTPSConnection=HTTPConnection)
    summary, output = tmp_path / "summary", tmp_path / "output"

    def run(source, target, *, version="", only=False):
        """Return how the run ended and its summary. The publish follows as in the workflow."""
        places.update(source=source, target=target)
        stages = {
            name: {
                "origin": front(console),
                "audience": f"api://{name}",
                "tenant": TENANT,
                "check": f"{name}-check",
                "publish": f"{name}-publish",
            }
            for name, console in places.items()
        }
        for key, value in {
            "MOVE_STAGES": json.dumps(stages),
            "SOURCE": "source",
            "TARGET": "target",
            "VERSION": version,
            "CHECK_ONLY": str(only).lower(),
            "GITHUB_RUN_ID": "77",
            "GITHUB_STEP_SUMMARY": str(summary),
            "GITHUB_OUTPUT": str(output),
            "ACTIONS_ID_TOKEN_REQUEST_URL": f"{entra}/github?api-version=2",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "synthetic-request",
        }.items():
            monkeypatch.setenv(key, value)
        for file in (summary, output):
            file.write_text("")
        ends = [client["main"]("check")]
        handed = dict(line.split("=", 1) for line in output.read_text().splitlines())
        if ends == [0] and handed:
            monkeypatch.setenv("VERSION", handed["number"])
            monkeypatch.setenv("RESULT", handed["result"])
            monkeypatch.setenv("LIVE_ETAG", handed["liveEtag"])
            ends.append(client["main"]("publish"))
        public = capsys.readouterr().out + summary.read_text() + output.read_text()
        for private in (RULES_TEXT, "synthetic-", *secrets):
            assert private not in public
        return ends, summary.read_text()

    yield run
    for server, thread in servers:
        server.shutdown()
        thread.join()
        server.server_close()


def test_the_workflow_moves_a_version_and_goes_back(stages, workflow):
    source, target = stages
    release(source, voicePlatformRules=RULES_TEXT, idleTimeoutSeconds=50)
    before = copy.deepcopy(target.store.items)
    ends, summary = workflow(source, target, only=True)
    assert ends == [0] and "R4 compared with R1, which is live in TARGET" in summary
    assert "Platform rules change." in summary and target.store.items == before
    ends, summary = workflow(source, target)
    assert ends == [0, 0] and "The version is live in TARGET, there as R2." in summary
    assert portable(graph_document(live(target))) == portable(graph_document(live(source)))
    assert live(target)["publication"]["origin"]["run"].endswith("/actions/runs/77")
    # The same version again changes nothing and asks nobody for an approval.
    ends, summary = workflow(source, target)
    assert ends == [0] and "Nothing would change." in summary and versions(target) == {1, 2}
    ends, _summary = workflow(target, target, version="1")
    assert ends == [0, 0] and versions(target) == {1, 2, 3}
    assert portable(graph_document(live(target))) == portable(
        graph_document(before[before["active"]["revisionId"]])
    )


@pytest.mark.parametrize(
    ("options", "only", "end"),
    [
        ({"quality": True}, False, 1),
        ({"quality": True}, True, 0),
        ({"approval": True}, False, 1),
    ],
)
def test_the_workflow_stops_where_only_a_person_can_publish(
    stages, stage, workflow, options, only, end
):
    source, _ = stages
    target = stage("TST", **options)
    before = copy.deepcopy(target.store.items)
    ends, summary = workflow(source, target, only=only)
    assert ends == [end] and "### What is missing" in summary and "editor" in summary
    assert target.store.items == before
    # Without a change there is nothing to publish, so nothing is missing for it either.
    ends, summary = workflow(target, target)
    assert ends == [0] and "Nothing would change." in summary


def test_the_workflow_stops_at_a_problem_and_an_unknown_version(stages, workflow, validator):
    source, target = stages
    voices = {"cedar": "German", "marin": "German"}
    validator.conversation_limits = lambda: ConversationLimits(voices, 1024)
    release(source, voice="marin", idleTimeoutSeconds=50)
    del voices["marin"]
    before = copy.deepcopy(target.store.items)
    ends, summary = workflow(source, target, only=True)
    assert ends == [1] and "isn't offered here" in summary and "Nothing was published." in summary
    ends, summary = workflow(source, target, version="999")
    assert ends == [1] and "SOURCE has no version R999." in summary
    assert target.store.items == before


@pytest.mark.parametrize("read_only", [True, False])
def test_a_server_from_the_console_moves_only_if_its_tools_only_read(
    stages, workflow, configuration_graph, read_only
):
    source, target = stages
    graph = with_console_server(configuration_graph)
    view = source.client.get(PATH, headers=source.auth).json()
    graph = {name: graph[name] for name in graph.keys() & view["graph"].keys()}
    graph.pop("conversationSettings", None)
    if not read_only:
        del graph["mcpConnections"][-1]["reviewedCapabilityCatalog"][0]["allowed"]["readOnly"]
    release(source, graph=graph)
    before = copy.deepcopy(target.store.items)
    ends, summary = workflow(source, target)
    if not read_only:
        # Somebody has to look at the tool first, which the workflow can't do for a person.
        assert ends == [1] and "whether these tools only read: search." in summary
        assert target.store.items == before
        return
    assert ends == [0, 0] and "The version is live in TARGET" in summary
    (server,) = live(target)["mcpConnections"]
    (action,) = server["reviewedCapabilityCatalog"]
    # The access of the workflow is on record as the one who allowed the tool here.
    assert action["allowed"]["allowedBy"] == ACTOR
    ends, summary = workflow(source, target)
    assert ends == [0] and "Nothing would change." in summary
