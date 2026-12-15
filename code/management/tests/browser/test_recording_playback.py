"""SC-003: observe synthetic samples on Chrome's render thread, not HTTP completion."""

import struct
from dataclasses import replace

import pytest

from tests.contract.test_recordings import AUDIO, ORIGIN
from tests.contract.test_recordings import access as access
from tests.contract.test_recordings import audio as audio
from tests.unit.test_recording_playback import WINDOW, media, paired
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

pytestmark = pytest.mark.browser

# The second channel is a one-sample marker in the same buffer. It never reaches
# the destination, and distinguishes a rendered silent start from an idle device.
RENDER = """
async ([url, delay = 0]) => {
    const start = performance.now();
    const context = new AudioContext({sampleRate: 24000});
    try {
        await context.resume();
        const response = await fetch(url, {cache: "no-store", redirect: "error"});
        if (!response.ok) throw Error("playback unavailable");
        const audio = await context.decodeAudioData(await response.arrayBuffer());
        const marked = context.createBuffer(2, audio.length, 24000);
        marked.copyToChannel(audio.getChannelData(0), 0);
        marked.getChannelData(1)[0] = 1;
        const module = new Blob([`
            registerProcessor("probe", class extends AudioWorkletProcessor {
                process(inputs, outputs) {
                    const [pcm, marker] = inputs[0];
                    if (!pcm) return true;
                    const output = outputs[0][0];
                    output.set(pcm);
                    for (let i = 0; i < output.length; i++) {
                        if (marker[i] === 1) {
                            this.rendered = 0;
                            this.port.postMessage({kind: "first", value: output[i]});
                        }
                        if (this.rendered === undefined) continue;
                        if (output[i] !== 0) {
                            this.port.postMessage({kind: "audible", value: output[i],
                                offset: this.rendered});
                            this.rendered = undefined;
                            break;
                        }
                        this.rendered++;
                    }
                    return true;
                }
            });
        `], {type: "text/javascript"});
        await context.audioWorklet.addModule(URL.createObjectURL(module));
        const source = context.createBufferSource();
        source.buffer = marked;
        const probe = new AudioWorkletNode(context, "probe", {outputChannelCount: [1]});
        source.connect(probe).connect(context.destination);
        return await new Promise((resolve, reject) => {
            const result = {};
            const deadline = setTimeout(() => reject(Error("no rendered tone")), 5000);
            probe.port.onmessage = ({data}) => {
                result[data.kind] = {...data, ms: performance.now() - start};
                if (data.kind === "audible") {
                    clearTimeout(deadline);
                    resolve(result);
                }
            };
            source.start(context.currentTime + delay);
        });
    } finally {
        await context.close();
    }
}
"""


@pytest.mark.parametrize(
    "track,amplitude", [("caller", 8192), ("assistant", 4096), ("both", 12288)]
)
def test_first_render_and_audible_output_at_early_interruption_and_late_offsets(
    page, audio, track, amplitude
):
    def tone(level):
        return bytes(960) + (struct.pack("<h", level) * 12 + struct.pack("<h", -level) * 12) * 40

    blocks = [
        paired(i, tone(8192 >> i).ljust(n * 2, b"\0"), tone(4096 >> i).ljust(n * 2, b"\0"))
        for i, n in enumerate((WINDOW, WINDOW, 1440))
    ]
    audio.store.open.return_value = replace(
        media(),
        samples=2 * WINDOW + 1440,
        caller_bytes=sum(b[1] for b in blocks),
        assistant_bytes=sum(b[2] for b in blocks),
        windows=tuple((0, len(b[0])) for b in blocks),
    )
    audio.store.read_window.side_effect = lambda _, i: blocks[i][0]

    def serve(route):
        result = audio.client.get(route.request.url, headers=audio.headers)
        route.fulfill(status=result.status_code, headers=dict(result.headers), body=result.content)

    page.route(ORIGIN + "/", lambda route: route.fulfill(content_type="text/html", body="<main/>"))
    page.route(ORIGIN + AUDIO + "**", serve)
    page.goto(ORIGIN)
    for number, window in enumerate((0, 5000, 10000)):
        expected = pytest.approx((amplitude >> number) / 32768, abs=1 / 32768)
        for gap in (20, 0):
            start = window + 20 - gap
            result = page.evaluate(RENDER, [f"{AUDIO}?track={track}&startMs={start}"])
            assert result["first"]["ms"] <= 2000
            assert result["first"]["value"] == (0 if gap else expected)
            assert result["audible"]["offset"] == 24 * gap
            assert result["audible"]["value"] == expected
            if not gap:
                assert result["audible"]["ms"] <= 2000
    # The next tone is at 5020 ms. A long silent lead-in must not move it forward.
    silent = page.evaluate(RENDER, [f"{AUDIO}?track={track}&startMs=2920"])
    assert silent["first"]["ms"] <= 2000 and silent["first"]["value"] == 0
    assert silent["audible"]["offset"] == 2100 * 24
    assert len(audio.container.documents) == 7
    if track == "both":
        # Negative control: even an already decoded response misses the render deadline.
        delayed = page.evaluate(RENDER, [f"{AUDIO}?track=both&startMs=20", 2.1])
        assert delayed["first"]["ms"] > 2000
        assert delayed["audible"]["ms"] > 2000
