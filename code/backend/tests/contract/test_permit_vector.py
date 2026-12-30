"""The backend verifies the committed permit vector with one to four keys (FR-051)."""

import asyncio
import json
import runpy
from datetime import UTC, datetime
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from caller_runtime.adapters.identity import TestPermitVerifier
from caller_runtime.domain.conversation import StartPermit

CONTRACT = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "permit_vector.py"))
VECTOR = CONTRACT["VECTOR"]
NOW = datetime(2026, 11, 5, 12, 0, 0, tzinfo=UTC)
OLD, NEW = "vector-key-old", "vector-key-new"
PERMITS = runpy.run_path(str(Path(__file__).parents[3] / "contracts/recording_vectors.py"))[
    "PERMITS"
]


@pytest.mark.parametrize("source", PERMITS)
def test_optional_recording_claim_roundtrips_without_changing_legacy_payload(source):
    claims = jwt.decode(VECTOR["keys"][NEW]["token"], options={"verify_signature": False})
    document = claims | PERMITS[source]
    permit = StartPermit.model_validate_json(json.dumps(document))
    assert permit.model_dump(mode="json", by_alias=True) == document
    if "recording" in document:
        assert permit.recording.source == source
    else:
        assert permit.recording is None


def verified(change: dict) -> StartPermit:
    claims = jwt.decode(VECTOR["keys"][NEW]["token"], options={"verify_signature": False})
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    token = jwt.encode(claims | change, key, algorithm="RS256", headers={"kid": NEW})
    return asyncio.run(verifier({NEW: public}).verify(token))


@pytest.mark.parametrize("origin", CONTRACT["ORIGINS"])
def test_a_text_permit_may_name_an_evaluation_run_as_its_origin(origin):
    assert verified(CONTRACT["ORIGINS"][origin]).origin == origin


@pytest.mark.parametrize("change", CONTRACT["REFUSED_ORIGINS"])
def test_any_other_origin_is_refused(change):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(change)


@pytest.mark.parametrize("side", ["ANSWERING_SIDE", "CALLER_SIDE"])
def test_the_two_sides_of_a_spoken_call_have_their_own_permits(side):
    permit = verified(CONTRACT[side]).model_dump(by_alias=True)
    assert {name: permit.get(name) for name in CONTRACT["CALLER_SIDE"]} == {
        "callerSha256": None
    } | CONTRACT[side]


@pytest.mark.parametrize("change", CONTRACT["REFUSED_CALLERS"])
def test_any_other_caller_claim_is_refused(change):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(change)


@pytest.mark.parametrize("recording", [PERMITS["simulated_caller"]["recording"], None, {"v": 9}])
def test_the_callers_side_of_a_call_never_records(recording):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(CONTRACT["CALLER_SIDE"] | {"recording": recording})


@pytest.mark.parametrize("source", ["simulated_caller", "quality_run"])
def test_the_answering_side_may_name_its_recording_and_the_starter(source):
    permit = verified(PERMITS[source]).model_dump(by_alias=True)
    assert {name: permit[name] for name in PERMITS[source]} == PERMITS[source]


def test_a_voice_permit_may_name_a_catalog_voice_and_a_recording():
    permit = verified(CONTRACT["VOICE"] | PERMITS["test_lab"])
    assert permit.voice == "quartz" and permit.recording.source == "test_lab"
    legacy = verified({"mode": "speech"})
    assert legacy.voice is None and "voice" not in legacy.model_dump(by_alias=True)


@pytest.mark.parametrize(
    "voice", [*CONTRACT["REFUSED_VOICES"], CONTRACT["VOICE"] | {"voice": "alloy"}]
)
def test_any_other_voice_is_refused(voice):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(voice)


def test_a_voice_permit_may_name_the_language_of_its_call():
    assert verified(CONTRACT["LANGUAGE"]).language == "German"
    legacy = verified({"mode": "speech"})
    assert legacy.language is None and "language" not in legacy.model_dump(by_alias=True)


@pytest.mark.parametrize("language", CONTRACT["REFUSED_LANGUAGES"])
def test_any_other_language_is_refused(language):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(language)


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_a_permit_may_name_the_revision_of_its_test(mode):
    permit = verified(CONTRACT["REVISION"] | {"mode": mode})
    assert permit.model_dump(by_alias=True)["revision"] == CONTRACT["REVISION"]["revision"]
    legacy = verified({"mode": mode})
    assert legacy.revision is None and "revision" not in legacy.model_dump(by_alias=True)


@pytest.mark.parametrize("change", CONTRACT["RUN_REVISIONS"])
def test_a_text_permit_of_a_run_may_name_its_frozen_copy(change):
    permit = verified(change).model_dump(by_alias=True)
    assert {name: permit[name] for name in change} == change


@pytest.mark.parametrize("change", CONTRACT["REFUSED_REVISIONS"])
def test_any_other_revision_claim_is_refused(change):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verified(change)


def public_pem() -> bytes:
    return (
        rsa.generate_private_key(public_exponent=65537, key_size=2048)
        .public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    )


def verifier(keys: dict[str, bytes]) -> TestPermitVerifier:
    return TestPermitVerifier(
        issuer=VECTOR["issuer"],
        audience=VECTOR["audience"],
        keys=keys,
        utc_now=lambda: NOW,
        max_clock_skew_seconds=1,
    )


def pem(name: str) -> bytes:
    return VECTOR["keys"][name]["public_key_pem"].encode()


@pytest.mark.parametrize("name", [OLD, NEW])
def test_each_vector_token_verifies_with_its_own_single_key(name: str) -> None:
    permit = asyncio.run(verifier({name: pem(name)}).verify(VECTOR["keys"][name]["token"]))
    assert permit.mode == "text" and permit.request_id == "vector-request-1"


def test_an_old_and_a_new_key_are_both_accepted_during_the_overlap() -> None:
    both = verifier({OLD: pem(OLD), NEW: pem(NEW)})
    for name in (OLD, NEW):
        assert asyncio.run(both.verify(VECTOR["keys"][name]["token"])).tenant_id.endswith("0002")


def test_up_to_four_keys_are_accepted_and_a_fifth_is_not() -> None:
    four = {OLD: pem(OLD), NEW: pem(NEW), "extra-1": public_pem(), "extra-2": public_pem()}
    assert asyncio.run(verifier(four).verify(VECTOR["keys"][NEW]["token"])).mode == "text"
    with pytest.raises(ValueError, match="invalid_test_permit_configuration"):
        verifier({**four, "extra-3": public_pem()})


def test_a_retired_key_no_longer_verifies_its_tokens() -> None:
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        asyncio.run(verifier({NEW: pem(NEW)}).verify(VECTOR["keys"][OLD]["token"]))


def test_a_key_id_bound_to_another_key_never_verifies() -> None:
    swapped = verifier({OLD: pem(NEW), NEW: pem(OLD)})
    for name in (OLD, NEW):
        with pytest.raises(PermissionError, match="invalid_test_permit"):
            asyncio.run(swapped.verify(VECTOR["keys"][name]["token"]))
