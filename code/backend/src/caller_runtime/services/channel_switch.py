"""Stores a copy of a call as a text conversation, so that it can go on by text (feature 121).

The call itself isn't changed: until the copy is confirmed, and after a failure, it goes on.
"""

import asyncio
import json
from collections.abc import Callable
from datetime import datetime

from caller_runtime.adapters.text_history_repository import (
    MAX_DOCUMENT_BYTES,
    TextHistoryRepository,
)
from caller_runtime.domain.conversation import utc
from caller_runtime.domain.text_history import TextConversation, new_conversation_id
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.conversation import ConversationExecutor

# For everything: the first write, each comparison and each further write.
SWITCH_SECONDS = 4.0


class SwitchFailed(Exception):
    """The call goes on. `may_be_kept` says whether a copy of its words may have been stored."""

    def __init__(self, *, may_be_kept: bool) -> None:
        super().__init__("switch_failed")
        self.may_be_kept = may_be_kept


class ChannelSwitch:
    def __init__(
        self, *, history: Callable[[], TextHistoryRepository], utc_now: Callable[[], datetime]
    ) -> None:
        self._history, self._utc_now = history, utc_now

    async def save(self, call: ConversationExecutor) -> str:
        """The id of the stored copy. Nothing new was said or done when this returns.

        Each try has its own id, and an unclear answer counts as failed: an older copy can
        never pass for the one of a later try.
        """
        deadline = asyncio.get_running_loop().time() + SWITCH_SECONDS
        slot, identifier, started = call.policy.slot, new_conversation_id(), utc(self._utc_now())
        stored = written = None
        tried = False
        try:
            async with asyncio.timeout_at(deadline):
                while True:
                    await call.words_arrived()
                    copy = call.spoken_copy()
                    if stored is not None and copy.same_as(written):
                        return identifier
                    agent_id, community_id, pending = copy.position
                    conversation = TextConversation(
                        id=identifier,
                        ownerKey=slot.actor_key,
                        historyVersion=2,
                        entries=copy.entries,
                        activeAgentId=agent_id,
                        activeCommunityId=community_id,
                        pendingDestination=pending,
                        createdAt=started,
                        updatedAt=max(started, utc(self._utc_now())),
                        continuedFrom=slot.session_id,
                        policyHash=slot.policy_hash,
                    )
                    document = conversation.model_dump(mode="json", by_alias=True)
                    if len(json.dumps(document, ensure_ascii=False).encode()) > MAX_DOCUMENT_BYTES:
                        raise ValueError("conversation_context_limit")
                    history = self._history()
                    tried = True
                    stored = (
                        await history.create(conversation, deadline=deadline)
                        if stored is None
                        else await history.replace(stored, conversation, deadline=deadline)
                    )
                    written = copy
        except AdmissionError, PermissionError, TimeoutError, ValueError:
            raise SwitchFailed(may_be_kept=tried) from None
