"""Recorded sessions in Test Lab, with a double of the recordings on the server."""

import io
import json
import re
import time
import wave
from uuid import uuid4

import pytest
from playwright.sync_api import expect

from tests.browser.test_command_palette import wait_until
from tests.browser.test_frame import DISPLAY
from tests.browser.test_releases import check_axe, tab_to
from tests.browser.test_test_lab import install_synthetic_microphone
from tests.browser.test_theme import new_context
from tests.conftest import configuration_graph_document

pytestmark = pytest.mark.browser
DAY = 86_400_000
GONE = "The recording couldn't be found. It may still show up after a reload."
BUSY = "The recording can't be loaded right now."
KEPT = "The recording wasn't deleted. Try again."
CUT = "This recording is incomplete."
MEMORY = """() => Object.entries(localStorage)
    .filter(([key]) => key.startsWith('caller-lab-recordings:'))
    .map(([key, value]) => [key, JSON.parse(value)])"""


def recording(number):
    return f"t_{number:032x}"


def stored(length=65_000, state="complete"):
    return {"json": {"track": "caller", "durationMs": length, "state": state, "peaks": []}}


@pytest.fixture(scope="module")
def recordings_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(),
        identities=("recorder-light", "recorder-dark", "recorder-other"),
        mode="local",
        shell_v2=DISPLAY,
    ) as host:
        yield host


class Lab:
    """The page at 320 px, and what the server answers for each recording."""

    def __init__(self, context, host, user):
        self.context, self.host, self.user, self.answers = context, host, user, {}
        self.deletion, self.deleted = 204, []
        self.asked, self.next, self.available = [], recording(1), True
        self.page = page = context.new_page()
        page.set_viewport_size({"width": 320, "height": 800})
        # Behind the server, so that the jumps below stay before its deadlines.
        page.clock.install(time=time.time() - 25)
        page.route(
            "**/v1/console/recording-availability",
            lambda route: route.fulfill(json={"available": self.available}),
        )
        page.route("**/v1/recordings/**", self.answer)
        page.route_web_socket("**/v1/console/sessions", self.relay)
        page.add_init_script("window.media = {requests: 0, stopped: 0, commands: [], frames: 0};")
        self.open(user)
        self.part = page.get_by_role("region", name="Recording")
        self.players = self.part.locator("audio")
        self.said = page.locator("#test-recording-status")

    def open(self, user):
        self.context.clear_cookies()
        self.context.add_cookies(self.host["sessions"][user])
        self.asked.clear()
        self.page.goto(self.host["ui"] + "/test", wait_until="networkidle")
        expect(self.page.get_by_role("button", name="Start voice")).to_be_enabled(timeout=5000)

    def answer(self, route):
        identifier, _, action = route.request.url.partition("/v1/recordings/")[2].partition("/")
        if route.request.method == "DELETE":
            assert route.request.headers["x-csrf-token"]
            self.deleted.append(identifier)
            return route.fulfill(status=self.deletion)
        action = action.partition("?")[0]
        self.asked.append(identifier)
        if action == "audio":
            sound = io.BytesIO()
            with wave.open(sound, "wb") as clip:
                clip.setparams((1, 2, 24000, 0, "NONE", ""))
                clip.writeframes(bytes(48000 * 65))
            route.fulfill(body=sound.getvalue(), content_type="audio/wav")
        else:
            route.fulfill(
                **self.answers.get(identifier, {"status": 404, "json": {"code": "not_found"}})
            )

    def relay(self, socket):
        """The runtime double never records, so its first message is changed."""

        def forward(message):
            if isinstance(message, str) and '"recording"' in message:
                message = json.dumps(
                    json.loads(message) | {"recording": {"active": True, "id": self.next}}
                )
            socket.send(message)

        server = socket.connect_to_server()
        server.on_message(forward)

    def show(self):
        self.page.get_by_role("tab", name="Session").click()

    def record(self, number):
        self.next = recording(number)
        self.page.get_by_role("switch", name="Record this session").click()
        self.page.get_by_role("button", name="Start voice").click()
        expect(self.page.locator("#test-status")).to_have_text("Live")
        expect(self.page.locator("#test-record-note")).to_have_text("Recording is on")

    def end(self):
        self.page.get_by_role("button", name="End", exact=True).click()
        expect(self.page.locator("#test-status")).to_have_text("Ended")
        expect(self.part).to_contain_text("Waiting for the recording")

    def new(self):
        self.page.get_by_role("button", name="New session").click()
        dialog = self.page.get_by_role("dialog")
        dialog.get_by_role("radio", name="Voice").check()
        dialog.get_by_role("button", name="Start", exact=True).click()

    def remember(self, key, value):
        self.page.evaluate(
            "([key, value]) => localStorage.setItem(key, value)", [key, json.dumps(value)]
        )

    def delete(self, answer="Delete recording"):
        button = self.part.get_by_role("button", name="Delete recording of").first
        button.press("Enter")
        question = self.page.get_by_role("dialog")
        expect(question).to_contain_text("You can't undo this.")
        question.get_by_role("button", name=answer, exact=True).press("Enter")
        expect(question).to_be_hidden()
        return button

    def paused(self):
        return self.players.evaluate_all("players => players.map(player => player.paused)")


@pytest.fixture(params=["light", "dark"])
def lab(browser, recordings_host, request):
    with new_context(browser, recordings_host, stored=request.param) as context:
        yield Lab(context, recordings_host, f"recorder-{request.param}")


def test_lab_recordings(lab):
    page, part, players = lab.page, lab.part, lab.players
    install_synthetic_microphone(page)
    lab.show()
    expect(part).to_be_hidden()

    # Ready only at the second question, and played with the keyboard.
    lab.record(1)
    lab.end()
    expect(players).to_have_count(0)
    page.clock.fast_forward(2000)
    wait_until(page, lambda: lab.asked == [recording(1)])
    lab.answers[recording(1)] = stored()
    page.clock.fast_forward(3000)
    expect(players).to_have_count(1)
    expect(lab.said).to_have_text("The recording is ready.")
    expect(part).to_contain_text(re.compile(r"Length 1:05.*Deleted on \d+ \w{3}"))
    [[key, remembered]] = page.evaluate(MEMORY)
    assert [set(entry) for entry in remembered] == [{"id", "at"}]
    assert remembered[0]["id"] == recording(1)
    check_axe(page)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    tab_to(page, players.first)
    page.keyboard.press("Space")
    wait_until(page, lambda: lab.paused() == [False])

    # A new session stops the player. Each one ends in another way.
    for number, answer, sentence, count in (
        (2, stored(state="incomplete"), CUT, 2),
        (3, stored(length=0), "The recording couldn't be stored.", 2),
        (4, {"status": 503, "json": {"code": "unavailable"}}, BUSY, 2),
        (5, {"status": 404, "json": {"code": "not_found"}}, GONE, 3),
    ):
        lab.answers[recording(number)] = answer
        lab.new()
        lab.record(number)
        assert all(lab.paused())
        lab.end()
        page.clock.fast_forward(2000)
        if sentence == GONE:
            for seconds in (3, 5, 10, 10, 15):
                page.clock.fast_forward(seconds * 1000)
                expect(part).to_contain_text("Waiting for the recording")
            page.clock.fast_forward(15_000)
        expect(part).to_contain_text(sentence)
        expect(lab.said).to_contain_text(sentence)
        expect(players).to_have_count(count)
        if sentence == BUSY:
            lab.answers[recording(number)] = stored()
            part.get_by_role("button", name="Try again").press("Enter")
            expect(players).to_have_count(3)
            expect(part.get_by_role("heading").first).to_be_focused()
    assert [entry["id"] for entry in page.evaluate(MEMORY)[0][1]] == [
        recording(number) for number in (5, 4, 3, 2, 1)
    ]

    # Only one plays at a time.
    for position in (0, 1):
        players.nth(position).evaluate("player => player.play()")
        wait_until(
            page, lambda at=position: [i for i, p in enumerate(lab.paused()) if not p] == [at]
        )

    # After a reload, the last ten: only in the open tab, and also with recording off.
    now = page.evaluate("Date.now()")
    known = [{"id": recording(number), "at": now - number * 60_000} for number in range(1, 13)]
    lab.available = False
    everything = {entry["id"]: stored() for entry in known}
    busy, page_instead = {"status": 503}, {"body": "<p>Allegro</p>", "content_type": "text/html"}
    for remembered, changed, count, failed in (
        (known, {}, 10, False),
        (known[:3], {recording(2): {"status": 404}}, 2, False),
        (known[:3], {recording(2): busy, recording(3): busy}, 1, True),
        (known[:2], dict.fromkeys((recording(1), recording(2)), page_instead), 0, False),
        ({"damaged": True}, {}, 0, False),
        ([{"id": recording(1), "at": now - 30 * DAY}, {"id": "../x", "at": now}, 7], {}, 0, False),
    ):
        lab.answers = everything | changed
        lab.remember(key, remembered)
        lab.open(lab.user)
        expect(page.get_by_role("switch", name="Record this session")).to_be_hidden()
        assert lab.asked == []
        lab.show()
        expect(players).to_have_count(count)
        expect(part.get_by_text(BUSY)).to_have_count(int(failed))
        expect(part).to_be_visible(visible=bool(count))
        if count == 10:
            assert lab.asked == [entry["id"] for entry in known[:10]]
        if failed:
            lab.answers = everything
            part.get_by_role("button", name="Try again").click()
            expect(players).to_have_count(3)
            expect(part.get_by_text(BUSY)).to_have_count(0)

    # What has expired or can't be read is gone from the browser, too.
    assert page.evaluate(MEMORY) == []

    # Deleting needs a yes. Without one, or if the server fails, everything stays.
    lab.answers = everything
    lab.remember(key, known[:4])
    lab.open(lab.user)
    lab.show()
    expect(players).to_have_count(4)
    expect(lab.delete("Cancel")).to_be_focused()
    assert lab.deleted == []
    for lab.deletion, left in ((503, 4), (204, 3), (404, 2)):
        button = lab.delete()
        expect(part.get_by_text(KEPT)).to_have_count(int(left == 4))
        expect(players).to_have_count(left)
        expect(button if left == 4 else part.get_by_role("heading")).to_be_focused()
        expect(lab.said).to_have_text(KEPT if left == 4 else "The recording was deleted.")
    assert lab.deleted == [recording(1), recording(1), recording(2)]
    assert page.evaluate(MEMORY) == [[key, known[2:4]]]

    # The session belongs to somebody else by now, or has expired.
    signed_in = "**/auth/session*"
    page.route(
        signed_in,
        lambda route: route.fulfill(json=route.fetch().json() | {"actor_ref": str(uuid4())}),
    )
    lab.delete()
    expect(part.get_by_text(KEPT)).to_have_count(1)
    page.unroute(signed_in)
    page.route(signed_in, lambda route: route.fulfill(status=401))
    lab.delete()
    expect(page.get_by_test_id("sign-in").first).to_be_visible()
    page.unroute(signed_in)
    assert len(lab.deleted) == 3
    assert page.evaluate(MEMORY) == [[key, known[2:4]]]

    # The last ones, which stay gone after a reload.
    lab.deletion = 204
    lab.open(lab.user)
    lab.show()
    for left in (1, 0):
        lab.delete()
        expect(players).to_have_count(left)
    expect(part).to_be_hidden()
    expect(page.get_by_role("tab", name="Session")).to_be_focused()
    lab.open(lab.user)
    lab.show()
    expect(part).to_be_hidden()
    assert lab.asked == []

    # Somebody else in the same browser.
    lab.remember(key, known)
    other = Lab(lab.context, lab.host, "recorder-other")
    other.show()
    expect(other.page.get_by_role("tabpanel", name="Session")).to_contain_text("Revision")
    expect(other.part).to_be_hidden()
    assert other.asked == []
