"""Notifications: who sees an event, what each person has read, and sending that never gets in the
way of the change it reports."""

import asyncio
from datetime import timedelta

import pytest

from management_app.adapters.notification_store import NotificationStore, NotificationsUnavailable
from management_app.services.notifications import Notifications, Reader
from tests.evaluation_double import PRIVATE
from tests.notifications_double import FAILED, NOW, Log, NotificationsDouble, event

KIM = Reader("made-up-kim", ("editor", "tester"))
ALEX = Reader("made-up-alex", ("editor",))
TESTER = Reader("made-up-tester", ("tester",))
PUBLISHED = {
    "type": "revision-published",
    "subject": "revision-13",
    "audience": ["editor", "tester"],
    "revision": 13,
    "person": "Kim Lee",
}
DRAFT = "0" * 32
REQUESTED = {
    "type": "review-requested",
    "subject": "2026-12-27-" + "1" * 32,
    "audience": ["approver"],
    "draft": DRAFT,
    "person": "Alex Doe",
    "exceptFor": ALEX.person,
}
APPROVED = {
    "type": "draft-approved",
    "subject": "2026-12-27-" + "1" * 32,
    "audience": ["editor"],
    "draft": DRAFT,
    "person": "Kim Lee",
    "onlyFor": ALEX.person,
}
REJECTED = APPROVED | {"type": "draft-rejected"}
QUALITY = {
    "type": "quality-run",
    "subject": "7",
    "audience": ["editor"],
    "revision": 14,
    "person": "",
    "onlyFor": ALEX.person,
    "tested": "draft",
    "outcome": "failed",
}


@pytest.fixture
def container():
    return NotificationsDouble()


@pytest.fixture
def log():
    return Log()


@pytest.fixture
def service(container, log, monkeypatch):
    monkeypatch.setattr("management_app.adapters.notification_store.TIMEOUT_SECONDS", 0.05)
    return Notifications(NotificationStore(container), log, clock=lambda: NOW)


def unread(page):
    return [row["id"].rpartition("-")[2] for row in page["notifications"] if row["unread"]]


def ids(*numbers):
    return [f"revision-published:revision-{number}" for number in numbers]


def test_a_sent_event_reaches_both_roles_with_their_own_page(service, container, log):
    async def run():
        service.send(PUBLISHED)
        await service.settle()
        return await service.page(KIM), await service.page(TESTER)

    editor, tester = asyncio.run(run())
    assert editor == {
        "notifications": [
            {
                "id": "revision-published:revision-13",
                "title": "R13 published",
                "detail": "Published by Kim Lee",
                "icon": "i-release",
                "at": "2026-12-27T09:30:00Z",
                "href": "/releases?revision=13",
                "unread": True,
            }
        ],
        "unread": 1,
    }
    assert tester["notifications"][0]["href"] == "/" and tester["unread"] == 1
    assert set(container.documents["events", "revision-published:revision-13"]) == {
        *("id", "owner", "type", "audience", "at", "revision", "person", "_etag")
    }
    assert log.events == []


def test_an_event_without_a_name_says_a_colleague(service):
    async def run():
        service.send(PUBLISHED | {"person": ""})
        await service.settle()
        return await service.page(ALEX)

    page = asyncio.run(run())
    assert page["notifications"][0]["detail"] == "Published by a colleague"


def test_the_same_event_twice_even_at_once_is_one_notification(service, log):
    async def run():
        service.send(PUBLISHED)
        service.send(PUBLISHED)
        await service.settle()
        service.send(PUBLISHED)
        await service.settle()
        return await service.page(KIM)

    assert asyncio.run(run())["unread"] == 1 and log.events == []


@pytest.mark.parametrize(
    "change",
    [
        {"note": "made-up text"},
        {"type": "other"},
        {"audience": []},
        {"audience": ["editor", "editor"]},
        {"audience": ["admin"]},
        {"revision": 0},
        {"person": "x" * 257},
        {"person": "Kim\nLee"},
        {"subject": "a/b"},
        {"draft": DRAFT},
        REQUESTED | {"exceptFor": None},
        REQUESTED | {"exceptFor": ""},
        REQUESTED | {"revision": 13},
        APPROVED | {"onlyFor": None},
        APPROVED | {"reason": "made-up text"},
    ],
)
def test_a_wrong_event_is_not_stored_and_does_not_raise(service, container, log, change):
    async def run():
        service.send((PUBLISHED if "draft" not in change or len(change) == 1 else {}) | change)
        await service.settle()

    asyncio.run(run())
    assert container.documents == {} and log.events == [FAILED]


@pytest.mark.parametrize("fault", ["failing", "hanging"])
def test_sending_never_raises_or_waits_for_the_store(service, container, log, fault):
    setattr(container, fault, True)

    async def run():
        service.send(PUBLISHED)
        assert container.calls == []  # Nothing was asked before the caller goes on.
        await service.settle()

    asyncio.run(run())
    assert len(container.calls) == 1 and log.events == [FAILED]


def test_sending_outside_a_running_loop_is_logged(service, log):
    service.send(PUBLISHED)
    assert log.events == [FAILED]


def test_a_failing_log_changes_nothing(container):
    class Broken:
        def event(self, *_args, **_fields):
            raise RuntimeError(PRIVATE)

    container.failing = True
    service = Notifications(NotificationStore(container), Broken(), clock=lambda: NOW)

    async def run():
        service.send(PUBLISHED)
        await service.settle()

    asyncio.run(run())


def test_two_people_keep_separate_reading_state(service, container):
    container.add(event(1), event(2), event(3))

    async def run():
        page = await service.mark(KIM, ids(2))
        assert unread(page) == ["3", "1"] and page["unread"] == 2
        assert (await service.mark(KIM, ids(2))) == page
        assert unread(await service.page(ALEX)) == ["3", "2", "1"]
        assert unread(await service.mark(KIM, ids(1, 2, 3))) == []
        return await service.page(ALEX)

    assert asyncio.run(run())["unread"] == 3


def test_a_lost_role_hides_its_events_and_they_cannot_be_marked(service, container):
    container.add(event(1, audience=("editor",)), event(2, audience=("tester",)), event(3))
    without = Reader(KIM.person, ("tester",))

    async def run():
        assert unread(await service.page(KIM)) == ["3", "2", "1"]
        assert unread(await service.page(without)) == ["3", "2"]
        await service.mark(without, [*ids(1), "revision-published:unknown"])
        return await service.page(KIM)

    assert unread(asyncio.run(run())) == ["3", "2", "1"]
    assert not any(owner.startswith("person:") for owner, _ in container.documents)


def test_two_tabs_that_mark_at_once_both_count(service, container):
    container.add(event(1), event(2), event(3))

    async def run():
        for pair in ((1, 2), (3, 3)):
            await asyncio.gather(*(service.mark(KIM, ids(number)) for number in pair))
        return await service.page(KIM)

    assert unread(asyncio.run(run())) == []


@pytest.mark.parametrize("races,works", [(4, True), (5, False)])
def test_marking_tries_five_times(service, container, log, races, works):
    container.add(event(1))
    container.racing = races

    async def run():
        if works:
            assert unread(await service.mark(KIM, ids(1))) == []
            return
        with pytest.raises(NotificationsUnavailable):
            await service.mark(KIM, ids(1))

    asyncio.run(run())
    assert log.events == ([] if works else [FAILED])


def test_only_the_newest_hundred_of_the_last_thirty_days_are_listed(service, container):
    container.add(*(event(number) for number in range(1, 102)))
    old = (NOW - timedelta(days=30, seconds=1)).isoformat().replace("+00:00", "Z")
    container.add(event(500, at=old))
    page = asyncio.run(service.page(KIM))
    assert unread(page) == [str(number) for number in range(101, 1, -1)] and page["unread"] == 100


def test_the_reading_record_drops_old_events_and_keeps_the_newest_two_hundred(service, container):
    stamps = {
        f"revision-published:old-{index}": (NOW - timedelta(days=20, minutes=index)).isoformat()
        for index in range(250)
    }
    stamps["revision-published:gone"] = (NOW - timedelta(days=31)).isoformat()
    container.add(
        event(1), {"id": "reading", "owner": f"person:{KIM.person}", "read": stamps, "_etag": "1"}
    )
    asyncio.run(service.mark(KIM, ids(1)))
    read = container.documents[f"person:{KIM.person}", "reading"]["read"]
    assert len(read) == 200 and ids(1)[0] in read
    assert "revision-published:old-0" in read and "revision-published:gone" not in read


@pytest.mark.parametrize(
    "damage", [{"type": "later"}, {"revision": "13"}, {"extra": "x"}, {"person": None}]
)
def test_a_damaged_event_or_unknown_type_is_skipped(service, container, log, damage):
    container.add(event(1), event(2, **damage))
    assert unread(asyncio.run(service.page(KIM))) == ["1"]
    assert log.events == [FAILED]


@pytest.mark.parametrize("fault", ["failing", "hanging"])
def test_a_failed_read_or_mark_is_one_fixed_error(service, container, log, fault):
    container.add(event(1))
    setattr(container, fault, True)

    async def run():
        for call in (service.page(KIM), service.mark(KIM, ids(1))):
            with pytest.raises(NotificationsUnavailable) as refused:
                await call
            assert PRIVATE not in str(refused.value)

    asyncio.run(run())
    assert log.events == [FAILED, FAILED]


def test_a_request_reaches_the_other_approvers_and_a_result_only_the_owner(service, container):
    approver = ("editor", "approver")
    owner, other = Reader(ALEX.person, approver), Reader(KIM.person, approver)

    async def run():
        for sent in (REQUESTED, REQUESTED, APPROVED, REJECTED):
            service.send(sent)
        await service.settle()
        return [await service.page(reader) for reader in (owner, other, KIM)]

    pages = asyncio.run(run())
    shown = [{(row["title"], row["detail"]) for row in page["notifications"]} for page in pages]
    assert shown == [
        {("Draft approved", "Approved by Kim Lee"), ("Draft rejected", "Rejected by Kim Lee")},
        {("Review requested", "Requested by Alex Doe")},
        set(),
    ]
    rows = [row for page in pages for row in page["notifications"]]
    assert {row["href"] for row in rows} == {f"/releases?draft={DRAFT}"}
    assert ALEX.person not in str(pages) and len(container.documents) == 3


def test_events_for_other_people_do_not_shorten_the_list(service, container):
    container.add(event(1))
    container.add(
        *(
            event(number, audience=("editor",), type="draft-approved", onlyFor="made-up-other")
            | {"id": f"draft-approved:{number}", "draft": DRAFT}
            for number in range(2, 150)
        )
    )
    assert unread(asyncio.run(service.page(ALEX))) == ["1"]


def test_a_quality_run_reaches_only_its_starter(service, container):
    async def run():
        for sent in (QUALITY, QUALITY, QUALITY | {"subject": "8", "outcome": "copy_expired"}):
            service.send(sent)
        await service.settle()
        return [await service.page(reader) for reader in (ALEX, KIM, TESTER)]

    mine, *others = asyncio.run(run())
    assert {(row["title"], row["detail"], row["href"]) for row in mine["notifications"]} == {
        ("Quality run finished", "Draft R14 fails the gate", "/quality"),
        ("Quality run stopped", "Draft R14: the tested copy expired", "/quality"),
    }
    assert [page["notifications"] for page in others] == [[], []] and len(container.documents) == 2


@pytest.mark.parametrize(
    "event",
    [
        PUBLISHED | {"tested": "live"},
        APPROVED | {"outcome": "passed"},
        QUALITY | {"outcome": "made up"},
        QUALITY | {"person": "Kim Lee"},
        QUALITY | {"audience": ["editor", "tester"]},
        QUALITY | {"subject": "one"},
        {name: value for name, value in QUALITY.items() if name != "onlyFor"},
    ],
)
def test_only_a_quality_run_has_a_result_and_never_a_name(service, container, log, event):
    async def run():
        service.send(event)
        await service.settle()

    asyncio.run(run())
    assert log.events == [FAILED] and container.documents == {}


def test_other_events_keep_their_form(service, container):
    async def run():
        service.send(PUBLISHED)
        await service.settle()

    asyncio.run(run())
    [stored] = container.documents.values()
    fields = {"id", "owner", "type", "audience", "at", "revision", "person", "_etag"}
    assert stored.keys() == fields
