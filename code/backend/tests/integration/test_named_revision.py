"""A test session on the content its permit names; sessions beside it keep the live revision."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

from caller_runtime.observability import Telemetry
from caller_runtime.services.admission import AdmissionError
from tests.contract.test_text_endpoint import text_runtime
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_configuration_cache import rehashed, schema_two_one
from tests.unit.test_conversation import text_execution_case as text_execution_case

ORIGIN = "https://management.fixture.example"
# A test in Test Lab, by text or voice, and a conversation of a run on a draft.
KINDS = ["text", "speech", "run"]


@pytest.fixture
def case(
    reviewed_runtime_options,
    signed_test_permit,
    admission_case,
    text_execution_case,
    live_case,
    runtime_revision_v2,
):
    _, repository, container, clock, permit, _ = admission_case
    live = runtime_revision_v2(2)
    tested = schema_two_one(runtime_revision_v2(1), voice="quartz", idleTimeoutSeconds=60)
    reads, sockets = [], []
    text_execution_case[4]["prepare"] = True  # the fixture's answer to the voice preparation

    async def answered(request):
        return httpx.Response(200, json=tested, headers={"cache-control": "no-store"})

    parts = SimpleNamespace(live=live, tested=tested, answer=answered, reads=reads, clock=clock)

    async def management(request):
        assert request.headers["authorization"].endswith("synthetic-endpoint-token")
        if str(request.url) == ORIGIN + "/v2/runtime/configuration":
            return httpx.Response(200, json=live, headers={"etag": '"live"'})
        reads.append(str(request.url))
        return await parts.answer(request)

    async def connect(url, **options):
        sockets.append(type(live_case[3])())
        return sockets[-1]

    runtime, _, _ = text_runtime(
        reviewed_runtime_options,
        signed_test_permit,
        container,
        text_execution_case,
        runtime_revision_v2,
        None,
    )
    runtime._configuration_transport = httpx.MockTransport(management)
    runtime._live_socket_factory = connect

    def named(number, kind, **changes):
        mode, extra = ("text", {"origin": "quality_run"}) if kind == "run" else (kind, {})
        choice = {"id": tested["id"], "fingerprint": tested["policyHash"]} | changes
        assertion = permit(number, actor=f"manager-{number}", mode=mode)
        document = assertion.model_dump(mode="json", by_alias=True) | extra | {"revision": choice}
        return type(assertion).model_validate_json(
            httpx.Request("P", ORIGIN, json=document).content
        )

    async def slots():
        deadline = asyncio.get_running_loop().time() + 1
        return (await repository.read(deadline=deadline)).authority.slots

    def run(scenario):
        telemetry = Telemetry("caller-runtime", "local")

        async def running():
            deadline = asyncio.get_running_loop().time() + 1
            await repository.initialize(now=clock.utc_now(), deadline=deadline)
            async with runtime.running(telemetry):
                await scenario()

        try:
            asyncio.run(running())
        finally:
            telemetry.close()

    parts.runtime, parts.permit, parts.named = runtime, permit, named
    parts.sockets, parts.slots, parts.run = sockets, slots, run
    parts.emit = text_execution_case[1]
    return parts


@pytest.mark.parametrize("kind", KINDS)
def test_only_the_named_session_uses_the_tested_revision(case, kind):
    mode = "speech" if kind == "speech" else "text"

    async def scenario():
        start = case.runtime.start
        beside = await start(case.permit(1, actor="manager-1", mode=mode), emit=case.emit)
        current = case.runtime.cache.current
        tested = await start(case.named(2, kind), emit=case.emit)
        after = await start(case.permit(3, actor="manager-3", mode=mode), emit=case.emit)
        assert case.reads == [ORIGIN + "/v2/runtime/test-revisions/" + case.tested["id"]]
        assert tested.policy.slot.revision_id == case.tested["id"]
        assert tested.policy.slot.policy_hash == case.tested["policyHash"]
        assert tested.policy.slot.idle_seconds == 60
        for other in (beside, after):
            assert other.policy.slot.revision_id == case.live["id"]
            assert other.policy.slot.idle_seconds == 120
        assert case.runtime.cache.current.revision_id == current.revision_id == case.live["id"]
        voices = ["quartz" in str(socket.start) for socket in case.sockets]
        assert voices == ([False, True, False] if mode == "speech" else [])
        for controller in (beside, tested, after):
            assert await controller.close()

    case.run(scenario)


REFUSALS = (
    "missing",
    "unavailable",
    "redirect",
    "incomplete",
    "too_large",
    "other_id",
    "other_fingerprint",
    "changed_content",
    "no_community",
    "late",
)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("fault", REFUSALS)
def test_content_that_does_not_match_the_permit_never_becomes_the_live_revision(case, kind, fault):
    changes = {}
    if fault == "other_id":
        case.tested["id"], changes = "another-revision", {"id": case.tested["id"]}
    elif fault == "other_fingerprint":
        changes = {"fingerprint": "0" * 64}
    elif fault == "changed_content":
        case.tested["agents"][0]["prompt"] = "Changed after the fingerprint was signed"
    elif fault == "no_community":
        for community in case.tested["communities"]:
            community["enabled"] = False
        rehashed(case.tested)

    async def answer(request):
        if fault == "late":
            await asyncio.Event().wait()
        status = {"missing": 404, "unavailable": 503, "redirect": 307}.get(fault, 200)
        whole = httpx.Response(status, json=case.tested, headers={"location": "/elsewhere"})
        if fault == "incomplete":
            return httpx.Response(200, content=whole.content[:-20])
        if fault == "too_large":
            return httpx.Response(200, content=b" " * (512 * 1024) + whole.content)
        return whole

    case.answer = answer

    async def scenario():
        permit = case.named(1, kind, **changes)
        if fault == "late":
            case.clock.advance(9.8)
        with pytest.raises(AdmissionError) as refused:
            await case.runtime.start(permit, emit=case.emit)
        late = fault == "late"
        assert refused.value.code == (
            "test_runtime_unavailable" if late else "configuration_unavailable"
        )
        assert len(case.reads) == 1 and not case.sockets and not await case.slots()

    case.run(scenario)


def test_the_admission_refuses_a_named_revision_it_did_not_get(case):
    async def scenario():
        with pytest.raises(AdmissionError, match="configuration_unavailable"):
            await case.runtime.admission.reserve(case.named(1, "text"))
        other = case.runtime.cache.current
        with pytest.raises(AdmissionError, match="configuration_unavailable"):
            await case.runtime.admission.reserve(case.named(2, "text"), tested=other)
        with pytest.raises(AdmissionError, match="configuration_unavailable"):
            await case.runtime.admission.reserve(case.permit(3), tested=other)
        assert not await case.slots()

    case.run(scenario)


@pytest.mark.parametrize(
    ("mode", "settings", "voice"),
    [
        ("text", {}, None),
        ("speech", {"expectedLanguage": "German", "languageVoices": {"German": "nuri"}}, "nuri"),
        ("speech", {}, "marin"),
    ],
    ids=["text", "language-voice", "default-voice"],
)
def test_a_missing_general_voice_stops_no_conversation(case, mode, settings, voice):
    schema_two_one(case.live, voice="gone", **settings)
    if settings:
        case.live["schemaVersion"] = "2.6.0"
        rehashed(case.live)

    async def scenario():
        permit = case.permit(1, actor="manager-1", mode=mode)
        controller = await case.runtime.start(permit, emit=case.emit)
        assert controller.policy.slot.revision_id == case.live["id"]
        starts = [str(socket.start) for socket in case.sockets]
        assert len(starts) == (1 if voice else 0)
        assert all(voice in start and "gone" not in start for start in starts)
        assert await controller.close()

    case.run(scenario)


@pytest.mark.parametrize("kind", ["speech", "text"])
def test_a_tested_version_uses_its_own_names_and_style(case, kind):
    for document, style in ((case.live, "Live style."), (case.tested, "Tested style.")):
        names = [{"word": "Nuvia", "sayAs": style[:4]}]
        schema_two_one(document, speakingStyle=style, pronunciations=names)
        document["schemaVersion"] = "2.8.0"
        rehashed(document)

    async def scenario():
        permit = case.permit(1, actor="manager-1", mode=kind)
        controllers = [
            await case.runtime.start(permit, emit=case.emit),
            await case.runtime.start(case.named(2, kind), emit=case.emit),
        ]
        starts = [socket.start["session"]["instructions"] for socket in case.sockets]
        assert len(starts) == (2 if kind == "speech" else 0)
        for start, own, other in zip(starts, ("Live", "Test"), ("Test", "Live"), strict=False):
            assert f"Speak like this: {own}" in start and f'- "Nuvia": "{own}"' in start
            assert other not in start.partition("# Style of the brand")[2].partition("\n\nDele")[0]
        for controller in controllers:
            assert await controller.close()

    case.run(scenario)
