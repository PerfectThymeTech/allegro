"""What the pages on the evaluation service share: who asks, and sending a change once."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor, Change, EvaluationService, actor_for


def app_state() -> Any:
    api = RegistrationContext.ensure_context().app.api_transformer
    if not isinstance(api, FastAPI):
        raise RuntimeError("evaluation_unavailable")
    return api.state


def actor_of(state: Any, session: Any, *, mutation: bool) -> Actor:
    """The signed-in user, checked again on every event."""
    guard, test_role = state.overview_services.guard, state.overview_services.test_role
    headers = guard.request_headers(session.session_id, session.client_token, mutation=mutation)
    request = Request(
        {
            "type": "http",
            "headers": [
                (name.lower().encode("ascii"), value.encode("ascii"))
                for name, value in headers.items()
            ],
        }
    )
    identity = guard.identity
    principal = identity.browser_session(request, mutation=mutation).principal
    actor = actor_for(principal, identity.policy.manager_role, test_role)
    if not (actor.editor or (actor.tester and not mutation)):
        raise EvaluationRefused("forbidden")
    return actor


def service_of(state: Any) -> EvaluationService | None:
    return getattr(state, "evaluation", None)


def editing(state: Any, session: Any) -> tuple[Actor, EvaluationService]:
    actor, service = actor_of(state, session, mutation=True), service_of(state)
    if service is None:
        raise EvaluationRefused("unavailable")
    return actor, service


class Unconfirmed(Exception):
    """A change was sent, but nothing says whether it is stored."""


async def send(
    change: Awaitable[Change], stored: Callable[[], Awaitable[bool]], seconds: float
) -> bool:
    """Send a change once and say whether its record is pending.

    Without a clear answer the change can be stored all the same, so `stored` looks it up. A
    conflict can be the page's own earlier change.
    """
    refused = None
    try:
        async with asyncio.timeout(seconds):
            return (await change).audit_pending
    except TimeoutError:
        pass
    except EvaluationRefused as error:
        if error.code not in ("unavailable", "conflict"):
            raise
        refused = error if error.code == "conflict" else None
    try:
        async with asyncio.timeout(seconds):
            if await stored():
                return True
    except Exception as error:
        raise Unconfirmed from error
    raise refused or Unconfirmed


def is_outdated(error: Exception) -> bool:
    return isinstance(error, Unconfirmed) or (
        isinstance(error, EvaluationRefused) and error.code in {"conflict", "archived", "not_found"}
    )
