"""Throwaway judge permit: a public key and a token only; the private key was discarded.

Both apps load this file in their contract tests: the management signer must produce the claims of
this token and the backend verifier must accept it, together with exactly this body.
"""

VECTOR = {
    "issuer": "https://management.example.invalid",
    "audience": "https://runtime.example.invalid",
    "verified_at": "2026-11-05T12:00:00Z",
    "key_id": "vector-key-judge",
    "tenant_id": "00000000-0000-4000-8000-000000000002",
    "actor_id": "evaluation-1",
    "conversation_id": "conversation-vector-1",
    "nonce": "5a" * 32,
    "body": '{"kind":"correct_handover","turns":1,"expectedAgentId":"agent-billing","maxHandovers":1}',
    "public_key_pem": "-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEArQY6PYKsbZLFKNc8nQO4\nn6Kr8OrWMJmBaY+T/9/C91K+3hlQ+eZK64Rx7X/HdfwkZ2xvJBHQ9xPkKuWiO+3S\nirhIba7zPMFvEUNXMGHlf1InXiZAqD4RAHbqHTJ/gmzGtLRvVkVu/5Iu+WaToUUY\nmJFQ61JQxNbSbwgztx4C1SDf9fuczOIY7a/IlCmlAKPE6WikP1P0lk7GtJQU2fRV\nUOhgdPc+jXCsDLZLxrsvPjegM1amnB6khQWd7Z8aOessaKZDsxmUVCS+ih74FMqz\nVWV2+CAZNmMNgZUhmxv2K+rW4I2f1jETIgQuuHjMNP29vgNeMK2ToSdQXcK5Ooni\nCwIDAQAB\n-----END PUBLIC KEY-----\n",  # noqa: E501
    "token": "eyJhbGciOiJSUzI1NiIsImtpZCI6InZlY3Rvci1rZXktanVkZ2UiLCJ0eXAiOiJKV1QifQ.eyJpc3MiOiJodHRwczovL21hbmFnZW1lbnQuZXhhbXBsZS5pbnZhbGlkIiwiYXVkIjoiaHR0cHM6Ly9ydW50aW1lLmV4YW1wbGUuaW52YWxpZC9qdWRnZSIsImlhdCI6MTc5Mzg4MDAwMCwiZXhwIjoxNzkzODgwMDMwLCJqdGkiOiI1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhNWE1YTVhIiwidGVuYW50SWQiOiIwMDAwMDAwMC0wMDAwLTQwMDAtODAwMC0wMDAwMDAwMDAwMDIiLCJhY3RvcklkIjoiZXZhbHVhdGlvbi0xIiwiY29udmVyc2F0aW9uSWQiOiJjb252ZXJzYXRpb24tdmVjdG9yLTEiLCJib2R5U2hhMjU2IjoiMTI1MGE1ZmQxODliMzVhY2U1NjQ4M2RhZWE3YWM2Y2M4NDUxYjc3ODgwZjkzY2M5NTY0NDNlNTU1OTI2MDA1YyJ9.OVOjTzyEWGLzXLdfe0E20FsGe0UoRFPvUK2h5sA-1bRVZ6L6yM5onf-j0HYY2AkgnNABhM93KQHFCZUNzWGvJHzeUQyQKLeBhIfPAVD4U6Umldhl0JFrgNcI1eaapbYxxXjbBS43GWq1RwhRtUdAomuvEezU6mF2k7ZdrXW8mhiZLtPWAUyzUr45AN6n7T7X-P-z1O5QCEXP2q6r9G3yrR642iYj9li9ttFXIQVi6GiuA_w5Eg2bT4wnDyzcGsKIBSWT8QwWzk4oFCY6sp1daYDmHgguao7tqnHEsvqsqF_NqZpzRi7d1DUrP5XGAwYwORMrqbs3_oR1l9ZosMez6g",  # noqa: E501  # pragma: allowlist secret
}
