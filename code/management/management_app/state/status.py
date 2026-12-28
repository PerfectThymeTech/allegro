"""Status state: the management `GET /v1/status` answer, shaped for display."""

import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext

from management_app.services import attention
from management_app.services.attention import IDLE_DAYS, VOICE, Check
from management_app.state.editor_draft import EditorServices
from management_app.state.overview import ATTENTION_CARD, OverviewState
from management_app.state.overview_traffic import keep_focus

Document = dict[str, Any]
UNAVAILABLE = "Status unavailable"


def _field(label: str, value: str, instant: str = "") -> dict[str, str]:
    return {"label": label, "value": value, "instant": instant}


def _time_field(label: str, instant: object, prefix: str = "") -> dict[str, str]:
    if not isinstance(instant, str) or not instant:
        return _field(label, prefix + "–" if prefix else "Never")
    return _field(label, prefix, instant)


def reachable(value: object) -> str:
    return "Reachable" if value is True else "Unreachable"


def last_call(model: Document) -> dict[str, str]:
    outcome = model.get("lastCallOutcome")
    if outcome is None:
        return _field("Last call", "No call yet")
    prefix = "Succeeded at " if outcome == "success" else "Failed at "
    return _time_field("Last call", model.get("lastCallAt"), prefix)


def sections(body: Document) -> list[Document]:
    """One card per item; every value is a host, a name, a region, a state or a time."""
    runtime = body.get("runtime") or {}
    rows: list[Document] = [
        {
            "id": "status-runtime",
            "title": "Conversation service",
            "state": reachable(runtime.get("reachable")),
            "fields": [_time_field("Checked", runtime.get("checkedAt"))]
            + (
                [_time_field("Last success", runtime.get("lastSuccessAt"))]
                if not runtime.get("reachable")
                else []
            ),
        }
    ]
    status = body.get("status")
    if not isinstance(status, dict):
        return rows
    text, voice = status["text"], status["voice"]
    rows.append(
        {
            "id": "status-text",
            "title": "Text model",
            "state": reachable(text.get("reachable")),
            "fields": [
                _field("Foundry service", str(text.get("endpointHost", ""))),
                _field("Deployment", str(text.get("deployment", ""))),
                _time_field("Checked", text.get("checkedAt")),
                last_call(text),
            ],
        }
    )
    rows.append(
        {
            "id": "status-voice",
            "title": "Voice model",
            "state": reachable(voice.get("reachable")),
            "fields": [
                _field("Foundry service", str(voice.get("endpointHost", ""))),
                _field("Region", str(voice.get("region", ""))),
                _field("Deployment", str(voice.get("model", ""))),
                _time_field("Checked", voice.get("checkedAt")),
                last_call(voice),
            ],
        }
    )
    return rows


def _health(title: str, detail: str, prefix: str, instant: object, state: str) -> dict[str, str]:
    return {
        "title": title,
        "detail": detail,
        "prefix": prefix,
        "instant": instant if isinstance(instant, str) else "",
        "state": state,
    }


def _model_health(title: str, model: Document, place: str, now: object) -> dict[str, str]:
    detail = f"{model.get('deployment') or model.get('model') or ''} · {place}"
    if model.get("reachable") is not True:
        return _health(title, detail, "checked", model.get("checkedAt"), "Unreachable")
    called = model.get("lastCallAt")
    if not called:
        return _health(title, detail, "no call yet", "", "Healthy")
    state = "Healthy"
    if model.get("lastCallOutcome") == "failure":
        state = "Last call failed"
    elif now:
        age = datetime.fromisoformat(str(now)) - datetime.fromisoformat(str(called))
        if age.days >= IDLE_DAYS:
            state = f"Idle {age.days} days"
    return _health(title, detail, "last call", called, state)


def health_rows(body: Document) -> list[dict[str, str]]:
    """The conversation service and both models, each in its most serious state."""
    runtime, status = body.get("runtime") or {}, body.get("status")
    checked = runtime.get("checkedAt")
    if runtime.get("reachable") is not True or not isinstance(status, dict):
        return [
            _health("Conversation service", "No answer", "checked", checked, "Unreachable"),
            *(
                _health(title, "Needs the conversation service", "no check", "", "Not checked")
                for title in ("Text model", "Voice model")
            ),
        ]
    text, voice = status["text"], status["voice"]
    host = str(text.get("endpointHost", "")).split(".")[0]
    return [
        _health("Conversation service", "Reachable", "checked", checked, "Healthy"),
        _model_health("Text model", text, host, checked),
        _model_health("Voice model", voice, str(voice.get("region", "")), checked),
    ]


class StatusState(rx.State):
    loading: bool = False
    error: str = ""
    cards: list[Document] = []
    health: list[dict[str, str]] = []
    health_error: str = ""
    checked_at: str = ""
    _newest: int = 0

    def _services(self) -> EditorServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "editor_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, EditorServices):
            raise RuntimeError("status_unavailable")
        return services

    def _show_health(self, body: Document) -> None:
        # Overview and Channels show these rows, so they must not take the Status page down.
        try:
            self.health = health_rows(body)
            self.checked_at = self.health[0]["instant"]
        except Exception:
            self.health, self.checked_at = [], ""
            self.health_error = UNAVAILABLE

    async def _fetch(self, refresh: bool) -> AsyncIterator[Any]:
        """Read in the background, so that a slow status holds up no other card.

        Only the newest read writes. It also answers the voice check of the Overview.
        """
        async with self:
            self._newest += 1
            number = self._newest
            session = self.router.session
            who = (session.session_id, session.client_token)
            self.loading, self.error, self.health_error = True, "", ""
            overview = await self.get_state(OverviewState)
            overview._refresh_attention_pages(*who)
            overview._look(VOICE, Check(), announce=True)
        yield
        reading = asyncio.create_task(self._request(refresh))
        limit = asyncio.create_task(attention.limit())
        try:
            await asyncio.wait({reading, limit}, return_when=asyncio.FIRST_COMPLETED)
            if not reading.done():
                async with self:
                    if self._newest != number:
                        return
                    overview = await self.get_state(OverviewState)
                    overview._refresh_attention_pages(*who)
                    overview._look(VOICE, overview._late(VOICE), announce=True)
            body = await reading
        finally:
            reading.cancel()
            limit.cancel()
        async with self:
            if self._newest != number:
                return
            overview = await self.get_state(OverviewState)
            overview._refresh_attention_pages(*who)
            check = attention.checked(VOICE, body) if overview._permits_check(VOICE) else None
            if not overview._loses({VOICE: check}):
                overview._look(VOICE, check, announce=True)
                self._show(body)
                return
        yield rx.call_script(keep_focus(ATTENTION_CARD))
        async with self:
            if self._newest != number:
                return
            overview = await self.get_state(OverviewState)
            overview._refresh_attention_pages(*who)
            if check is None and overview._permits_check(VOICE):
                check = attention.checked(VOICE, body)
            overview._look(VOICE, check, announce=True)
            self._show(body)

    async def _request(self, refresh: bool) -> Document | None:
        """The answer, or None when it can't be read. Nothing of the error is logged."""
        try:
            response = await self._services().request(
                self.router.session.session_id,
                self.router.session.client_token,
                "GET",
                path="/v1/status?refresh=1" if refresh else "/v1/status",
            )
            return response.json() if response.status_code == 200 else None
        except Exception:
            return None

    def _show(self, body: Document | None) -> None:
        self.loading = False
        try:
            if body is None:
                raise ValueError("status_unavailable")
            self.cards = sections(body)
            self._show_health(body)
        except Exception:
            self.cards, self.health, self.checked_at = [], [], ""
            self.error = self.health_error = UNAVAILABLE

    @rx.event(background=True)
    async def load(self) -> AsyncIterator[Any]:
        async for sent in StatusState._fetch(self, False):
            yield sent

    @rx.event(background=True)
    async def refresh(self) -> AsyncIterator[Any]:
        async for sent in StatusState._fetch(self, True):
            yield sent
