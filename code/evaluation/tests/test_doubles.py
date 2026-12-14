"""Exercise failure boundaries relied on by the offline evaluation tests."""

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest

pytestmark = pytest.mark.quick


def test_clock_and_identity_are_local(clock, identity):
    start = clock.now()
    clock.advance(timedelta(days=89))
    assert clock.now() == start + timedelta(days=89)
    editor = replace(identity, subject="another-editor", roles=frozenset({"Configuration.Manager"}))
    assert not identity.roles
    assert identity.subject != editor.subject


def test_conditional_commit_is_atomic_even_when_response_is_lost(cosmos):
    async def exercise():
        head = {"version": 1}
        await cosmos.commit("org", {"head": (None, head)})
        head["version"] = 2
        original = await cosmos.read("org", "head")
        assert original["version"] == 1
        with pytest.raises(FileExistsError):
            await cosmos.commit("org", {"intent": (None, {}), "head": ('"stale"', head)})
        with pytest.raises(KeyError):
            await cosmos.read("org", "intent")
        cosmos.fail_next("after_commit", TimeoutError())
        with pytest.raises(TimeoutError):
            await cosmos.commit("org", {"head": (original["_etag"], head)})
        assert (await cosmos.read("org", "head"))["version"] == 2
        with pytest.raises(KeyError):
            await cosmos.read("other", "head")

    asyncio.run(exercise())


def test_private_blob_failure_and_verified_removal(blob):
    async def exercise():
        await blob.create("sample", b"synthetic")
        with pytest.raises(FileExistsError):
            await blob.create("sample", b"replacement")
        blob.fail_next("delete", TimeoutError())
        with pytest.raises(TimeoutError):
            await blob.delete("sample")
        assert await blob.read("sample") == b"synthetic"
        await blob.delete("sample")
        await blob.delete("sample")
        with pytest.raises(KeyError):
            await blob.read("sample")

    asyncio.run(exercise())


def test_model_and_audit_fail_independently(model, audit):
    async def exercise():
        model.side_effect = [TimeoutError(), {"summary": "synthetic"}]
        with pytest.raises(TimeoutError):
            await model("input")
        assert await model("input") == {"summary": "synthetic"}
        audit.fail_next("append", TimeoutError())
        event = {"action": "read"}
        with pytest.raises(TimeoutError):
            await audit.append("operation", event)
        assert not audit.events
        await audit.append("operation", event)
        with pytest.raises(FileExistsError):
            await audit.append("operation", event)
        assert audit.events == {"operation": event}

    asyncio.run(exercise())
