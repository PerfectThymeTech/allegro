"""Save, archive and read made-up callers, datasets and judges.

Every operation checks the role before it reads. A refusal carries a fixed code and field names,
never the submitted text. Results name the author of a version, but never show the user's ID.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from management_app.adapters.evaluation_store import (
    EvaluationStore,
    Item,
    StoredLimits,
    Version,
    VersionInfo,
)
from management_app.models.answer_limits import SUGGESTED, AnswerLimits, parse_limits
from management_app.models.evaluation import (
    ITEM_ID,
    ITEM_LIMITS,
    VERSION_BYTES,
    Caller,
    Content,
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    Kind,
    case_count,
    dump,
    judge_fits,
    parse,
    summary,
)
from management_app.security import Principal
from management_app.services.configuration_validation import encoded
from management_app.services.evaluation_clips import Clips
from management_app.services.secret_detection import SecretDetector


@dataclass(frozen=True, slots=True)
class Actor:
    key: str = field(repr=False)
    name: str = field(repr=False)
    editor: bool
    tester: bool


def actor_for(principal: Principal, manager_role: str, test_role: str | None) -> Actor:
    return Actor(
        key=principal.actor_id,
        name=principal.display_name,
        editor=manager_role in principal.roles,
        tester=test_role is not None and test_role in principal.roles,
    )


@dataclass(frozen=True, slots=True)
class ItemView:
    id: str
    kind: Kind
    version: int
    archived: bool
    changed_at: datetime
    author: str = field(repr=False)
    cases: int
    summary: dict[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class VersionView:
    version: int
    created_at: datetime
    author: str = field(repr=False)
    cases: int


@dataclass(frozen=True, slots=True)
class FullVersion:
    # The item as it is now, so a page can tell whether this is the latest version.
    item: ItemView
    info: VersionView
    content: dict[str, Any] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Change:
    item: ItemView
    # The change is stored, but its audit record isn't yet. The item's next change writes it first.
    audit_pending: bool


@dataclass(frozen=True, slots=True)
class LimitsChange:
    limits: AnswerLimits
    # As for an item: the next change writes a missing audit record first.
    audit_pending: bool


def _limits(stored: StoredLimits) -> AnswerLimits:
    return AnswerLimits.model_validate(stored.model_dump(include=set(AnswerLimits.model_fields)))


def _view(item: Item) -> ItemView:
    return ItemView(
        id=item.id,
        kind=item.kind,
        version=item.latest_version,
        archived=item.archived,
        changed_at=item.changed_at,
        author=item.changed_by_name,
        cases=item.cases,
        summary=item.summary,
    )


def _version_view(version: VersionInfo) -> VersionView:
    return VersionView(
        version=version.version,
        created_at=version.created_at,
        author=version.created_by_name,
        cases=version.cases,
    )


def _fits(kind: Kind, item_id: str) -> bool:
    return item_id.startswith(f"{kind}-") and re.fullmatch(ITEM_ID, item_id) is not None


def _texts(value: object, path: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict | list):
        children = value.items() if isinstance(value, dict) else enumerate(value)
        for key, child in children:
            yield from _texts(child, f"{path}.{key}" if path else str(key))


def _now() -> datetime:
    return datetime.now(UTC)


class EvaluationService:
    def __init__(
        self,
        store: EvaluationStore,
        detector: SecretDetector,
        *,
        clips: Clips | None = None,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._store, self._detector, self._clock = store, detector, clock
        self._clips = clips
        # The item limits and a caller's judges span several documents.
        self._changes = asyncio.Lock()

    @property
    def has_audio(self) -> bool:
        return self._clips is not None

    async def clip(self, actor: Actor, clip_id: str) -> dict[str, Any] | None:
        """What a case stores about this clip; None if it isn't there."""
        self._require_editor(actor)
        found = await self._clips.find(clip_id) if self._clips else None
        return found.clip.model_dump(mode="json", by_alias=True) if found is not None else None

    def check(
        self, actor: Actor, kind: Kind, item_id: str, content: object, expected_version: int
    ) -> None:
        """Refuse content that `save` would refuse, without reading or storing anything."""
        self._require_editor(actor)
        parsed = self.checked(kind, content)
        self._next_version(actor, kind, item_id, parsed, expected_version).check_size()

    async def save(
        self, actor: Actor, kind: Kind, item_id: str, content: object, expected_version: int
    ) -> Change:
        """Store the next version; `expected_version` 0 creates the item."""
        self._require_editor(actor)
        parsed = self.checked(kind, content)
        async with self._changes:
            if expected_version == 0 and _fits(kind, item_id):
                if await self._store.item(item_id) is not None:
                    raise EvaluationRefused("conflict")
                current, etag = None, None
            else:
                current, etag = await self._current(kind, item_id)
                if current.archived:
                    raise EvaluationRefused("archived")
                self._require_current_version(current, expected_version)
            version = self._next_version(actor, kind, item_id, parsed, expected_version)
            version.check_size()
            if current is not None:
                await self._require_audit(current)
            if isinstance(parsed, Caller):
                await self._check_judges(parsed)
            if isinstance(parsed, Dataset):
                await self._check_clips(parsed, item_id, expected_version)
            if etag is None and (await self._store.counts())[kind] >= ITEM_LIMITS[kind]:
                raise EvaluationRefused("limit_reached")
            item = Item(
                id=item_id,
                kind=kind,
                latest_version=version.version,
                archived=False,
                changed_at=version.created_at,
                changed_by=actor.key,
                changed_by_name=actor.name,
                cases=version.cases,
                summary=summary(parsed),
            )
            return await self._commit(item, version, etag)

    async def archive(
        self, actor: Actor, kind: Kind, item_id: str, expected_version: int
    ) -> Change:
        """Hide the item for good; its versions stay readable."""
        self._require_editor(actor)
        async with self._changes:
            current, etag = await self._current(kind, item_id)
            self._require_current_version(current, expected_version)
            if current.archived:
                return Change(_view(current), await self._audit_pending(current))
            await self._require_audit(current)
            item = current.model_copy(
                update={
                    "archived": True,
                    "changed_at": self._clock(),
                    "changed_by": actor.key,
                    "changed_by_name": actor.name,
                }
            )
            return await self._commit(item, None, etag)

    async def limits(self, actor: Actor) -> AnswerLimits:
        """The limits for the time to the answer, the suggested ones if nobody has saved any."""
        self._require_reader(actor)
        found = await self._store.limits()
        return _limits(found[0]) if found else SUGGESTED

    async def save_limits(
        self, actor: Actor, content: object, expected_version: int
    ) -> LimitsChange:
        """Store other limits; `expected_version` 0 means that the editor saw the suggested ones."""
        self._require_editor(actor)
        values = parse_limits(content)
        async with self._changes:
            found = await self._store.limits()
            current, etag = found or (None, None)
            if (current.version if current else 0) != expected_version:
                raise EvaluationRefused("conflict")
            if current is not None and await self._pending(self._store.record_limits(current)):
                raise EvaluationRefused("audit_pending")
            saved = StoredLimits(
                **values.model_dump(),
                version=expected_version + 1,
                changed_at=self._clock(),
                changed_by=actor.key,
                changed_by_name=actor.name,
            )
            if not await self._store.commit_limits(saved, etag):
                raise EvaluationRefused("conflict")
            pending = await self._pending(self._store.record_limits(saved))
            return LimitsChange(_limits(saved), pending)

    async def items(self, actor: Actor, kind: Kind) -> list[ItemView]:
        """The items that aren't archived, newest change first."""
        self._require_reader(actor)
        found = await self._store.items(kind)
        found.sort(key=lambda item: (item.changed_at, item.id), reverse=True)
        return [_view(item) for item in found]

    async def counts(self, actor: Actor) -> dict[Kind, int]:
        self._require_reader(actor)
        return await self._store.counts()

    async def versions(self, actor: Actor, kind: Kind, item_id: str) -> list[VersionView]:
        """All versions of an item, newest first, without their content."""
        self._require_reader(actor)
        await self._current(kind, item_id)
        found = await self._store.versions(item_id)
        found.sort(key=lambda version: version.version, reverse=True)
        return [_version_view(version) for version in found]

    async def scenarios(self, actor: Actor, versions: Mapping[str, int]) -> dict[str, list[str]]:
        """The scenario of each case in these dataset versions, without the text of the cases."""
        self._require_reader(actor)
        return await self._store.scenarios(versions)

    async def read(
        self, actor: Actor, kind: Kind, item_id: str, version: int | None = None
    ) -> FullVersion:
        """One version, the latest by default; also of an archived item."""
        self._require_reader(actor)
        item, _ = await self._current(kind, item_id)
        number = item.latest_version if version is None else version
        found = await self._store.version(item_id, number)
        if found is None:
            raise EvaluationRefused("not_found")
        return FullVersion(_view(item), _version_view(found), dump(found.content))

    async def wrote(
        self, actor: Actor, kind: Kind, item_id: str, version: int, content: object
    ) -> bool:
        """Whether this version has this content and comes from this person."""
        self._require_reader(actor)
        await self._current(kind, item_id)
        found = await self._store.version(item_id, version)
        if found is None:
            raise EvaluationRefused("not_found")
        return found.created_by == actor.key and dump(found.content) == content

    @staticmethod
    def _require_reader(actor: Actor) -> None:
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")

    @staticmethod
    def _require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    def checked(self, kind: Kind, content: object) -> Content:
        """The content, if it can be saved."""
        parsed = parse(kind, content)
        # Only new versions are refused, so a stored one always stays readable.
        if isinstance(parsed, Caller) and parsed.channel == "both":
            raise EvaluationRefused("invalid", (("channel", "not_allowed"),))
        document = dump(parsed)
        if len(encoded(document)) > VERSION_BYTES:
            # Only the cases of a dataset can add up to this size.
            raise EvaluationRefused("invalid", (("cases", "too_long"),))
        secrets = tuple(
            (path, "secret")
            for path, text in _texts(document)
            # The server makes the fields of a clip, and a digest looks like a secret.
            if ".clip." not in path and self._detector.text(text, path)
        )
        if secrets:
            raise EvaluationRefused("invalid", secrets)
        return parsed

    def _next_version(
        self, actor: Actor, kind: Kind, item_id: str, content: Content, expected_version: int
    ) -> Version:
        number = expected_version + 1
        return Version(
            id=f"{item_id}-v{number}",
            kind=kind,
            item_id=item_id,
            version=number,
            created_at=self._clock(),
            created_by=actor.key,
            created_by_name=actor.name,
            cases=case_count(content),
            content=content,
        )

    async def _current(self, kind: Kind, item_id: str) -> tuple[Item, str]:
        found = await self._store.item(item_id) if _fits(kind, item_id) else None
        if found is None:
            raise EvaluationRefused("not_found")
        return found

    @staticmethod
    def _require_current_version(current: Item, expected_version: int) -> None:
        if current.latest_version != expected_version:
            raise EvaluationRefused("conflict")

    async def _require_audit(self, current: Item) -> None:
        if await self._audit_pending(current):
            raise EvaluationRefused("audit_pending")

    async def _audit_pending(self, item: Item) -> bool:
        return await self._pending(self._store.record(item))

    @staticmethod
    async def _pending(record: Awaitable[None]) -> bool:
        """Whether this audit record can't be written now."""
        try:
            await record
        except EvaluationRefused:
            return True
        return False

    async def _check_judges(self, caller: Caller) -> None:
        available = {item.id: item.summary for item in await self._store.items("judge")}
        problems = tuple(
            (f"judges.{index}", "not_allowed" if judge in available else "not_found")
            for index, judge in enumerate(caller.judges)
            if judge not in available or not judge_fits(available[judge], caller.channel)
        )
        if problems:
            raise EvaluationRefused("invalid", problems)

    async def _check_clips(self, dataset: Dataset, item_id: str, latest: int) -> None:
        """Only new clips need the storage, so other changes can be saved while it is away."""
        clips = {index: case.clip for index, case in enumerate(dataset.cases) if case.clip}
        if clips and latest:
            stored = await self._store.version(item_id, latest)
            if stored is None or not isinstance(stored.content, Dataset):
                raise EvaluationDamaged
            known = [case.clip for case in stored.content.cases]
            clips = {index: clip for index, clip in clips.items() if clip not in known}
        if not clips:
            return
        if self._clips is None:
            raise EvaluationRefused("unavailable")
        missing = [
            (f"cases.{index}.clip", "not_found")
            for index, clip in clips.items()
            if not await self._clips.can_be_saved(clip)
        ]
        if missing:
            raise EvaluationRefused("invalid", tuple(missing))

    async def _commit(self, item: Item, version: Version | None, etag: str | None) -> Change:
        if not await self._store.commit(item, version, etag):
            raise EvaluationRefused("conflict")
        return Change(_view(item), await self._audit_pending(item))
