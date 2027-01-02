"""The release card on Releases: check the user's own draft, then update or publish it.

The check is only a preview. The server checks role, draft version, live version and content
again when it publishes, and an answer that never came is read, not sent again.
"""

import json
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlencode

import httpx
import reflex as rx
from fastapi import HTTPException

from management_app.api.configuration import CONFIRMATION_HEADER
from management_app.models.capabilities import shown
from management_app.models.configuration import NOTE_LIMIT
from management_app.services.configuration_publication import plain_note
from management_app.services.issue_wording import item_names, sentences
from management_app.services.release_approval import described
from management_app.services.revision_changes import _label
from management_app.state.draft_review import ENDED, STATUS, DraftReviewState
from management_app.state.drafts import DraftState
from management_app.state.editor_draft import Document
from management_app.state.releases import ReleasesState
from management_app.state.run_view import STOPS
from management_app.state.settings import TEXT_FIELDS

RESULT = "release-result"
ROUTED = "Every community has a routing description"
REVIEWED = "Only reviewed tools are used"
REACHED = "Every community can be reached"
UNREVIEWED = {"unreviewed_action", "reviewed_actions", "capability_review", "approved_destination"}
# In this environment nobody asks for a result, or the draft wasn't checked.
NO_QUALITY = {"state": "", "label": "", "share": "", "text": "", "reason": "", "warning": ""}
QUALITY_LABELS = {
    "passed": "Passed",
    "failed": "Failed",
    "outdated": "Out of date",
    "none": "Not run",
    "going_on": "Run goes on",
    "scoring": "Scoring goes on",
    "no_verdict": "No verdict",
}
# What stands in the way of publishing, at the button or as a warning.
QUALITY_REASONS = {
    "failed": "The draft fails the gate.",
    "outdated": "The draft has changed since its run.",
    "none": "The draft is not run.",
    "going_on": "The run isn't finished.",
    "scoring": "The run isn't finished.",
    "no_verdict": "The run has no verdict.",
    "damaged": "The result can't be read. Run all again.",
}
UNCHECKED = "Limits for the time to the answer weren't checked."
# After one of these, the validator didn't look at the rest.
STOPPED = {"schema", "document_depth"}
LABELS = {field: label for field, _section, label in TEXT_FIELDS}
CHANGED = "Your draft changed, or this page was open for too long. It was loaded again."
RELOAD = "Reload the page to see what is live."
REFUSED = (
    "Access was refused, so the result can't be shown. "
    "A colleague with access can see on Releases what is live."
)


class Refused(Exception):
    """The user isn't signed in as an editor any more, perhaps only since the write."""


def counted(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _value(value: Any) -> str:
    if value is None:
        return "Removed"
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _conflict(key: str, pair: Document, changes: list[Document]) -> dict[str, str]:
    """The item and the field in words; the key itself has internal names."""
    for change in changes:
        if key == change["key"] or key.startswith(change["key"] + "/"):
            field = key.removeprefix(change["key"]).strip("/")
            label = f"{change['kind']}: {change['title']}"
            break
    else:
        label, _, rest = key.partition(":")
        field = rest.rpartition("/")[2] if "/" in rest else ""
    if field:
        label += f" · {_label(field).lower()}"
    if key.startswith("Tool:"):
        pair = {side: shown(_value(value)) for side, value in pair.items()}
    return {
        "key": key,
        "label": label,
        "mine": _value(pair["mine"]),
        "live": _value(pair["live"]),
        "choice": "",
    }


def _quality(body: Document) -> dict[str, str]:
    """The result of the Quality page in words; `reason` only where it prevents the publish."""
    found = body.get("quality")
    if found is None:
        return NO_QUALITY
    state, text = found["state"], ""
    if state != "passed":
        text = QUALITY_REASONS.get(state, "The result can't be read. Try again.")
    return {
        "state": state,
        "label": QUALITY_LABELS.get(state, "Unknown"),
        "share": f"{found['passed']} of {counted(found['total'], 'conversation')}"
        if "total" in found
        else "",
        "text": UNCHECKED
        if found.get("limitsUnchecked")
        else STOPS.get(found.get("reason", ""), ""),
        "reason": text if found["required"] else "",
        "warning": "" if found["required"] else text,
    }


def _warnings(body: Document, names: dict[str, str]) -> list[str]:
    warnings = []
    for community in body["unreachable"]:
        name = names.get(f"communities:{community}")
        item = f'Community "{name}"' if name else "A community"
        warnings.append(f"{item} can't be reached. Add a handover from one that callers reach.")
    for change in body["changes"]:
        if change["key"] in body["overlaps"]:
            name = names.get(change["key"].partition(":")[2], change["title"])
            item = f'{change["kind"]} "{name}"' if name else f"{change['kind']} without a name"
            warnings.append(f"{item}: a colleague's draft changes it too. Talk to each other.")
    if body["overlapUnavailable"]:
        warnings.append("Couldn't check whether another draft changes the same items.")
    if warning := _quality(body)["warning"]:
        warnings.append(warning)
    return warnings


def _passed(body: Document) -> list[str]:
    rules = {issue["rule_id"] for issue in body["blockers"]}
    if rules & STOPPED:
        return []
    holds = (
        (ROUTED, "community_description_required" not in rules),
        (REVIEWED, not rules & UNREVIEWED),
        (REACHED, not body["unreachable"]),
    )
    return [name for name, held in holds if held]


def check_result(body: Document) -> str:
    """The result of the check in a few words, for this page and for the Overview."""
    if body["updateRequired"]:
        return "Update your draft first"
    if problems := sentences(body["blockers"], body["graph"]):
        return counted(len(problems), "problem")
    if warnings := _warnings(body, item_names(body["graph"], body["blockers"])):
        return counted(len(warnings), "warning")
    return "Passed"


class ReleaseCardState(rx.State):
    checking: bool = False
    busy: bool = False
    # The number that the draft gets when it's published, for example R14.
    revision: str = ""
    result: str = ""
    problems: list[str] = []
    warnings: list[str] = []
    passed: list[str] = []
    confirmations: str = ""
    confirmed: bool = False
    outdated: bool = False
    conflicts: list[dict[str, str]] = []
    unsaved: bool = False
    error: str = ""
    # Why the last action did nothing, or that its result isn't known.
    refusal: str = ""
    status: str = ""
    # Only on this page, for one draft: it is sent with the publish and never saved before.
    note: str = ""
    note_edit: int = 0
    note_reset: int = 0
    _note_draft: str = ""
    # What the next command needs. Only the server sees it.
    _versions: Document = {}
    _graph: Document = {}

    # The state of the approval as the check read it.
    approval: str = ""
    # What the Quality page says about exactly this draft.
    quality: dict[str, str] = NO_QUALITY

    @rx.var
    def unready(self) -> str:
        """The first reason why the draft can't be published and no review requested."""
        if self.checking:
            return "Your draft is being checked."
        if self.unsaved:
            return "You have unsaved edits. Save or reload them, then check again."
        if self.outdated:
            return "Update your draft first."
        if not self.result:
            return "Your draft isn't checked yet. Check it first."
        if self.problems:
            return "Fix the problems first."
        return ""

    @rx.var
    def request_reason(self) -> str:
        """The first reason why no review can be requested now."""
        if self.unready:
            return self.unready
        if self.approval == "requested":
            return "A review is already requested."
        return "This draft is already approved." if self.approval == "approved" else ""

    @rx.var
    def reason(self) -> str:
        """The first reason why the draft can't be published now."""
        if self.unready:
            return self.unready
        if self.approval not in ("", "free", "approved"):
            return "An approval is needed first."
        if self.quality["reason"]:
            return self.quality["reason"]
        if self.confirmations and not self.confirmed:
            return "Confirm the changed instructions or rules first."
        if self.note_long:
            return "Shorten the release note first."
        return ""

    @rx.var
    def note_count(self) -> str:
        return f"{len(plain_note(self.note)):,} of {NOTE_LIMIT:,} characters"

    @rx.var
    def note_long(self) -> bool:
        return len(plain_note(self.note)) > NOTE_LIMIT

    @rx.var
    def update_reason(self) -> str:
        if self.checking:
            return "Your draft is being checked."
        if any(not row["choice"] for row in self.conflicts):
            return "Choose mine or live for each item first."
        return ""

    def _reset(self) -> None:
        self.result = self.confirmations = self.error = self.approval = self.revision = ""
        self.quality = NO_QUALITY
        self.problems, self.warnings, self.passed, self.conflicts = [], [], [], []
        self.confirmed = self.outdated = self.unsaved = False
        self._versions, self._graph = {}, {}

    def _drop_note(self) -> None:
        self.note, self.note_edit, self._note_draft = "", 0, ""
        self.note_reset += 1

    @rx.event
    def write_note(self, text: str, edit_id: int, reset_id: int) -> None:
        if reset_id == self.note_reset:
            self.note, self.note_edit = text, edit_id

    async def _check(self, review: DraftReviewState, *, again: bool = False) -> bool:
        """Check the draft that the page shows. True if it changed and the page loaded it again."""
        self._reset()
        draft_id = review.selected
        if not (draft_id and review.own and review.live):
            return again
        if draft_id != self._note_draft:
            self._drop_note()
            self._note_draft = draft_id
            # The note of an imported file is only a suggestion, once.
            self.note = review._saved.get("note") or ""
        if await review._unsaved():
            self.unsaved = True
            return again
        try:
            shown = urlencode({"draftId": draft_id, "version": review._view["version"]})
            body = await review._get(f"/draft/v1/review?{shown}")
            if review.selected != draft_id:
                return False
            (await self.get_state(DraftState))._summary(body)
            if body["changes"]:
                self._show(body)
                review.approval = described(body.get("approval"))
                self.approval = review.approval["state"]
            else:
                self.error = "This draft has no saved changes"
        except Exception as error:
            if review.selected != draft_id:
                return False
            refused = isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 409
            if refused and not again:
                await review._read_rows()
                await review._read()
                return review.selected == draft_id and await self._check(review, again=True)
            self._reset()
            self.error = "The check isn't available"
            return False
        return again

    def _show(self, body: Document) -> None:
        self.revision = f"R{body['nextRevision']}"
        self.quality = _quality(body)
        self.outdated = body["updateRequired"]
        self.warnings = _warnings(body, item_names(body["graph"], body["blockers"]))
        if self.outdated:
            self.conflicts = [
                _conflict(key, pair, body["changes"]) for key, pair in body["conflicts"].items()
            ]
        else:
            self.problems = sentences(body["blockers"], body["graph"])
            self.passed = _passed(body)
            self.confirmations = ", ".join(
                LABELS.get(name, _label(name)) for name in body["confirmations"]
            )
            self.result = check_result(body)
        self._graph = body["graph"]
        self._versions = {key: body[key] for key in ("version", "operation", "liveEtag")}

    @rx.event
    async def check(self) -> AsyncIterator[Any]:
        """Check the selected draft again. This clears an earlier confirmation."""
        self.refusal = self.status = ""
        self._reset()
        self.checking = True
        yield
        review = await self.get_state(DraftReviewState)
        changed = await self._check(review)
        self.checking = False
        if changed and review.live:
            self.refusal = CHANGED
        elif changed:
            yield DraftState.refresh
            # The card with the button that started this is gone.
            yield rx.set_focus(STATUS)

    @rx.event
    def choose(self, key: str, choice: str) -> None:
        if self._versions and self.outdated and not self.busy and choice in ("mine", "live"):
            self.conflicts = [
                row | {"choice": choice} if row["key"] == key else row for row in self.conflicts
            ]

    @rx.event
    def confirm(self, checked: bool) -> None:
        if self._versions and self.confirmations and not self.busy:
            self.confirmed = checked is True

    async def _send(self, command: Document, *, etag: str | None = None) -> httpx.Response:
        """Send one command once. `Refused` and any other error don't say if it was written."""
        drafts = await self.get_state(DraftState)
        services = await drafts._services()
        session = self.router.session
        try:
            response = await services.request(
                session.session_id,
                session.client_token,
                "PUT",
                path="/draft/v1",
                graph=self._versions | command,
                etag=etag,
                headers={CONFIRMATION_HEADER: "confirmed"} if self.confirmed else {},
            )
            drafts._current(services)
        except (HTTPException, PermissionError) as error:
            raise Refused from error
        if response.status_code in (401, 403):
            raise Refused
        return response

    @rx.event
    async def publish(self) -> AsyncIterator[Any]:
        review = await self.get_state(DraftReviewState)
        if self.busy or not self._versions or self.reason or not (review.own and review.live):
            return
        if review.selected != self._note_draft:
            # The check of the draft that was just opened hasn't started yet.
            return
        self.busy, self.refusal, self.status = True, "", ""
        yield
        command: Document = {"action": "publish", "draftId": review.selected}
        if note := plain_note(self.note):
            command["note"] = note
        try:
            response = await self._send(command, etag=self._versions["liveEtag"])
            code = response.status_code
            body = response.json() if code in (200, 413, 422) else {}
            number = body["publishedRevision"] if code == 200 else 0
        except Refused:
            self._refuse()
            return
        except Exception:
            code, body = 0, {}
        if code == 200:
            pending = response.headers.get("X-Audit-Status") == "pending"
            async for event in self._published(review, number, pending=pending):
                yield event
            return
        if code == 409:
            message = "Your draft or live changed. Nothing was published. Look at the new check."
        elif code in (413, 422):
            message = self._why("Nothing was published.", body)
            errors = body.get("errors", [])
            if errors and all(error["path"] == "releaseNote" for error in errors):
                # Only the note is wrong, so the check and the confirmation still hold.
                self.refusal, self.busy = message, False
                return
        else:
            message = ""
        async for event in self._again(review, message, "published"):
            yield event

    @rx.event
    async def update_draft(self) -> AsyncIterator[Any]:
        """Bring the draft up to live, with the user's choice for each conflict."""
        review = await self.get_state(DraftReviewState)
        if (
            self.busy
            or not self._versions
            or not self.outdated
            or self.update_reason
            or not (review.own and review.live)
        ):
            return
        self.busy, self.refusal, self.status = True, "", ""
        yield
        choices = {row["key"]: row["choice"] for row in self.conflicts}
        try:
            response = await self._send({"action": "update", "choices": choices})
            code = response.status_code
            body = response.json() if code in (413, 422) else {}
        except Refused:
            self._refuse()
            return
        except Exception:
            code, body = 0, {}
        if code == 200:
            await review._read_rows()
            await review._read()
            await self._check(review)
            self.status, self.busy = "Draft updated.", False
            yield DraftState.refresh
            # The button that started this is gone.
            yield rx.set_focus(RESULT if review.live else STATUS)
            return
        if code == 409:
            message = "Your draft or live changed. Nothing was updated. Look at the new check."
        elif code in (413, 422):
            # The older graph doesn't fit the refused one, so only the server knows the names.
            message = " ".join(["Nothing was updated.", *sentences(body.get("errors", []))])
        else:
            message = ""
        async for event in self._again(review, message, "updated"):
            yield event

    def _refuse(self) -> None:
        self._reset()
        self.refusal, self.busy = REFUSED, False

    def _why(self, outcome: str, body: Document) -> str:
        return " ".join([outcome, *sentences(body.get("errors", []), self._graph)])

    async def _published(
        self, review: DraftReviewState, number: int, *, pending: bool
    ) -> AsyncIterator[Any]:
        self._reset()
        self._drop_note()
        drafts = await self.get_state(DraftState)
        drafts.markers, drafts.revision, drafts.notice = [], "", ""
        await review._read_rows()
        listed = await review._read_revisions()
        releases = await self.get_state(ReleasesState)
        rows = releases.revisions if listed else []
        row = next((row for row in rows if row["number"] == number), None)
        outcome = f"Published R{number}. "
        if row is None:
            outcome += RELOAD
        elif number == rows[0]["number"]:
            outcome += "New conversations use it. Running ones keep the previous one."
        else:
            outcome += f"R{rows[0]['number']} is live now."
        if pending:
            outcome += " The audit entry is still pending."
        if row is not None:
            await review._select("", own=False)
            review.published, review.outcome = row["id"], outcome
            yield releases.select(row["id"])
        else:
            review._clear()
            review.ended, review.status = ENDED["published"], outcome
        self.busy = False
        # The button that started this is gone.
        yield rx.set_focus(STATUS)

    async def _again(self, review: DraftReviewState, message: str, verb: str) -> AsyncIterator[Any]:
        """Show what the server has now. Without a message the result isn't known."""
        await review._read_rows()
        await review._read()
        listed = await review._read_revisions()
        await self._check(review)
        if review.ended:
            live = (await self.get_state(ReleasesState)).revisions[0]["number"] if listed else 0
            review.status = f"R{live} is live now." if live else RELOAD
            if review.ended == ENDED["published"]:
                review.status = f"Its revision number couldn't be read. {review.status}"
        elif not review.live:
            message = message or f"It isn't known whether your draft was {verb}."
            review.status = f"{message} Reload the page before you try again."
        elif not message:
            message = (
                f"It isn't known whether your draft was {verb}. {review.live} is live and your "
                "draft is still open. Nothing is sent again by itself."
            )
        self.refusal, self.busy = message, False
        yield DraftState.refresh
        if not review.live:
            yield rx.set_focus(STATUS)
