"""The shared live read behind the Overview: who gets it, what it returns and how often it reads."""

import asyncio
import json
from dataclasses import asdict
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from management_app.adapters.record_client import RecordsOff
from management_app.page_registry import LEGACY, V2
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

DOCUMENT = {
    "agents": [
        {"agentId": "agent-welcome", "name": "Welcome"},
        {"agentId": "agent-billing", "name": "Billing"},
    ],
    "communities": [{"communityId": "community-bank", "name": "Banking"}],
}


def running(second: int, channel="text", agent="agent-billing", community="community-bank"):
    return {
        "id": f"conversation-{second}",
        "startedAt": f"2026-12-26T09:00:{second:02}Z",
        "channels": [channel],
        "currentAgentId": agent,
        "currentCommunityId": community,
        "elapsedSeconds": 1.0,
    }


class Source:
    """A runtime, a repository, a clock and a log that the test controls."""

    def __init__(self, *rows):
        self.rows, self.now, self.reads, self.name_reads = list(rows), 100.0, 0, 0
        self.fail = self.names_fail = False
        self.gate: asyncio.Event | None = None
        self.events: list[tuple] = []

    async def live(self):
        self.reads += 1
        if self.gate is not None:
            await self.gate.wait()
        if self.fail:
            raise RuntimeError("conversation-secret")
        return self.rows

    async def read_active(self):
        self.name_reads += 1
        if self.names_fail:
            raise RuntimeError("names_unavailable")
        return DOCUMENT, "etag"

    def event(self, name, outcome, *, fields):
        self.events.append((name, outcome, dict(fields)))


def service(source: Source, *, live=True):
    from management_app.state.live_now import LiveNowServices

    return LiveNowServices(
        authorize=lambda sid, token: None,
        live=source.live if live else None,
        read_active=source.read_active,
        telemetry=source,
        clock=lambda: source.now,
    )


def ask(services, asked=7):
    return services.read("sid", "token", asked)


def test_nothing_running_is_a_good_answer_that_needs_no_names():
    source = Source()
    result = asyncio.run(ask(service(source)))
    assert (result.total, result.voice, result.text, result.rows) == (0, 0, 0, [])
    assert result.updated_at and result.asked == 7
    assert source.name_reads == 0


def test_two_and_five_conversations_are_counted_and_the_longest_three_come_first():
    first = asyncio.run(ask(service(Source(running(9), running(4, "voice")))))
    assert (first.total, first.voice, first.text) == (2, 1, 1)
    assert [row.started_at[-3:-1] for row in first.rows] == ["04", "09"]
    rows = [running(second, "voice" if second % 2 else "text") for second in (30, 5, 21, 12, 40)]
    # The runtime may add a fraction, which would sort wrongly as text.
    rows[1]["startedAt"] = "2026-12-26T09:00:05.500Z"
    rows.append(running(5))
    result = asyncio.run(ask(service(Source(*rows))))
    assert (result.total, result.voice, result.text) == (6, 2, 4)
    assert [row.started_at[17:-1] for row in result.rows] == ["05", "05.500", "12"]


def test_names_come_from_the_published_revision_and_no_identifier_leaves_the_service():
    source = Source(
        running(1, "voice"),
        running(2, agent="agent-welcome", community=None),
        running(3, agent="agent-removed", community="community-removed"),
    )
    result = asyncio.run(ask(service(source)))
    assert [(row.channel, row.agent, row.community) for row in result.rows] == [
        ("voice", "Billing", "Banking"),
        ("text", "Welcome", "Default"),
        ("text", "Unknown agent", "Unknown community"),
    ]
    sent = asdict(result)
    assert set(sent) == {"total", "voice", "text", "updated_at", "age", "asked", "rows", "off"}
    assert all(set(row) == {"channel", "agent", "community", "started_at"} for row in sent["rows"])
    text = json.dumps(sent)
    assert not any(part in text for part in ("conversation-", "agent-", "community-"))


@pytest.mark.parametrize("failure", ["fail", "names_fail"])
def test_a_failed_refresh_keeps_the_last_values_for_thirty_seconds(failure):
    async def run():
        source = Source(running(1))
        services = service(source)
        good = await ask(services)
        setattr(source, failure, True)
        source.now += 29
        kept = await ask(services)
        assert source.reads == 2
        assert (kept.total, kept.updated_at, kept.age) == (1, good.updated_at, 29)
        source.now += 1
        gone = await ask(services)
        assert (gone.total, gone.updated_at, gone.rows) == (0, "", [])
        source.now += 5
        setattr(source, failure, False)
        assert (await ask(services)).total == 1
        # Only a changed outcome is logged, and nothing but the outcome, duration and counts.
        assert [(name, outcome) for name, outcome, _ in source.events] == [
            ("live.read", "success"),
            ("live.read", "failure"),
            ("live.read", "success"),
        ]
        assert set(source.events[0][2]) == {"duration_ms", "total", "voice", "text"}
        assert set(source.events[1][2]) == {"duration_ms"}

    asyncio.run(run())


def test_records_off_drop_the_values_until_another_answer():
    async def run():
        source = Source(running(1))
        services = service(source)
        assert not (await ask(services)).off
        services.live = AsyncMock(side_effect=RecordsOff("records_off"))
        source.now += 5
        off = await ask(services)
        assert (off.off, off.total, off.updated_at) == (True, 0, "")
        services.live, source.fail = source.live, True
        source.now += 5
        failed = await ask(services)
        assert (failed.off, failed.updated_at) == (False, "")
        source.fail = False
        source.now += 5
        assert (await ask(services)).total == 1

    asyncio.run(run())


def test_the_first_failed_read_and_a_missing_client_have_no_values():
    source = Source(running(1))
    source.fail = True
    assert asyncio.run(ask(service(source))).updated_at == ""
    source = Source(running(1))
    assert asyncio.run(ask(service(source, live=False))).updated_at == ""
    assert source.reads == 0


def test_fifty_callers_and_a_cancelled_one_share_one_read_in_five_seconds():
    async def run():
        source = Source(running(1))
        source.gate = asyncio.Event()
        services = service(source)
        cancelled = asyncio.create_task(ask(services))
        callers = [asyncio.create_task(ask(services, asked)) for asked in range(50)]
        await asyncio.sleep(0)
        cancelled.cancel()
        await asyncio.sleep(0)
        source.gate.set()
        results = await asyncio.gather(*callers)
        assert [result.asked for result in results] == list(range(50))
        assert {result.total for result in results} == {1}
        source.now += 4.9
        await ask(services)
        assert source.reads == 1
        source.fail = True
        source.now += 0.1
        await ask(services)
        await ask(services)
        assert source.reads == 2, "a failed attempt counts too"

    asyncio.run(run())


def test_the_age_counts_from_the_moment_a_browser_asked():
    async def slow(services, source, *waits):
        """Callers that arrive before each wait, while one read is running."""
        source.gate = asyncio.Event()
        callers = []
        for seconds in waits:
            callers.append(asyncio.create_task(ask(services)))
            await asyncio.sleep(0)
            source.now += seconds
        source.gate.set()
        return await asyncio.gather(*callers)

    async def run():
        source = Source(running(1))
        services = service(source)
        # The browser adds the time since it asked, so a read of four seconds must not count twice.
        assert [result.age for result in await slow(services, source, 3, 1)] == [-4, -1]
        source.now += 0.5
        assert (await ask(services)).age == 0.5
        # Asked after 29 seconds, but the values are 31 seconds old when the failed read ends.
        source.now += 28.5
        source.fail = True
        assert [result.updated_at for result in await slow(services, source, 2)] == [""]
        assert source.reads == 2

    asyncio.run(run())


def test_only_an_editor_or_a_tester_gets_an_answer(monkeypatch):
    state = composed(monkeypatch, V2)
    source = Source(running(1))
    services = service(source)
    services.authorize = state.overview_services.authorize
    for role in (EDITOR, TESTER):
        assert asyncio.run(services.read(*connect(state, role), 1)).total == 1
    for roles in ((), ("Caller.Runtime",)):
        with pytest.raises(HTTPException) as refused:
            asyncio.run(services.read(*connect(state, *roles), 1))
        assert refused.value.status_code == 403
    assert source.reads == 1


def test_a_session_that_loses_access_while_waiting_gets_no_live_values():
    async def run():
        source = Source(running(1))
        source.gate = asyncio.Event()
        services = service(source)
        authorized = {"revoked", "active"}
        joined = asyncio.Event()

        def authorize(sid: str, _token: str) -> None:
            if sid not in authorized:
                raise HTTPException(status_code=403)
            if sid == "active":
                joined.set()

        services.authorize = authorize
        revoked = asyncio.create_task(services.read("revoked", "token", 1))
        active = asyncio.create_task(services.read("active", "token", 2))
        await joined.wait()
        assert source.reads == 1
        authorized.remove("revoked")
        source.gate.set()

        result = await active
        assert (result.total, result.asked, result.rows[0].agent) == (1, 2, "Billing")
        with pytest.raises(HTTPException) as refused:
            await revoked
        assert refused.value.status_code == 403
        assert source.reads == 1

    asyncio.run(run())


def test_only_the_v2_shell_has_the_live_reader(monkeypatch):
    state = composed(monkeypatch, V2)
    assert state.live_now_services.live == state.record_client.live
    assert not hasattr(composed(monkeypatch, LEGACY), "live_now_services")


@pytest.mark.parametrize(
    "outcome,fields",
    [
        ("success", {"duration_ms": 4, "total": 1, "voice": 1}),
        ("success", {"duration_ms": 4, "total": 1, "voice": 1, "text": "Billing"}),
        ("success", {"duration_ms": 4, "total": 1, "voice": 1, "text": 0, "agent": 1}),
        ("failure", {"duration_ms": -1}),
        ("failure", {}),
    ],
)
def test_the_event_refuses_anything_but_duration_and_counts(outcome, fields):
    from management_app.observability import Telemetry

    telemetry = Telemetry("management", "local")
    try:
        with pytest.raises(ValueError):
            telemetry.event("live.read", outcome, fields=fields)
        telemetry.event("live.read", "failure", fields={"duration_ms": 5000})
        assert telemetry.events[-1]["duration_ms"] == "5000"
        assert len(telemetry.events) == 1
    finally:
        telemetry.close()
