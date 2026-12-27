"""The judge vector: this app signs exactly the permit that the backend accepts for a judge."""

import runpy
from datetime import datetime
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from management_app.adapters.judge_client import JudgePermits

VECTOR = runpy.run_path(str(Path(__file__).parents[3] / "contracts" / "judge_vector.py"))["VECTOR"]


def test_the_signed_permit_equals_the_shared_example():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.fromisoformat(VECTOR["verified_at"])
    permits = JudgePermits(
        issuer=VECTOR["issuer"],
        audience=VECTOR["audience"],
        tenant_id=VECTOR["tenant_id"],
        key_id=VECTOR["key_id"],
        signing_key=private,
        utc_now=lambda: now,
    )
    body = VECTOR["body"].encode()
    token, another = (
        permits.sign(body, actor_id=VECTOR["actor_id"], conversation_id=VECTOR["conversation_id"])
        for _ in range(2)
    )
    assert jwt.get_unverified_header(token) == jwt.get_unverified_header(VECTOR["token"])
    claims, other, expected = (
        jwt.decode(found, options={"verify_signature": False})
        for found in (token, another, VECTOR["token"])
    )
    assert len(claims["jti"]) == len(expected["jti"]) and claims["jti"] != other["jti"]
    assert claims | {"jti": VECTOR["nonce"]} == expected
