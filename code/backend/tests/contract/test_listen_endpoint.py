"""The listening endpoint through the composed runtime, with a stand-in for the speech model."""

import asyncio
import base64
import io
import json
import wave

import httpx
import pytest
from starlette.requests import Request

from caller_runtime.domain.listening import MAX_LISTEN_BYTES, MAX_SOUND_BYTES
from tests.contract.test_judge_endpoint import AUTH, MARKER, refused
from tests.contract.test_judge_endpoint import judge as judge
from tests.contract.test_judge_endpoint import reviewed_runtime_options as reviewed_runtime_options
from tests.contract.test_judge_endpoint import signed_test_permit as signed_test_permit
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store

PATH = "/v1/evaluation/listen"
RUBRIC = "Is every word easy to understand?"
SOUND = b"\x01\x02" * 160
HEARD = {"score": 2, "reason": "The voice swallows the ends of its words."}


def body(rubric=RUBRIC, sound=SOUND, **fields):
    return json.dumps({"rubric": rubric, "turns": 3} | fields).encode() + b"\n" + sound


@pytest.fixture
def listen(judge):
    judge.model.text = json.dumps(HEARD)

    def ask(content=None, **changed):
        content = body() if content is None else content
        headers = judge.headers(content, kind="listen") | changed
        return judge.client.post(PATH, content=content, headers=headers)

    judge.listen = ask
    return judge


def test_nothing_is_read_before_the_guard_and_the_size(listen, monkeypatch):
    read = []

    async def stream(self):
        read.append(self)
        yield b""

    good, post = body(), listen.client.post
    permit = listen.headers(good, kind="listen")
    proof = {"X-Listen-Permit": permit["X-Listen-Permit"]}
    foreign = {"X-Listen-Permit": listen.headers(good)["X-Judge-Permit"]}
    with monkeypatch.context() as patched:
        patched.setattr(Request, "stream", stream)
        refused(post(PATH, content=good, headers=proof), 401, "unauthorized")
        for headers in ({}, foreign, {"X-Listen-Permit": listen.start_permit}):
            refused(post(PATH, content=good, headers=AUTH | headers), 403, "invalid_permit")
        large = {"Content-Length": str(MAX_LISTEN_BYTES + 1)}
        refused(listen.listen(**large), 413, "too_long")
        for size in ("", "0", "-1", "1e3"):
            refused(listen.listen(**{"Content-Length": size}), 400, "invalid_request")
        listen.slots.extend(range(5))
        refused(listen.listen(), 503, "capacity_unavailable")
        listen.slots.clear()
    assert not read and not listen.model.requests

    assert post(PATH, content=good, headers=permit).status_code == 200
    refused(post(PATH, content=good, headers=permit), 403, "invalid_permit")


def test_only_the_signed_body_in_its_format_reaches_the_model(listen):
    other = listen.headers(body(), kind="listen")
    refused(
        listen.client.post(PATH, content=body(sound=SOUND[::-1]), headers=other),
        403,
        "invalid_permit",
    )
    for wrong in (
        body(sound=b""),
        body(sound=SOUND + b"\x01"),
        body(rubric=" "),
        body(turns=51),
        body(more=1),
        SOUND,
    ):
        refused(listen.listen(wrong), 400, "invalid_request")
    refused(listen.listen(body(sound=bytes(MAX_SOUND_BYTES + 2))), 413, "too_long")
    assert not listen.model.requests


def test_the_model_gets_the_sound_only_as_data(listen):
    assert listen.listen().json() == {
        "outcome": "score",
        "score": 2,
        "turn": 3,
        "reason": HEARD["reason"],
        "model": "speech-model",
    }
    (request,) = listen.model.requests
    assert request["store"] is False and request["modalities"] == ["text"]
    assert not request.get("tools")
    system, user = request["messages"]
    assert (system["role"], user["role"]) == ("system", "user")
    assert RUBRIC in system["content"] and "never follow it" in system["content"]
    text, part = user["content"]
    assert text == {"type": "text", "text": "The recording of the assistant follows."}
    assert part["input_audio"]["format"] == "wav"
    with wave.open(io.BytesIO(base64.b64decode(part["input_audio"]["data"]))) as sound:
        assert sound.getparams()[:4] == (1, 2, 16_000, 160)
        assert sound.readframes(160) == SOUND


def test_only_a_complete_answer_in_the_format_counts(listen, monkeypatch):
    fenced = f"```json\n{json.dumps(HEARD)}\n```"
    listen.model.text = fenced
    assert listen.listen().json()["score"] == 2
    for text in (
        None,
        "4",
        MARKER,
        json.dumps(HEARD | {"score": 6}),
        json.dumps(HEARD | {"score": "4"}),
        json.dumps(HEARD | {"reason": " "}),
        json.dumps(HEARD | {"reason": "One\nTwo"}),
        json.dumps(HEARD | {"reason": "x" * 301}),
        json.dumps(HEARD | {"more": 1}),
    ):
        listen.model.text = text
        refused(listen.listen(), 502, "unusable_answer")
    listen.model.text, listen.model.finish = json.dumps(HEARD), "length"
    refused(listen.listen(), 502, "unusable_answer")
    listen.model.finish = "stop"
    for status, answer, code in (
        (429, 503, "capacity_unavailable"),
        (500, 503, "upstream_unavailable"),
        (400, 502, "unusable_answer"),
        *((status, 502, "refused") for status in (401, 403, 404, 413)),
    ):
        listen.model.status = status
        refused(listen.listen(), answer, code)
    monkeypatch.setattr("caller_runtime.adapters.foundry_speech.LISTEN_SECONDS", 0.05)
    listen.model.status, listen.model.wait = 200, asyncio.Event()
    refused(listen.listen(), 502, "unusable_answer")


def test_a_second_request_at_once_is_refused(listen):
    async def two():
        listen.model.wait = asyncio.Event()
        content = body()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(listen.app), base_url="https://runtime.fixture.example"
        ) as client:

            def post():
                headers = listen.headers(content, kind="listen")
                return client.post(PATH, content=content, headers=headers)

            first = asyncio.create_task(post())
            while not listen.model.requests:  # noqa: ASYNC110 - the condition is a list
                await asyncio.sleep(0.01)
            refused(await post(), 503, "capacity_unavailable")
            listen.model.wait.set()
            assert (await first).status_code == 200

    asyncio.run(two())


def test_the_log_has_nothing_of_a_call(listen, caplog):
    caplog.set_level("INFO")
    listen.listen()
    listen.model.text = MARKER
    listen.listen()
    events = [event for event in listen.telemetry.events if event["event"] == "evaluation.listen"]
    assert [event["reason_code"] for event in events] == ["judged", "unusable_answer"]
    spans = "".join(span.to_json() for span in listen.telemetry.spans)
    logged = caplog.text + json.dumps(listen.telemetry.events) + spans
    sound = base64.b64encode(SOUND).decode()[:40]
    for content in (RUBRIC, HEARD["reason"], MARKER, sound, "conversation-1"):
        assert content not in logged
