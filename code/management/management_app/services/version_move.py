"""What the workflow that moves a version may do here: export, check and publish one.

Every step is the console's own, with the access of the workflow in place of a session.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, cast

from management_app.adapters.configuration_repository import DraftConflict
from management_app.security import MoveAccess, Principal
from management_app.services import default_prompts
from management_app.services.drafts import DraftService

if TYPE_CHECKING:
    from management_app.adapters.configuration_repository import Document

QUALITY = "This environment requires a passed quality check"
SECOND_PERSON = "This environment requires the approval of a second person"
IN_THE_CONSOLE = ". An editor has to publish the version in the console."
CONFIRMED = {f"Channel:conversationSettings:{key}" for key in default_prompts.CONFIRMED_SETTINGS}


@dataclass(frozen=True, slots=True)
class VersionMove:
    drafts: DraftService
    repository: str

    def _acting(self, principal: Principal, run: str) -> tuple[DraftService, MoveAccess]:
        access = MoveAccess(self.drafts.access.environment_ref, principal)
        # The steps used here need only `recheck`, which both kinds of access have.
        address = f"https://github.com/{self.repository}/actions/runs/{run}"
        return replace(self.drafts, access=cast(Any, access), run=address), access

    async def export(self, principal: Principal, run: str, number: int | None) -> Document:
        drafts, access = self._acting(principal, run)
        writer = drafts.repository.writer
        if number is None:
            revision, _ = await writer.read_active()
        else:
            rows = await writer.list_revisions(before=number + 1, limit=1)
            if not rows or rows[0]["revisionNumber"] != number:
                raise ValueError("unknown_revision")
            revision = rows[0]
        exported = await drafts.export(access.scope, revision["id"], f"run-{run}")
        return {"number": revision["revisionNumber"], "file": exported["file"]}

    async def check(self, principal: Principal, run: str, file: str) -> Document:
        return (await self._checked(*self._acting(principal, run), run, file))[1]

    async def publish(
        self, principal: Principal, run: str, file: str, *, result: str | None, etag: str | None
    ) -> Document:
        """Publish what a person saw in the check. Anything else since then is a conflict."""
        drafts, access = self._acting(principal, run)
        shown, answer = await self._checked(drafts, access, run, file)
        if (result, etag) != (answer["result"], answer["liveEtag"]):
            raise DraftConflict
        if answer["stops"] or answer["needs"]:
            raise ValueError("not_publishable")
        command = {key: shown[key] for key in ("version", "operation", "liveEtag")}
        # A draft that a failed publish of this access left behind is replaced.
        imported = {"file": file, "result": shown["result"], "replace": shown["draft"]}
        draft, _ = await drafts.import_file(access.scope, command | imported)
        command = {key: draft[key] for key in command} | {"action": "publish"}
        # Publishing takes the version of a reviewed draft, here of exactly the imported one.
        view = await drafts.repository.load(access.scope)
        if view.origin is None or view.origin.run != drafts.run:
            # Another run has replaced it in this moment.
            raise DraftConflict
        drafts.repository.check_version(view, draft["version"])
        command["version"] = drafts.repository.review_version(view, int(drafts.repository.clock()))
        command["draftId"] = view.draft_id
        if draft["note"]:
            command["note"] = draft["note"]
        # The approval in GitHub stands for the confirmation that an editor gives on the page.
        await drafts.publish(access.scope, command, if_match=answer["liveEtag"], confirmed=True)
        return answer

    async def _checked(
        self, drafts: DraftService, access: MoveAccess, run: str, file: str
    ) -> tuple[Document, Document]:
        live, etag = await drafts.repository.writer.read_active()
        shown, _ = await drafts.import_file(access.scope, {"file": file})
        if shown["liveEtag"] != etag:
            raise DraftConflict
        await drafts.record(access.scope, live["id"], f"run-{run}", checked=True)
        quality = drafts.quality is not None and drafts.quality.required
        needs = ((QUALITY, quality), (SECOND_PERSON, drafts.approval.required))
        return shown, {
            "number": shown["revisionNumber"],
            "live": live["revisionNumber"],
            "result": shown["result"],
            "liveEtag": etag,
            # The lines of a change are texts of the version and never leave the console here.
            "changes": [
                {key: change[key] for key in ("kind", "title", "summary")}
                for change in shown["changes"]
            ],
            "platformRules": any(change["key"] in CONFIRMED for change in shown["changes"]),
            "environmentValues": shown["environmentValues"],
            "stops": shown["missing"] + shown["blockers"],
            "needs": [text + IN_THE_CONSOLE for text, required in needs if required],
        }
