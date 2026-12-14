"""Synthetic cases for the offline dataset and media suites."""

import struct

DATA = {
    "name": "Synthetic hours",
    "source": "synthetic_speech",
    "classification": "synthetic",
    "use": "exploratory",
    "cases": [],
}
FRESH = {"origin": {"kind": "fresh_upload"}}
REAL = {**DATA, "classification": "real", "source": "recorded_calls"}
TEXT = {
    "name": "Synthetic enquiry",
    "scenarioTag": "hours",
    "channel": "text",
    "expectedTarget": {"kind": "agent", "id": "shop"},
    "expectedResult": "Give hours",
    "turns": [{"speaker": "caller", "text": "When do you open?"}],
}
VOICE = {key: value for key, value in TEXT.items() if key != "turns"}
VOICE.update(channel="voice", transcript=TEXT["turns"])
PCM = b"\x01\x00" * 24000


def wav(pcm=PCM):
    return (
        struct.pack(
            "<4sI8sIHHIIHH4sI",
            b"RIFF",
            36 + len(pcm),
            b"WAVEfmt ",
            16,
            1,
            1,
            24000,
            48000,
            2,
            16,
            b"data",
            len(pcm),
        )
        + pcm
    )


async def new_draft(send):
    return await send("POST", "/v1/drafts", 201, {"kind": "datasets", "changes": DATA})


async def publish_text(send, dataset=REAL):
    saved = await send("POST", "/v1/datasets", 201, {**dataset, "cases": [{**TEXT, **FRESH}]})
    path = saved.headers["location"]
    case = (await send("GET", path, 200)).json()["content"]["cases"][0]
    return saved, case


def copy_of(saved, case):
    return {
        "origin": {
            "kind": "pinned_case_copy",
            "datasetId": saved.json()["id"],
            "version": saved.json()["version"],
            "caseId": case,
        }
    }


async def reserve(send, draft):
    return await send(
        "POST", draft.headers["location"] + "/cases", 201, FRESH, etag=draft.headers["etag"]
    )


async def stage_voice(send):
    draft = await new_draft(send)
    case = await reserve(send, draft)
    path = case.headers["location"]
    audio = await send(
        "PUT", path + "/audio", 204, wav(), media="audio/wav", etag=case.headers["etag"]
    )
    edited = await send("PUT", path, 204, VOICE, etag=audio.headers["etag"])
    return draft.headers["location"], case.json()["caseId"], edited.headers["etag"]
