"""Status page shaping: every shown value is a host, a name, a region, a state or a time."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from management_app.services import attention
from management_app.services.attention import REACHABILITY, VOICE, Check
from management_app.state.overview import OverviewState
from management_app.state.status import StatusState, health_rows, sections
from tests.contract.test_status_api import RUNTIME_BODY


def test_sections_show_runtime_text_and_voice() -> None:
    cards = sections(
        {
            "runtime": {
                "reachable": True,
                "checkedAt": "2026-11-11T10:00:05.123456Z",
                "lastSuccessAt": "2026-11-11T09:40:00Z",
            },
            "status": RUNTIME_BODY | {"text": RUNTIME_BODY["text"] | {"secret": "private"}},
        }
    )
    assert [card["id"] for card in cards] == ["status-runtime", "status-text", "status-voice"]
    assert [card["state"] for card in cards] == ["Reachable", "Reachable", "Unreachable"]
    assert cards[0]["fields"] == [
        {"label": "Checked", "value": "", "instant": "2026-11-11T10:00:05.123456Z"}
    ]
    host = {
        "label": "Foundry service",
        "value": "caller-int-foundry.openai.azure.com",
        "instant": "",
    }
    checked = {"label": "Checked", "value": "", "instant": "2026-11-11T10:00:00Z"}
    assert cards[1]["fields"] == [
        host,
        {"label": "Deployment", "value": "gpt-6-1-sol", "instant": ""},
        checked,
        {"label": "Last call", "value": "Succeeded at ", "instant": "2026-11-11T09:58:12Z"},
    ]
    assert cards[2]["fields"] == [
        host,
        {"label": "Region", "value": "swedencentral", "instant": ""},
        {"label": "Deployment", "value": "gpt-live-1", "instant": ""},
        checked,
        {"label": "Last call", "value": "No call yet", "instant": ""},
    ]
    shown = json.dumps(cards).lower()
    for secret in ("token", "key", "secret", "password", "https://", "private"):
        assert secret not in shown


def test_unreachable_runtime_shows_the_last_success_only() -> None:
    cards = sections(
        {
            "runtime": {
                "reachable": False,
                "checkedAt": "2026-11-11T10:00:00Z",
                "lastSuccessAt": "2026-11-11T09:40:00Z",
            },
            "status": None,
        }
    )
    assert len(cards) == 1
    assert cards[0]["state"] == "Unreachable"
    assert cards[0]["fields"] == [
        {"label": "Checked", "value": "", "instant": "2026-11-11T10:00:00Z"},
        {"label": "Last success", "value": "", "instant": "2026-11-11T09:40:00Z"},
    ]
    never = sections({"runtime": {"reachable": False, "checkedAt": None}})
    assert never[0]["fields"] == [
        {"label": "Checked", "value": "Never", "instant": ""},
        {"label": "Last success", "value": "Never", "instant": ""},
    ]


def test_failed_call_preserves_the_offset_and_only_the_reviewed_prefix() -> None:
    instant = "2026-11-11T09:00:00-03:30"
    voice = RUNTIME_BODY["voice"] | {"lastCallOutcome": "failure", "lastCallAt": instant}
    cards = sections({"status": RUNTIME_BODY | {"voice": voice}})
    assert cards[2]["fields"][-1] == {
        "label": "Last call",
        "value": "Failed at ",
        "instant": instant,
    }


CHECKED = "2026-11-11T10:00:05Z"


def health(answering: bool = True, **text: object) -> list[dict[str, str]]:
    return health_rows(
        {
            "runtime": {"reachable": answering, "checkedAt": CHECKED},
            "status": RUNTIME_BODY | {"text": RUNTIME_BODY["text"] | text} if answering else None,
        }
    )


def test_health_rows_show_short_details_without_a_full_url_or_secret() -> None:
    rows = health(secret="private")
    assert rows == [
        {
            "title": "Conversation service",
            "detail": "Reachable",
            "prefix": "checked",
            "instant": CHECKED,
            "state": "Healthy",
        },
        {
            "title": "Text model",
            "detail": "gpt-6-1-sol · caller-int-foundry",
            "prefix": "last call",
            "instant": "2026-11-11T09:58:12Z",
            "state": "Healthy",
        },
        {
            "title": "Voice model",
            "detail": "gpt-live-1 · swedencentral",
            "prefix": "checked",
            "instant": "2026-11-11T10:00:00Z",
            "state": "Unreachable",
        },
    ]


@pytest.mark.parametrize(
    ("text", "state", "prefix"),
    [
        ({"lastCallAt": "2026-11-08T10:00:06Z"}, "Healthy", "last call"),
        ({"lastCallAt": "2026-11-08T10:00:05Z"}, "Idle 3 days", "last call"),
        ({"lastCallAt": "2026-11-05T12:00:00+02:00"}, "Idle 6 days", "last call"),
        ({"lastCallAt": None, "lastCallOutcome": None}, "Healthy", "no call yet"),
        (
            {"lastCallAt": "2026-11-01T10:00:00Z", "lastCallOutcome": "failure"},
            "Last call failed",
            "last call",
        ),
        (
            {
                "reachable": False,
                "lastCallAt": "2026-11-01T10:00:00Z",
                "lastCallOutcome": "failure",
            },
            "Unreachable",
            "checked",
        ),
    ],
)
def test_health_shows_the_most_serious_state(
    text: dict[str, object], state: str, prefix: str
) -> None:
    row = health(**text)[1]
    assert (row["state"], row["prefix"]) == (state, prefix)


def test_unreachable_service_leaves_both_models_not_checked() -> None:
    rows = health(answering=False)
    assert [row["state"] for row in rows] == ["Unreachable", "Not checked", "Not checked"]
    assert rows[0]["detail"] == "No answer"
    assert rows[1]["detail"] == "Needs the conversation service"
    assert (rows[1]["prefix"], rows[1]["instant"]) == ("no check", "")


class Page:
    """The states of the page behind the lock that Reflex gives a background event."""

    def __init__(self, request):
        session = SimpleNamespace(session_id="sid", client_token="token")
        self.__dict__.update(
            status=StatusState(_reflex_internal_init=True),
            overview=OverviewState(_reflex_internal_init=True),
            router=SimpleNamespace(session=session),
            _services=lambda: SimpleNamespace(request=request),
            _request=lambda refresh: StatusState._request(self, refresh),
            pages=["studio", "test"],
            written=asyncio.Event(),
        )
        self.overview.__dict__["_services"] = lambda: SimpleNamespace(
            pages=lambda *_: self.pages.copy()
        )
        self.overview._pages = self.pages.copy()
        self.overview._checks = {REACHABILITY: Check(True)}

    def __getattr__(self, name):
        return getattr(self.status, name)

    def __setattr__(self, name, value):
        setattr(self.status, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        self.written.set()

    async def get_state(self, _state):
        return self.overview

    async def run(self, event=StatusState.load):
        return [sent async for sent in event.fn(self) if sent]


def answer(called: object) -> httpx.Response:
    body = {
        "runtime": {"reachable": True, "checkedAt": CHECKED},
        "status": RUNTIME_BODY | {"voice": RUNTIME_BODY["voice"] | {"lastCallAt": called}},
    }
    return httpx.Response(200, json=body)


def test_an_invalid_last_call_time_fails_the_overview_rows_but_keeps_the_status_cards() -> None:
    text = RUNTIME_BODY["text"] | {"lastCallAt": "not-a-time"}
    body = {
        "runtime": {"reachable": True, "checkedAt": CHECKED},
        "status": RUNTIME_BODY | {"text": text},
    }

    async def request(*_args: object, **_options: object) -> httpx.Response:
        return httpx.Response(200, json=body)

    state = Page(request)
    state.health, state.checked_at = [{"state": "Healthy"}], CHECKED
    asyncio.run(state.run())
    assert [card["id"] for card in state.cards] == ["status-runtime", "status-text", "status-voice"]
    assert (state.error, state.loading) == ("", False)
    assert (state.health, state.checked_at) == ([], "")
    assert state.health_error == "Status unavailable"


def test_the_newest_read_wins_and_hands_over_the_last_voice_call() -> None:
    async def scenario() -> Page:
        started, held = asyncio.Event(), asyncio.Event()

        async def request(*_args: object, path: str, **_options: object) -> httpx.Response:
            if path.endswith("refresh=1"):
                return answer(None)
            started.set()
            await held.wait()
            return answer("not-a-time")

        page = Page(request)
        older = asyncio.create_task(page.run())
        await asyncio.wait_for(started.wait(), 5)
        assert page.overview.attention_loading
        await page.run(StatusState.refresh)
        held.set()
        await older
        return page

    page = asyncio.run(scenario())
    assert [item["title"] for item in page.overview.attention_items] == ["No voice call yet"]
    assert (page.health_error, page.loading) == ("", False)


def test_losing_test_lab_access_during_status_read_skips_the_voice_item(monkeypatch) -> None:
    find = Mock(wraps=attention.RULES[VOICE].find)
    monkeypatch.setitem(attention.RULES, VOICE, attention.RULES[VOICE]._replace(find=find))

    async def scenario() -> Page:
        started, held = asyncio.Event(), asyncio.Event()

        async def request(*_args: object, **_options: object) -> httpx.Response:
            started.set()
            await held.wait()
            return answer(None)

        page = Page(request)
        reading = asyncio.create_task(page.run())
        await asyncio.wait_for(started.wait(), 5)
        assert page.overview.attention_loading
        page.pages.remove("test")  # Still an editor, so Status and Service health may answer.
        held.set()
        await reading
        return page

    page = asyncio.run(scenario())
    assert page.overview.attention_items == []
    assert VOICE not in page.overview._checks
    assert not page.overview.attention_loading and not page.overview.attention_incomplete
    assert page.overview.attention_error == ""
    find.assert_not_called()
    assert len(page.cards) == len(page.health) == 3
    assert (page.error, page.health_error, page.loading) == ("", "", False)


def test_a_slow_or_failed_status_leaves_the_other_checks_on_the_card(monkeypatch) -> None:
    async def scenario() -> Page:
        async def limit() -> None:
            return None

        async def request(*_args: object, **_options: object) -> httpx.Response:
            async with asyncio.timeout(5):
                while not page.overview.attention_incomplete:
                    page.written.clear()
                    await page.written.wait()
            assert page.loading
            return httpx.Response(503)

        monkeypatch.setattr(attention, "limit", limit)
        page = Page(request)
        await page.run()
        return page

    page = asyncio.run(scenario())
    assert page.overview._checks[VOICE] == Check(problem="failed")
    assert (page.overview.attention_incomplete, page.error) == (True, "Status unavailable")
