"""Allegro gets quieter in a voice test as soon as the caller starts to speak."""

from itertools import pairwise

import pytest

from tests.browser.test_lab_voice_status import PACKET_MS, QUICK_MS, Call, call

__all__ = ["call"]
pytestmark = pytest.mark.browser

LOWERED = 0.2
# How loud the caller is, and how loud the echo of Allegro's own voice may be.
CALLER, ECHO = 0.2, 0.06
VOICE = 4000

SETUP = r"""() => {
    // Every volume step of the present voice test. All of them apply, one after the other.
    window.steps = [];
    window.AudioContext = class extends AudioContext {
        constructor() {
            super();
            steps = [];
            const make = this.createGain;
            this.createGain = () => {
                const part = make();
                steps.push(part.gain);
                return part;
            };
        }
    };
    window.heard = () => steps.reduce((volume, step) => volume * step.value, 1);
    // The packets in the order in which they are played, and those confirmed to the service.
    window.played = []; window.confirmed = [];
    window.follow = () => {
        const {port} = lab.node, {socket} = lab, post = port.postMessage, send = socket.send;
        port.postMessage = value => {
            if (value.type === 'play') played.push(value.sequence);
            post(value);
        };
        socket.send = value => {
            const command = typeof value === 'string' ? JSON.parse(value) : {};
            if (command.type === 'audio.played') confirmed.push(command.audioSequence);
            send(value);
        };
    };
    // 40 ms of the voice, also of the next agent after a handover.
    window.speak = peak => {
        const raw = new ArrayBuffer(1929), view = new DataView(raw);
        const sequence = lab.budget.outputSequence + 1;
        view.setUint8(0, 1); view.setUint32(1, lab.budget.generation);
        view.setUint32(5, sequence); view.setInt16(9, peak, true);
        lab.message(raw, lab.epoch);
        return sequence;
    };
}"""
KEPT = """() => {
    const {step, levels, callerAt, voiceAt, nextAt, loweredAt} = lab.volume;
    return [step, levels, callerAt, voiceAt, nextAt, loweredAt];
}"""


class LoudCall(Call):
    """One voice test on a stopped clock, whose volume can be followed."""

    def begin(self):
        super().begin()
        self.page.evaluate("() => follow()")

    @property
    def volume(self):
        return self.page.evaluate("() => heard()")

    def talk(self, milliseconds, caller=0.0, voice=VOICE):
        """Both at once, and the volume at the start of every 40 ms and at the end."""
        volumes = [self.volume]
        for _ in range(milliseconds // PACKET_MS):
            number = self.page.evaluate(
                "([level, peak]) => { hear(level); hear(level); return speak(peak); }",
                [round(caller * 32768), voice],
            )
            self.wait(PACKET_MS)
            self.page.evaluate("number => finished(number)", number)
            volumes.append(self.volume)
        return volumes

    def lower(self):
        assert self.talk(400) == [1] * 11
        assert self.talk(QUICK_MS, caller=CALLER)[-1] == pytest.approx(LOWERED, abs=0.01)


@pytest.fixture
def loud(call):
    call.page.evaluate("() => lab.stop()")
    call.wait(11000)
    call.page.evaluate(SETUP)
    call.page.evaluate("() => { sent.length = 0; }")
    loud = LoudCall(call.page)
    loud.begin()
    return loud


def lowered(volumes):
    return max(volumes) == pytest.approx(LOWERED, abs=0.01)


def nothing_left_behind(loud):
    """The change of the volume stays in the page."""
    assert set(loud.page.evaluate("() => sent")) <= {"sound", "audio.played", "stop"}
    assert loud.page.evaluate("() => stored") == 0
    assert loud.printed == []


def test_the_voice_gets_quieter_and_comes_back(loud):
    loud.lower()
    # Neither a pause of the caller nor one of the voice brings the volume back.
    assert lowered(loud.talk(480))
    assert lowered(loud.talk(480, caller=CALLER, voice=0))
    assert lowered(loud.talk(QUICK_MS, caller=CALLER))

    # The caller is quiet, and Allegro goes on.
    assert lowered(loud.talk(560))
    rising = loud.talk(480)
    assert rising == sorted(rising)
    assert 0.3 < rising[3] < 0.8
    assert rising[-1] == pytest.approx(1, abs=0.05)
    assert loud.talk(400)[-1] == pytest.approx(1, abs=0.01)

    # A second sound.
    assert loud.talk(QUICK_MS, caller=CALLER)[-1] == pytest.approx(LOWERED, abs=0.01)
    loud.talk(1600)
    played, confirmed = loud.page.evaluate("() => [played, confirmed]")
    assert played == confirmed == list(range(1, len(played) + 1))
    assert loud.page.evaluate("() => lab.terminal") is False
    nothing_left_behind(loud)


def long_sound(loud):
    loud.lower()
    # Lowered 40 ms after the sound began, so 160 ms of the 5 s are over.
    assert lowered(loud.talk(4800, caller=CALLER))
    assert loud.talk(640, caller=CALLER)[-1] == pytest.approx(1, abs=0.05)
    # The same sound goes on, also after a short pause.
    assert min(loud.talk(4400, caller=CALLER)) > 0.95
    assert min(loud.talk(480) + loud.talk(QUICK_MS, caller=CALLER)) > 0.99
    loud.talk(640)
    assert loud.talk(QUICK_MS, caller=CALLER)[-1] == pytest.approx(LOWERED, abs=0.01)


def voice_ends(loud):
    loud.lower()
    # Allegro stops, and the caller goes on speaking.
    loud.caller(560)
    assert loud.volume == pytest.approx(LOWERED, abs=0.01)
    loud.caller(120)
    assert loud.volume == pytest.approx(1, abs=0.01)
    assert min(loud.talk(800, caller=CALLER)) > 0.99


def next_words(loud):
    # They begin just after the pause, before the next piece of the microphone.
    loud.lower()
    loud.wait(610)
    assert loud.volume == pytest.approx(LOWERED, abs=0.01)
    number = loud.page.evaluate("peak => speak(peak)", VOICE)
    assert loud.volume == 1
    loud.wait(PACKET_MS)
    loud.page.evaluate("number => finished(number)", number)
    loud.talk(640)

    # The caller stopped shortly before the voice, so the volume is already rising.
    loud.lower()
    loud.caller(600, level=0)
    assert 0.3 < loud.volume < 0.8
    loud.wait(10)
    loud.page.evaluate("peak => speak(peak)", VOICE)
    assert loud.volume == 1


def behind_silence(loud, pause):
    """The volume at the start of the next words and 10 ms later, with 200 ms always waiting."""
    loud.lower()
    loud.wait(pause % PACKET_MS)
    pieces = [0] * (pause // PACKET_MS) + [VOICE]
    waiting = [loud.page.evaluate("peak => speak(peak)", piece) for piece in pieces[:5]]
    for following in [*pieces[5:], *[None] * 5]:
        volumes = [loud.volume]
        loud.wait(10)
        loud.page.evaluate("() => hear(6554)")
        volumes.append(loud.volume)
        loud.wait(20)
        loud.page.evaluate("() => hear(6554)")
        loud.wait(10)
        loud.page.evaluate("number => finished(number)", waiting.pop(0))
        if following is not None:
            waiting.append(loud.page.evaluate("peak => speak(peak)", following))
    return volumes


def waiting_words(loud):
    assert behind_silence(loud, 605) == [1, 1]


def short_pause(loud):
    # The words begin before 600 ms are over, so the volume doesn't jump in the middle of them.
    assert behind_silence(loud, 595) == pytest.approx([LOWERED] * 2, abs=0.01)


def handover(loud):
    loud.lower()
    # A packet still waits when the next agent takes over.
    loud.page.evaluate("""() => {
        hear(6000); speak(4000);
        receive('generation.changed', {generation: 2, reason: 'agent_changed'});
    }""")
    loud.wait(PACKET_MS)
    assert loud.volume == pytest.approx(1, abs=0.02)
    # The new agent speaks, and the caller still does.
    assert min(loud.talk(800, caller=CALLER)[1:]) > 0.99
    assert loud.page.evaluate("() => lab.budget.generation") == 2


def caller_was_first(loud):
    loud.caller(400, level=CALLER)
    assert loud.talk(1000, caller=CALLER) == [1] * 26


def one_knock(loud):
    loud.talk(400)
    loud.caller(20, level=0.9)
    assert loud.talk(400) == [1] * 11


def echo(loud):
    assert loud.talk(2000, caller=ECHO) == [1] * 51


@pytest.mark.parametrize(
    "goes_on",
    [
        long_sound,
        voice_ends,
        next_words,
        waiting_words,
        short_pause,
        handover,
        caller_was_first,
        one_knock,
        echo,
        "() => lab.stop()",
        "() => receive('ended', "
        "{code: 'inactivity', cleanupStatus: 'complete', correlationId: 'one'})",
        "() => lab.stop('unavailable')",
    ],
    ids=lambda case: getattr(case, "__name__", case),
)
def test_the_volume_comes_back(loud, goes_on):
    if callable(goes_on):
        goes_on(loud)
        assert loud.page.evaluate("() => lab.terminal") is False
    else:
        # The other cases end the voice test while the volume is lower.
        loud.lower()
        loud.page.evaluate(goes_on)
        assert loud.page.evaluate("() => lab.terminal") is True
        assert loud.volume == 0
        assert loud.page.evaluate(KEPT) == [None, [], None, None, None, None]
        # The stop is over by now, with or without a receipt.
        loud.wait(11000)
        loud.begin()
        assert loud.talk(400)[1:] == [1] * 10
    nothing_left_behind(loud)


def muted_while_lowered(loud):
    loud.lower()
    loud.press()
    rising = loud.talk(480, caller=CALLER)
    assert 0.3 < rising[3] < 0.8
    assert rising == sorted(rising)
    assert rising[-1] == pytest.approx(1, abs=0.05)


def sound_while_muted(loud):
    loud.press()
    assert loud.talk(1000, caller=CALLER) == [1] * 26


def unmuted_again(loud):
    # The caller speaks until the press, and right after the next one.
    loud.lower()
    loud.press()
    assert loud.talk(QUICK_MS)[-1] > 0.5
    loud.press()
    assert loud.talk(QUICK_MS, caller=CALLER)[-1] == pytest.approx(LOWERED, abs=0.01)


def muted_sound(loud):
    loud.talk(400)
    loud.page.evaluate("() => lab.muteOutput()")
    # The existing step stays silent while the caller speaks and stops.
    volumes = loud.talk(400, caller=CALLER) + loud.talk(1600)
    assert volumes == [0] * len(volumes)
    loud.page.evaluate("() => lab.muteOutput()")
    assert loud.page.evaluate("() => lab.gain.gain.value") == 1
    assert loud.volume == pytest.approx(1, abs=0.01)


def muted_sound_for_a_moment(loud):
    # The caller speaks while the replies are muted, and still does when they are back.
    loud.talk(400)
    loud.page.evaluate("() => lab.muteOutput()")
    assert loud.talk(400, caller=CALLER) == [0] * 11
    loud.page.evaluate("() => lab.muteOutput()")
    assert loud.volume == 1
    assert loud.talk(400, caller=CALLER) == [1] * 11
    loud.talk(640)

    # Muting the replies ends a lowered volume.
    loud.lower()
    loud.page.evaluate("() => { lab.muteOutput(); lab.muteOutput(); }")
    assert loud.volume == 1
    # What is played meanwhile is still confirmed to the service.
    played, confirmed = loud.page.evaluate("() => [played, confirmed]")
    assert played == confirmed == list(range(1, len(played) + 1))


@pytest.mark.parametrize(
    "goes_on",
    [
        muted_while_lowered,
        sound_while_muted,
        unmuted_again,
        muted_sound,
        muted_sound_for_a_moment,
    ],
    ids=lambda case: case.__name__,
)
def test_muting_works_as_before(loud, goes_on):
    goes_on(loud)
    assert loud.page.evaluate("() => lab.terminal") is False
    nothing_left_behind(loud)


def test_the_volume_changes_without_a_jump(page):
    from management_app.components.lab_volume_js import LAB_VOLUME_CODE

    page.set_content("")
    page.add_script_tag(content=LAB_VOLUME_CODE)
    # The caller speaks twice while Allegro does, the second time while the volume rises.
    changes, sound = page.evaluate("""async () => {
        const rate = 24000, context = new OfflineAudioContext(1, 2.4 * rate, rate);
        performance.now = () => context.currentTime * 1000;
        const volume = new LabVolume(), source = context.createConstantSource();
        source.connect(volume.speaker(context));
        source.start();
        const changes = [], change = volume.change;
        volume.change = function(...values) {
            changes.push(context.currentTime);
            change.apply(this, values);
        };
        for (let time = 0.02; time < 2.39; time += 0.02)
            void context.suspend(time).then(() => {
                const loud = time > 0.19 && time < 0.31 || time > 0.99 && time < 1.11;
                volume.level(loud ? 0.2 : 0);
                volume.voice();
                void context.resume();
            });
        const rendered = await context.startRendering();
        return [changes, Array.from(rendered.getChannelData(0))];
    }""")
    down, up, again, back = (round(time * 24000) for time in changes)
    assert down < up < again < back
    assert sound[down - 1] == 1
    for start in (down, again):
        assert sound[start + 1200] <= 0.25
    # The second sound came while the volume was still rising.
    assert 0.3 < sound[again] < 0.95
    assert sound[back + 12000] >= 0.9
    assert max(abs(after - before) for before, after in pairwise(sound)) < 0.01


def test_the_volume_is_full_at_once_in_silence(page):
    from management_app.components.lab_volume_js import LAB_VOLUME_CODE

    page.set_content("")
    page.add_script_tag(content=LAB_VOLUME_CODE)
    # The caller stops shortly before the voice, so the volume already rises when the pause ends.
    sound = page.evaluate("""async () => {
        const rate = 24000, context = new OfflineAudioContext(1, rate, rate);
        performance.now = () => context.currentTime * 1000;
        const volume = new LabVolume(), source = context.createConstantSource();
        source.connect(volume.speaker(context));
        source.start();
        for (let time = 0.02; time < 0.99; time += 0.02)
            void context.suspend(time).then(() => {
                volume.level(time > 0.09 && time < 0.21 ? 0.2 : 0);
                if (time < 0.27) volume.voice();
                void context.resume();
            });
        return Array.from((await context.startRendering()).getChannelData(0));
    }""")
    full = next(number for number in range(12000, len(sound)) if sound[number] == 1)
    # 600 ms after the last sound of the voice, at 0.26 s, and up to one piece later.
    assert 0.85 * 24000 < full < 0.89 * 24000
    assert 0.3 < sound[full - 1] < 0.8
    assert set(sound[full:]) == {1}
