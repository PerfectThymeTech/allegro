"""What protects the console in every response and in its log (feature 486)."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from reflex.state import FrontendEventExceptionState
from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from management_app import management_app as entrypoint
from management_app.frame_protection import FrameProtection

NO_FRAMES = "frame-ancestors 'none'"


def test_every_response_forbids_a_frame(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "build/client/login").mkdir(parents=True)
    for name in ("index.html", "login/index.html", "env.js", "404.html"):
        (tmp_path / "build/client" / name).write_text(name)
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", str(tmp_path))
    monkeypatch.setenv("__REFLEX_SKIP_COMPILE", "true")
    monkeypatch.setenv("__REFLEX_MOUNT_FRONTEND_COMPILED_APP", "true")
    monkeypatch.setattr(entrypoint, "app", entrypoint.create_app())
    local = entrypoint.create_app_from_environment()
    monkeypatch.setenv("CALLER_MODE", "live")
    # Without its lifespan the live app hasn't started, so it refuses every request itself.
    # The layer for the proxy headers is a plain function, which the test client can't call.
    starting = TestClient(entrypoint.create_app_from_environment().__wrapped__)
    with TestClient(local, follow_redirects=False) as client:
        for source, path, status in (
            (client, "/", 200),
            (client, "/healthz", 200),
            (client, "/env.js", 200),
            (starting, "/", 503),
            (client, "/login", 307),
        ):
            response = source.get(path)
            assert response.status_code == status, path
            assert response.headers.get_list("content-security-policy") == [NO_FRAMES], path
            assert response.headers.get_list("x-frame-options") == ["DENY"], path


def test_a_policy_of_the_response_stays_beside_the_rule() -> None:
    own = {"Content-Security-Policy": "default-src 'self'", "X-Frame-Options": "SAMEORIGIN"}
    response = TestClient(FrameProtection(PlainTextResponse("", headers=own))).get("/")
    assert response.headers.get_list("content-security-policy") == [
        "default-src 'self'",
        NO_FRAMES,
    ]
    assert response.headers.get_list("x-frame-options") == ["DENY"]


def test_an_error_from_the_browser_leaves_one_fixed_event(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", str(tmp_path))
    monkeypatch.setenv("__REFLEX_SKIP_COMPILE", "true")
    caplog.set_level("DEBUG")
    text = "private-first\n2026-01-01 ERROR private-second\r\nprivate-last"
    event = {
        "name": f"{FrontendEventExceptionState.get_full_name()}.handle_frontend_exception",
        "payload": {"info": text, "component_stack": text},
    }
    application = entrypoint.create_app()
    with (
        # As in live mode: Reflex looks up the app that handles an event in this context.
        application._registration_context,
        TestClient(application()) as client,
        client.websocket_connect(
            f"/_event/?EIO=4&transport=websocket&token={uuid4()}", headers={"upgrade": "websocket"}
        ) as browser,
    ):
        browser.receive_text()
        browser.send_text("40/_event,")
        browser.receive_text()
        # Reflex answers a message (43) and sends an update (42) once an event has run.
        for report, done in (
            (["client_error", {"error_type": text, "message": text}], "43"),
            (["event", event], "42"),
        ):
            caplog.clear()
            browser.send_text("42/_event,1" + json.dumps(report))
            while not browser.receive_text().startswith(done):
                pass
            [logged] = [
                json.loads(record.getMessage())
                for record in caplog.records
                if record.name == "management.events"
            ]
            assert (logged["event"], logged["outcome"]) == ("browser_error_reported", "failure")
            assert "private" not in caplog.text
