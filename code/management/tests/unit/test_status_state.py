"""Status page shaping: every shown value is a host, a name, a region, a state or a time."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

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


def test_an_invalid_last_call_time_fails_the_overview_rows_but_keeps_the_status_cards() -> None:
    text = RUNTIME_BODY["text"] | {"lastCallAt": "not-a-time"}
    body = {
        "runtime": {"reachable": True, "checkedAt": CHECKED},
        "status": RUNTIME_BODY | {"text": text},
    }

    async def request(*_args: object, **_options: object) -> httpx.Response:
        return httpx.Response(200, json=body)

    state = SimpleNamespace(
        router=SimpleNamespace(session=SimpleNamespace(session_id="sid", client_token="token")),
        _services=lambda: SimpleNamespace(request=request),
        _show_health=lambda answer: StatusState._show_health(state, answer),
        health=[{"state": "Healthy"}],
        checked_at=CHECKED,
    )

    async def fetch() -> None:
        async for _update in StatusState._fetch(state, False):
            pass

    asyncio.run(fetch())
    assert [card["id"] for card in state.cards] == ["status-runtime", "status-text", "status-voice"]
    assert (state.error, state.loading) == ("", False)
    assert (state.health, state.checked_at) == ([], "")
    assert state.health_error == "Status unavailable"
