"""The shared examples: this app signs exactly the permits that the backend accepts."""

import runpy
from datetime import datetime
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from management_app.adapters.judge_client import JudgePermits

EXAMPLES = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "judge_vector.py"))


@pytest.mark.parametrize(
    ("purpose", "vector"),
    [("judge", EXAMPLES["VECTOR"]), ("caller", EXAMPLES["CALLER_VECTOR"])],
    ids=["judge", "caller"],
)
def test_the_signed_permit_equals_the_shared_example(purpose, vector):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.fromisoformat(vector["verified_at"])
    permits = JudgePermits(
        issuer=vector["issuer"],
        audience=vector["audience"],
        tenant_id=vector["tenant_id"],
        key_id=vector["key_id"],
        signing_key=private,
        utc_now=lambda: now,
    )
    body = vector["body"].encode()
    token, another = (
        permits.sign(
            body,
            actor_id=vector["actor_id"],
            conversation_id=vector["conversation_id"],
            purpose=purpose,
        )
        for _ in range(2)
    )
    assert jwt.get_unverified_header(token) == jwt.get_unverified_header(vector["token"])
    claims, other, expected = (
        jwt.decode(found, options={"verify_signature": False})
        for found in (token, another, vector["token"])
    )
    assert len(claims["jti"]) == len(expected["jti"]) and claims["jti"] != other["jti"]
    assert claims | {"jti": vector["nonce"]} == expected
