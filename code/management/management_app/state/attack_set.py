"""The button that adds the attack set, shared by Datasets and Simulated callers."""

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

import reflex as rx
from fastapi import HTTPException

from management_app.models.evaluation import ITEM_LIMITS, Kind
from management_app.services.attack_set import add_attack_set
from management_app.state.evaluation_page import app_state, editing
from management_app.state.judges import _model_name

NO_MODEL = "The name of the text model can't be read right now. Try again."
NOUNS: dict[Kind, str] = {"judge": "judges", "dataset": "datasets", "caller": "simulated callers"}


def _reason(error: Exception, kind: Kind) -> str:
    """Why an entry is missing, without its text."""
    if isinstance(error, HTTPException) and error.status_code == 401:
        return "Your session has ended. Sign in again."
    code = getattr(error, "code", "")
    if code == "forbidden":
        return "Only editors can add it."
    if code == "limit_reached":
        return f"There can be {ITEM_LIMITS[kind]} {NOUNS[kind]}. Archive one first."
    if code == "invalid" and kind == "caller":
        return "Its judge was archived or changed, so its simulated callers can't be added."
    return "The storage can't be reached right now. Try again."


class AttackSet(rx.State, mixin=True):
    attacks_adding: bool = False
    # Why the set isn't complete, until the next try or a reload.
    attacks_trouble: str = ""

    if TYPE_CHECKING:

        async def _show_attacks(self, message: str, audit_pending: bool, added: bool) -> Any: ...

    @rx.event
    async def add_attacks(self) -> AsyncIterator[Any]:
        """Add what is missing of the set and show it on the page."""
        if self.attacks_adding:
            return
        self.attacks_adding, self.attacks_trouble = True, ""
        yield
        try:
            state = app_state()
            actor, service = editing(state, self.router.session)
            model = await _model_name(state, self.router.session)
            if not model:
                self.attacks_trouble = f"The attack set wasn't added. {NO_MODEL}"
                return
            added = await add_attack_set(service, actor, model)
            if added.error:
                missing = "wasn't added" if added.kind == "judge" else "isn't complete"
                reason = _reason(added.error, added.kind)
                self.attacks_trouble = f"The attack set {missing}. {reason}"
            entries = "1 entry" if added.count == 1 else f"{added.count} entries"
            message = f"{entries} of the attack set added."
            if not added.count:
                message = "The attack set is already here. Nothing was added."
            if added.count or not added.error:
                yield await self._show_attacks(message, added.audit_pending, added.count > 0)
        except Exception as error:
            self.attacks_trouble = f"The attack set wasn't added. {_reason(error, 'judge')}"
        finally:
            self.attacks_adding = False
