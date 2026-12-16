"""Status page shaping: every shown value is a host, a name, a region, a state or a time."""

import json

from management_app.state.status import sections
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
