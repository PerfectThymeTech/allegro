"""The permit vector: the management signer and the backend verifier agree on one wire format.

The committed vector holds public keys and tokens only (the throwaway private keys were
discarded), so this test checks that a token the management signer signs now has the same header
and claim names as the vector, and that the vector decodes under the management permit model.
"""

import json
import runpy
from datetime import UTC, datetime
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from management_app.models.test_session import StartPermit
from management_app.security import TestPermitSigner

CONTRACT = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "permit_vector.py"))
VECTOR = CONTRACT["VECTOR"]
NOW = datetime(2026, 11, 5, 12, 0, 0, tzinfo=UTC)
PERMITS = runpy.run_path(str(Path(__file__).parents[3] / "contracts/recording_vectors.py"))[
    "PERMITS"
]


def test_the_vector_decodes_under_the_management_permit_model() -> None:
    for key_id, entry in VECTOR["keys"].items():
        header = jwt.get_unverified_header(entry["token"])
        assert header == {"alg": "RS256", "typ": "JWT", "kid": key_id}
        claims = jwt.decode(entry["token"], options={"verify_signature": False})
        permit = StartPermit.model_validate_json(json.dumps(claims))
        assert permit.issuer == VECTOR["issuer"] and permit.audience == VECTOR["audience"]


@pytest.mark.parametrize("claim", CONTRACT["REFUSED_VOICES"] + CONTRACT["REFUSED_LANGUAGES"])
def test_the_management_permit_model_refuses_the_same_voices_and_languages(claim: dict) -> None:
    token = VECTOR["keys"]["vector-key-new"]["token"]
    claims = jwt.decode(token, options={"verify_signature": False}) | claim
    with pytest.raises(ValueError):
        StartPermit.model_validate_json(json.dumps(claims))


@pytest.mark.parametrize(
    "extension",
    [
        *PERMITS.values(),
        *CONTRACT["ORIGINS"].values(),
        CONTRACT["VOICE"],
        CONTRACT["VOICE"] | PERMITS["test_lab"],
        CONTRACT["LANGUAGE"],
        PERMITS["simulated_caller"],
        PERMITS["quality_run"],
        CONTRACT["REVISION"],
        *CONTRACT["RUN_REVISIONS"],
        CONTRACT["ANSWERING_SIDE"],
        CONTRACT["CALLER_SIDE"],
    ],
)
def test_a_fresh_signature_has_the_vectors_header_and_claim_names(extension: dict) -> None:
    key_id = "vector-key-new"
    vector_token = VECTOR["keys"][key_id]["token"]
    vector_claims = jwt.decode(vector_token, options={"verify_signature": False})
    vector_claims.update(extension)
    permit = StartPermit.model_validate_json(json.dumps(vector_claims))
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signer = TestPermitSigner(
        issuer=VECTOR["issuer"],
        audience=VECTOR["audience"],
        key_id=key_id,
        signing_key=private,
        verification_keys={key_id: private.public_key()},
        utc_now=lambda: NOW,
        max_clock_skew_seconds=1,
    )
    token = signer.sign(permit)
    assert jwt.get_unverified_header(token) == jwt.get_unverified_header(vector_token)
    assert jwt.decode(token, options={"verify_signature": False}) == vector_claims
    if not extension:
        assert token.split(".")[1] == vector_token.split(".")[1], (
            "today's payload has the same bytes"
        )


@pytest.mark.parametrize(
    "change",
    CONTRACT["REFUSED_ORIGINS"] + CONTRACT["REFUSED_REVISIONS"] + CONTRACT["REFUSED_CALLERS"],
)
def test_signer_model_rejects_any_other_origin_or_revision(change):
    claims = jwt.decode(
        VECTOR["keys"]["vector-key-new"]["token"], options={"verify_signature": False}
    )
    with pytest.raises(ValueError):
        StartPermit.model_validate_json(json.dumps(claims | change))


@pytest.mark.parametrize(
    "change",
    [
        {"v": True},
        {"v": 2},
        {"requested": 1},
        {"requested": False},
        {"source": "customer"},
        {"source": "quality_run"},
        {"source": "quality_run", "run_id": "1" * 32},
        {"source": "simulated_caller", "runId": "invalid"},
        {"runId": None},
        {"runId": "1" * 32},
        {"ownerId": "starter-fixture"},
        {"source": "quality_run", "runId": "1" * 32},
        {"source": "quality_run", "ownerId": "starter-fixture"},
        {"source": "simulated_caller", "runId": "1" * 32, "ownerId": "not an ID"},
    ],
)
def test_signer_model_rejects_invalid_recording_requests(change):
    claims = jwt.decode(
        VECTOR["keys"]["vector-key-new"]["token"], options={"verify_signature": False}
    )
    claims.update(mode="speech", recording=PERMITS["test_lab"]["recording"] | change)
    with pytest.raises(ValueError):
        StartPermit.model_validate_json(json.dumps(claims))
    claims.update(mode="text", recording=PERMITS["test_lab"]["recording"])
    with pytest.raises(ValueError):
        StartPermit.model_validate_json(json.dumps(claims))
