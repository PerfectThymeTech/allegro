"""What the pages on the evaluation service share: who asks, and sending a change once."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app.models.evaluation import ITEM_LIMITS, EvaluationRefused
from management_app.reflex_security import DraftEventGuard
from management_app.services.evaluation import Actor, Change, EvaluationService, actor_for

PROBLEMS = {
    "too_short": "can't be empty.",
    "missing": "can't be empty.",
    "too_long": "is too long.",
    "out_of_range": "is out of range.",
}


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


def drafting(state: Any, session: Any, *, mutation: bool) -> tuple[Actor, str]:
    """The signed-in user with the digest that names their own draft. Only an editor has one."""
    actor, guard = actor_of(state, session, mutation=mutation), state.overview_services.guard
    if not actor.editor or not isinstance(guard, DraftEventGuard):
        return actor, ""
    return actor, guard.draft_scope(session.session_id, session.client_token).session_digest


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


def refusal(
    error: Exception,
    done: str,
    kind: Literal["caller", "judge"],
    fields: Mapping[str, str],
    special: Mapping[str, str],
) -> str:
    """Why a change wasn't stored. Names a field and its problem, never the typed text.

    `special` has the whole sentence for a problem that needs more than its field.
    """
    noun = {"caller": "simulated caller", "judge": "judge"}[kind]
    prefix, kept = f"Not {done}.", " Your text is still here." if done == "saved" else ""
    if isinstance(error, Unconfirmed):
        return (
            f"It couldn't be confirmed that this {noun} was {done}.{kept} "
            "Load the current version to see what is stored."
        )
    if isinstance(error, HTTPException) and error.status_code == 401:
        return f"{prefix} Your session has ended. Sign in again.{kept}"
    if isinstance(error, EvaluationRefused):
        if error.code == "invalid" and error.problems:
            path, problem = error.problems[0]
            if problem in special:
                return f"{prefix} {special[problem]}"
            field = next((fields[part] for part in path.split(".") if part in fields), "A value")
            if problem == "secret":
                return f"{prefix} {field}: this looks like a secret. Remove it."
            return f"{prefix} {field} {PROBLEMS.get(problem, 'is not valid.')}"
        known = {
            "forbidden": f"Only editors can change {noun}s.",
            "conflict": f"This {noun} changed in the meantime.{kept}",
            "archived": f"This {noun} was archived.{kept}",
            "not_found": f"This {noun} doesn't exist any more.{kept}",
            "limit_reached": f"There can be {ITEM_LIMITS[kind]} {noun}s. Archive one first.",
        }
        if error.code in known:
            return f"{prefix} {known[error.code]}"
    return f"{prefix} The {noun}s can't be reached right now. Try again."
