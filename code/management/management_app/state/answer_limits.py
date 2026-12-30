"""The limits for the time to the answer on Quality: everybody reads them, an editor sets them."""

import re
from asyncio import timeout
from typing import Any, Final, Literal

import reflex as rx
from fastapi import HTTPException

from management_app.models.answer_limits import GROUPS, AnswerLimits, LimitValues
from management_app.models.evaluation import EvaluationRefused
from management_app.state import evaluation_page
from management_app.state.answer_times import limits_rule, plain_seconds
from management_app.state.run_view import SECONDS

FIELDS: Final = tuple(name for group in GROUPS for name in group)
_NUMBER = re.compile(r"([0-9]{1,6})(?:[.,]([0-9]+))?")
_NO_NUMBER = "Enter a number, such as 4 or 2.5."
PROBLEMS: Final = {
    "missing": "Enter a limit.",
    "out_of_range": "Use 0.5 to 60 seconds with at most one decimal.",
    "too_low": "This can't be lower than the limit for half of the answers.",
}


def _milliseconds(text: str) -> int | str | None:
    """The entered seconds. The check of the limits refuses any other text and a missing value."""
    if not text.strip():
        return None
    found = _NUMBER.fullmatch(text.strip())
    if not found:
        return "invalid"
    decimals = found[2] or "0"
    # With more than one decimal it is out of range, also if the others are zeros.
    return int(found[1]) * 1000 + int(decimals) * 100 if len(decimals) == 1 else 0


def _same(limits: AnswerLimits, content: dict[str, Any]) -> bool:
    stored = limits.model_dump(by_alias=True, include=set(LimitValues.model_fields))
    return stored == content


class AnswerLimitsState(rx.State):
    status: Literal["reading", "ready", "failed", "missing"] = "reading"
    # What the current limits say. It is empty as long as they aren't known.
    rule: str = ""
    can_edit: bool = False
    editing: bool = False
    form: dict[str, str] = {}
    edits: dict[str, int] = {}
    blocks: bool = False
    problems: dict[str, str] = {}
    notice: str = ""
    saved: str = ""
    # Locks the form until the answer to a save is here.
    unclear: bool = False
    _limits: AnswerLimits | None = None
    _opened: int = 0
    # The version of the limits that the open form has shown; a save replaces only this one.
    _expected: int = 0

    @rx.event
    def load(self) -> Any:
        """Each visit reads the limits again and starts without an open form."""
        self._close()
        self.status, self.rule, self.saved, self._limits = "reading", "", "", None
        return type(self).read

    @rx.event(background=True)
    async def read(self) -> None:
        async with self:
            app = evaluation_page.app_state()
            service = evaluation_page.service_of(app)
            if service is None:
                self.status, self.can_edit = "missing", False
                return
            session, opened = self.router.session, self._opened
            known = self._version()
        limits, editor = None, False
        try:
            actor = evaluation_page.actor_of(app, session, mutation=False)
            editor = actor.editor
            async with timeout(SECONDS):
                limits = await service.limits(actor)
        except Exception:
            limits = None  # The page says that the limits can't be read; the times stay.
        async with self:
            if opened == self._opened:
                self.can_edit = editor
                # After a save that ended since then, a failed read hides nothing.
                if limits or known == self._version():
                    self._show(limits)

    def _version(self) -> int | None:
        return self._limits.version if self._limits else None

    def _show(self, limits: AnswerLimits | None) -> bool:
        """Show these limits, unless newer ones are here. The answers can come in any order."""
        shown = self._version()
        if limits and shown is not None:
            if limits.version < shown:
                return False
            if limits.version > shown:
                self.saved = ""
        self._limits, self.status = limits, "ready" if limits else "failed"
        self.rule = limits_rule(limits) if limits else ""
        return True

    def _close(self) -> None:
        self._opened += 1
        self.editing = self.unclear = False
        self.form, self.edits, self.problems, self.notice = {}, {}, {}, ""

    @rx.event
    def edit(self) -> None:
        if self._limits is None or not self.can_edit:
            return
        self._close()
        stored = self._limits.model_dump(by_alias=True)
        self.form = {name: plain_seconds(stored[name]).removesuffix(" s") for name in FIELDS}
        self.edits = dict.fromkeys(FIELDS, 0)
        self.blocks, self.saved, self.editing = self._limits.blocks, "", True
        self._expected = self._limits.version

    @rx.event
    def close(self) -> None:
        self._close()

    @rx.event
    def fill_in(self, field: str, value: str, edit_id: int = 0, reset_id: int = 0) -> None:
        if self.editing and not self.unclear and field in self.edits:
            self.form = self.form | {field: value}
            self.edits = self.edits | {field: edit_id}

    @rx.event
    def choose_blocks(self, blocks: bool) -> None:
        if self.editing and not self.unclear:
            self.blocks = blocks

    @rx.event(background=True)
    async def save(self) -> Any:
        async with self:
            if not self.editing or self.unclear or self._limits is None:
                return None
            self.problems, self.notice = {}, ""
            expected, opened = self._expected, self._opened
            try:
                actor, service = evaluation_page.editing(
                    evaluation_page.app_state(), self.router.session
                )
            except Exception as error:
                return self._refuse(error)
            values = {name: _milliseconds(self.form[name]) for name in FIELDS}
            content: dict[str, Any] = {name: ms for name, ms in values.items() if ms is not None}
            content["blocks"] = self.blocks
            self.unclear = True
        failed: Exception | None = None
        current: AnswerLimits | None = None
        pending = False
        try:
            async with timeout(SECONDS):
                change = await service.save_limits(actor, content, expected)
            current, pending = change.limits, change.audit_pending
        except Exception as error:
            failed = error
        lost = isinstance(failed, TimeoutError) or (
            isinstance(failed, EvaluationRefused) and failed.code in ("unavailable", "conflict")
        )
        if lost:
            # The limits can be stored all the same, also by an earlier try of this form.
            try:
                async with timeout(SECONDS):
                    current = await service.limits(actor)
            except Exception:
                current = None
            if current and current.version > expected and _same(current, content):
                failed = None
        async with self:
            newest = self._show(current) if current else False
            if failed is None and newest:
                self.saved = "Saved. The limits apply from the next run."
                if pending:
                    self.saved += " The record of this change is still pending."
            if opened != self._opened:
                return None
            if failed is None:
                return self._close()
            self.unclear = False
            if lost and current is None:
                self.notice = (
                    "It can't be confirmed that the limits were saved. Save again in a moment."
                )
            elif lost and current and current.version != expected:
                self._expected = self._limits.version
                self.notice = (
                    f"Not saved. Somebody else has changed the limits. Now they are: {self.rule} "
                    "Your values are still here. Save again to replace the others."
                )
            else:
                return self._refuse(failed)
            return None

    def _refuse(self, error: Exception) -> Any:
        """Say why nothing was saved, and move the focus to the first field with a problem."""
        code = error.code if isinstance(error, EvaluationRefused) else "unavailable"
        if isinstance(error, EvaluationRefused) and code == "invalid":
            for name, problem in error.problems:
                if name in FIELDS:
                    self.problems |= {name: PROBLEMS.get(problem, _NO_NUMBER)}
        if self.problems:
            first = next(name for name in FIELDS if name in self.problems)
            # The shared text field has no Reflex reference, so `rx.set_focus` can't find it.
            return rx.call_script(f"document.getElementById('answer-limits-{first}')?.focus()")
        if code == "forbidden":
            self.notice = "Not saved. Only editors can set limits."
        elif isinstance(error, HTTPException):
            self.notice = "Not saved. Your session has ended. Sign in again."
        elif code == "audit_pending":
            self.notice = (
                "Not saved. An earlier change to the limits is still being recorded. "
                "Try again in a moment."
            )
        else:
            self.notice = "Not saved. Try again."
        return None
