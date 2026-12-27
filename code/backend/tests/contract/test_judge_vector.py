"""The backend accepts the committed judge permit, once and only for its own request."""

import asyncio
import runpy
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from caller_runtime.adapters.identity import JudgePermitVerifier, TestPermitVerifier
from caller_runtime.domain.caller_turn import parse_turn
from caller_runtime.domain.conversation import owner_key

CONTRACTS = Path(__file__).parents[3] / "contracts"
SHARED = runpy.run_path(str(CONTRACTS / "judge_vector.py"))
VECTOR = SHARED["VECTOR"]
START = runpy.run_path(str(CONTRACTS / "permit_vector.py"))["VECTOR"]
NOW = datetime(2026, 11, 5, 12, tzinfo=UTC)
BODY = VECTOR["body"].encode()
CLAIMS = jwt.decode(VECTOR["token"], options={"verify_signature": False})


def judge_verifier(public=None, now=NOW, key_id=VECTOR["key_id"]):
    return JudgePermitVerifier(
        issuer=VECTOR["issuer"],
        audience=VECTOR["audience"] + "/judge",
        keys={key_id: public or VECTOR["public_key_pem"].encode()},
        utc_now=lambda: now,
        max_clock_skew_seconds=1,
    )


@pytest.fixture(scope="module")
def signer():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return public, lambda claims: jwt.encode(
        claims, key, algorithm="RS256", headers={"kid": VECTOR["key_id"]}
    )


def refused(verifier, token, body=BODY):
    with pytest.raises(PermissionError, match="invalid_test_permit"):
        verifier.verify(token, body)


def test_the_shared_permit_is_accepted_exactly_once():
    verifier = judge_verifier()
    permit = verifier.verify(VECTOR["token"], BODY)
    assert permit.conversation_id == VECTOR["conversation_id"]
    assert permit.actor_key == owner_key(VECTOR["tenant_id"], VECTOR["actor_id"])
    refused(verifier, VECTOR["token"])


def test_an_expired_permit_and_another_body_are_refused():
    refused(judge_verifier(now=NOW + timedelta(seconds=30)), VECTOR["token"])
    refused(judge_verifier(), VECTOR["token"], BODY + b" ")


@pytest.mark.parametrize(
    "change",
    [
        {"actorId": "00000000-0000-4000-8000-000000000001"},
        {"actorId": "evaluation-4"},
        {"exp": CLAIMS["iat"] + 31},
        {"aud": VECTOR["audience"]},
        {"mode": "text"},
        {"jti": None},
    ],
)
def test_a_person_a_long_permit_and_other_claims_are_refused(signer, change):
    public, sign = signer
    assert judge_verifier(public).verify(sign(CLAIMS), BODY)
    refused(judge_verifier(public), sign(CLAIMS | change))


def test_neither_kind_of_permit_passes_the_check_of_the_other(signer):
    name, start = next(iter(START["keys"].items()))
    refused(judge_verifier(start["public_key_pem"].encode(), key_id=name), start["token"])

    public, sign = signer
    start_check = TestPermitVerifier(
        issuer=VECTOR["issuer"],
        audience=VECTOR["audience"],
        keys={VECTOR["key_id"]: public},
        utc_now=lambda: NOW,
        max_clock_skew_seconds=1,
    )
    for claims in (CLAIMS, CLAIMS | {"aud": VECTOR["audience"]}):
        with pytest.raises(PermissionError, match="invalid_test_permit"):
            asyncio.run(start_check.verify(sign(claims)))
    # Also refused when only the audience differs, so the claims alone keep them apart.
    start_claims = jwt.decode(start["token"], options={"verify_signature": False})
    refused(judge_verifier(public), sign(start_claims | {"aud": VECTOR["audience"] + "/judge"}))


def test_the_shared_permit_of_a_caller_is_accepted_only_for_its_own_path():
    vector = SHARED["CALLER_VECTOR"]

    def verifier(kind):
        return JudgePermitVerifier(
            issuer=vector["issuer"],
            audience=f"{vector['audience']}/{kind}",
            keys={vector["key_id"]: vector["public_key_pem"].encode()},
            utc_now=lambda: NOW,
            max_clock_skew_seconds=1,
        )

    body = vector["body"].encode()
    refused(verifier("judge"), vector["token"], body)
    accepted = verifier("caller")
    assert accepted.verify(vector["token"], body).conversation_id == vector["conversation_id"]
    refused(accepted, vector["token"], body)
    assert parse_turn(body).transcript[0].speaker == "agent"
