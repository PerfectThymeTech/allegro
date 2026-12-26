"""What the v2 "Jump to" dialog finds besides pages: agents and Channels settings for editors.

The dialog runs `CommandPaletteState.load` each time it opens. `SOURCES` is the list to extend
when a later page adds its own kind of result: a source reads its data through the API, whose
role check decides whether the session gets any, and turns the answer into rows of `kind`,
`name` and `href`. The search text is never part of this state; it stays in the browser.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import reflex as rx
from fastapi import HTTPException

from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import Document, personal_drafts
from management_app.state.settings import SECTION_FIELDS, SECTION_LABELS, SETTING_LABELS

READ_SECONDS = 10
Result = dict[str, str]


@dataclass(frozen=True)
class Source:
    """`read` runs without the state lock, `results` with it.

    `name` is what the dialog calls the source when it fails, and `page` the registry page whose
    access the browser needs before it asks at all.
    """

    name: str
    page: str
    read: Callable[[rx.State], Awaitable[Any]]
    results: Callable[[rx.State, Any], Awaitable[list[Result]]]


async def _read_configuration(state: rx.State) -> Document:
    async with state:
        services = (await state.get_state(ConfigurationEditorState))._services()
        session = state.router.session
    personal = personal_drafts(services)
    response = await services.request(
        session.session_id,
        session.client_token,
        "GET",
        path="/draft/v1" if personal else "/v2/configuration",
    )
    if response.status_code != 200:
        raise HTTPException(response.status_code)
    body: Document = response.json()
    return body["graph"] if personal else body


async def _agents_and_settings(state: rx.State, configuration: Document) -> list[Result]:
    editor = await state.get_state(ConfigurationEditorState)
    # Authorization may end during the read, so `_services` checks it again.
    if editor._draft is not None and not ConfigurationEditorState._must_load(
        editor, editor._services()
    ):
        configuration = editor._draft.graph
    results = [
        {
            "kind": "Agent",
            "name": agent["name"] or "Unnamed agent",
            "href": "/studio?agent=" + quote(agent["agentId"], safe=""),
        }
        for agent in configuration["agents"]
    ]
    for section, fields in SECTION_FIELDS.items():
        href = "/channels?section=" + section
        results.append({"kind": "Section", "name": SECTION_LABELS[section], "href": href})
        results.extend(
            {"kind": "Setting", "name": SETTING_LABELS[field], "href": href} for field in fields
        )
    return results


SOURCES: tuple[Source, ...] = (
    Source("Agents and settings", "studio", _read_configuration, _agents_and_settings),
)


async def _answer(source: Source, state: rx.State) -> Any:
    try:
        async with asyncio.timeout(READ_SECONDS):
            return await source.read(state)
    except Exception as error:
        return error


class CommandPaletteState(rx.State):
    results: list[dict[str, str]] = []
    status: str = "idle"
    failed: list[str] = []
    # The number of the last finished load. The dialog tells a new answer from an old one by it.
    answered: int = 0
    _newest: int = 0

    # In the background, so that a slow read cannot hold up the page the user jumps to.
    @rx.event(background=True)
    async def load(self) -> None:
        async with self:
            self._newest += 1
            own = self._newest
            self.results, self.failed, self.status = [], [], "loading"
        sources = SOURCES
        answers = await asyncio.gather(*(_answer(source, self) for source in sources))
        async with self:
            if own != self._newest:
                return
            results: list[Result] = []
            failed = []
            for source, answer in zip(sources, answers, strict=True):
                if isinstance(answer, HTTPException) and answer.status_code == 403:
                    # The session's role gives no access: nothing to show and nothing to retry.
                    continue
                try:
                    if isinstance(answer, Exception):
                        raise answer
                    results += await source.results(self, answer)
                except Exception:
                    failed.append(source.name)
            self.results, self.failed = results, failed
            self.status = "failed" if failed else "ready"
            self.answered = own
