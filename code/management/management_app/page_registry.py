"""Page metadata shared by the frontend export, server policy and session.

Resolve the lazy content and load bindings only
when building the app, before Reflex forks its registration context.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Literal, get_args

if TYPE_CHECKING:
    import reflex as rx

    from management_app.security import Principal

Binding = tuple[Callable[[], "rx.Component"], Any]
BadgeVariant = Literal["default", "live", "warn", "ok", "draft"]

COMMUNITY_BOOKMARK = "/configuration/communities/[community_id]"
DRAFT_BADGE_PAGE = "releases"


@dataclass(frozen=True)
class Badge:
    text: str
    variant: BadgeVariant
    accessible_text: str

    def __post_init__(self) -> None:
        if self.variant not in get_args(BadgeVariant):
            raise ValueError("invalid_badge_variant")
        for value in (self.text, self.accessible_text):
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                raise ValueError("invalid_badge_text")


@dataclass(frozen=True)
class Legacy:
    position: int
    id: str
    route: str
    label: str
    icon: str


@dataclass(frozen=True)
class Page:
    id: str
    route: str
    label: str
    group: str | None
    icon: str
    access: Literal["either", "editor", "test"]
    bind: Callable[[Registry], Binding]
    description: str = ""
    aliases: tuple[str, ...] = ()
    badge_provider: Callable[[Principal], Badge | None] | None = None
    legacy: Legacy | None = None
    flush: bool = False

    @property
    def breadcrumb(self) -> str:
        return self.label

    @property
    def title(self) -> str:
        return self.label

    def permits(self, *, editor: bool, tester: bool, tester_only_tests: bool) -> bool:
        return (
            (self.access == "either" and (editor or tester))
            or (self.access == "editor" and editor)
            or (self.access == "test" and tester and (editor or tester_only_tests))
        )


@dataclass(frozen=True)
class Registry:
    pages: tuple[Page, ...]
    v2: bool

    def __post_init__(self) -> None:
        ids = {"login"}
        paths = {"/login", "/index"}
        for page in self.pages:
            if page.id in ids or not re.fullmatch(r"[a-z][a-z0-9_-]*", page.id):
                raise ValueError("invalid_page_id")
            ids.add(page.id)
            for path in (page.route, *page.aliases):
                # The community parameter is accepted only as an old bookmark, never a target.
                if path in paths or not (
                    path == "/"
                    or re.fullmatch(r"(/[a-z0-9_-]+)+", path)
                    or (path != page.route and path == COMMUNITY_BOOKMARK)
                ):
                    raise ValueError("invalid_page_route")
                paths.add(path)
        if COMMUNITY_BOOKMARK in paths and any(
            re.fullmatch(r"/configuration/communities/[a-z0-9_-]+", path) for path in paths
        ):
            raise ValueError("ambiguous_community_bookmark")

    @property
    def routes(self) -> dict[str, str]:
        return {page.id: page.route for page in self.pages}

    @property
    def redirects(self) -> dict[str, str]:
        return {alias: page.route for page in self.pages for alias in page.aliases}

    def return_path(self, value: str | None) -> str | None:
        return value if isinstance(value, str) and value in self.routes.values() else None

    def allowed_pages(
        self, *, editor: bool, tester: bool, tester_only_tests: bool = False
    ) -> list[str]:
        return [
            page.id
            for page in self.pages
            if page.permits(editor=editor, tester=tester, tester_only_tests=tester_only_tests)
        ]

    def badges(self, principal: Principal, permitted: list[str]) -> dict[str, dict[str, str]]:
        result = {}
        for page in self.pages:
            if page.id not in permitted or page.badge_provider is None:
                continue
            try:
                badge = page.badge_provider(principal)
            except Exception:
                # A local provider cannot break sign-in or expose exception details.
                continue
            if isinstance(badge, Badge):
                result[page.id] = {
                    "text": badge.text,
                    "variant": badge.variant,
                    "accessibleText": badge.accessible_text,
                }
        return result


def _overview(registry: Registry) -> Binding:
    if registry.v2:
        from management_app.pages.overview import overview_content

        return overview_content, None

    from management_app.pages.dashboard import dashboard_content

    return lambda: dashboard_content(registry), None


def _studio(registry: Registry) -> Binding:
    from management_app.pages.community_agent import community_agent_content
    from management_app.state.configuration_editor import ConfigurationEditorState

    if registry.v2:
        from management_app.pages.studio import studio_content

        return studio_content, [
            ConfigurationEditorState.enter_studio,
            ConfigurationEditorState.read_models,
        ]
    return community_agent_content, [
        ConfigurationEditorState.enter_view,
        ConfigurationEditorState.read_models,
    ]


def _channels(registry: Registry) -> Binding:
    from management_app.state.settings import SettingsState

    if registry.v2:
        from management_app.pages.channels import channels_content

        return channels_content, SettingsState.enter_channels

    from management_app.pages.settings import settings_content

    return settings_content, SettingsState.load


def _callers(registry: Registry) -> Binding:
    from management_app.pages.callers import callers_content
    from management_app.state.caller_runs import CallerRunsState
    from management_app.state.callers import CallersState

    # First close a question before a cancel that was left open on the last visit.
    return callers_content, [CallerRunsState.keep_run, CallersState.load]


def _callers_badge(principal: Principal) -> Badge | None:
    from management_app.state.callers import callers_badge

    return callers_badge(principal)


def _quality(registry: Registry) -> Binding:
    from management_app.pages.quality import quality_content
    from management_app.state.quality import QualityState

    return quality_content, QualityState.load


def _judges(registry: Registry) -> Binding:
    from management_app.pages.judges import judges_content
    from management_app.state.judges import JudgesState

    return judges_content, JudgesState.load


def _judges_badge(principal: Principal) -> Badge | None:
    from management_app.state.judges import judges_badge

    return judges_badge(principal)


def _conversations(registry: Registry) -> Binding:
    from management_app.pages.conversations import conversations_content
    from management_app.state.save_case import SaveCaseState

    return conversations_content, SaveCaseState.offer


def _releases(registry: Registry) -> Binding:
    from management_app.pages.releases import releases_content
    from management_app.state.releases import ReleasesState

    return releases_content, ReleasesState.load


def _test(registry: Registry) -> Binding:
    from management_app.state.test_console import TestConsoleState

    if registry.v2:
        from management_app.pages.test_lab import lab_content
        from management_app.state.save_case import SaveCaseState
        from management_app.state.session_caller import SessionCallerState
        from management_app.state.test_session import TestSessionState
        from management_app.state.turn_judging import TurnJudgingState

        return lab_content, [
            TestConsoleState.enter_view,
            TestSessionState.enter,
            SaveCaseState.offer,
            TurnJudgingState.enter_judging,
            SessionCallerState.enter_writing,
        ]

    from management_app.pages.test_console import test_console_content

    return test_console_content, TestConsoleState.enter_view


def _datasets(registry: Registry) -> Binding:
    from management_app.pages.datasets import datasets_content
    from management_app.state.datasets import DatasetsState
    from management_app.state.single_run import SingleRunState

    return datasets_content, [DatasetsState.load, SingleRunState.load]


def _datasets_badge(principal: Principal) -> Badge | None:
    from management_app.state.datasets import dataset_count

    count = dataset_count()
    if count is None:
        return None
    return Badge(str(count), "default", f"{count} dataset{'' if count == 1 else 's'}")


def _status(registry: Registry) -> Binding:
    from management_app.pages.status import status_content
    from management_app.state.status import StatusState

    return status_content, StatusState.load


V2 = Registry(
    v2=True,
    pages=(
        Page(
            "overview",
            "/",
            "Overview",
            None,
            "i-overview",
            "either",
            bind=_overview,
            aliases=("/status",),
            legacy=Legacy(0, "dashboard", "/", "Dashboard", "layout-dashboard"),
        ),
        Page(
            "studio",
            "/studio",
            "Agent Studio",
            "BUILD",
            "i-studio",
            "editor",
            bind=_studio,
            description="Shape communities, agents, handovers and tools, then publish.",
            aliases=("/communities", "/configuration", COMMUNITY_BOOKMARK),
            legacy=Legacy(1, "communities", "/communities", "Community and Agent", "network"),
            flush=True,
        ),
        Page(
            "channels",
            "/channels",
            "Channels",
            "BUILD",
            "i-channels",
            "editor",
            bind=_channels,
            description="Choose the voice, reply length limit and idle timeout.",
            aliases=("/settings",),
            legacy=Legacy(4, "settings", "/settings", "Settings", "settings"),
        ),
        Page(
            "test",
            "/test",
            "Test Lab",
            "TEST",
            "i-test",
            "test",
            bind=_test,
            description="Test the live or an earlier configuration by text and voice.",
            aliases=("/configuration/test",),
            legacy=Legacy(2, "test", "/test", "Test", "messages-square"),
        ),
        Page(
            "quality",
            "/quality",
            "Quality",
            "TEST",
            "i-quality",
            "either",
            bind=_quality,
            description="Run all test cases and simulated callers and see if they pass the gate.",
        ),
        Page(
            "callers",
            "/callers",
            "Simulated callers",
            "TEST",
            "i-sim",
            "either",
            bind=_callers,
            description="Describe agents that call or write to Allegro like a customer.",
            badge_provider=_callers_badge,
        ),
        Page(
            "datasets",
            "/datasets",
            "Datasets",
            "TEST",
            "i-dataset",
            "either",
            bind=_datasets,
            description="Read the made-up test cases that versions are compared with.",
            badge_provider=_datasets_badge,
        ),
        Page(
            "judges",
            "/judges",
            "Judges",
            "TEST",
            "i-judge",
            "either",
            bind=_judges,
            description="See how test conversations are scored and what can block a release.",
            badge_provider=_judges_badge,
        ),
        Page(
            "conversations",
            "/conversations",
            "Conversations",
            "OPERATE",
            "i-conv",
            "either",
            bind=_conversations,
            description="Look back at conversations, their agents and outcomes.",
        ),
        Page(
            "releases",
            "/releases",
            "Releases",
            "OPERATE",
            "i-release",
            "editor",
            bind=_releases,
            description="See what is live, what came before and what changed.",
        ),
    ),
)


# Only the legacy console still has this page; in v2 its address leads to Overview.
_LEGACY_STATUS = Page(
    "status",
    "/status",
    "Status",
    None,
    "activity",
    "either",
    bind=_status,
    description="See the connected Foundry service and the model deployments.",
)


def _legacy_pages() -> tuple[Page, ...]:
    routes = {page.legacy.route for page in V2.pages if page.legacy} | {_LEGACY_STATUS.route}
    pages = [(3, _LEGACY_STATUS)]
    for page in V2.pages:
        legacy = page.legacy
        if legacy is not None:
            projected = replace(
                page,
                id=legacy.id,
                route=legacy.route,
                label=legacy.label,
                icon=legacy.icon,
                group=None,
                aliases=tuple(path for path in page.aliases if path not in routes),
                badge_provider=None,
            )
            pages.append((legacy.position, projected))
    return tuple(page for _, page in sorted(pages, key=lambda item: item[0]))


LEGACY = Registry(_legacy_pages(), v2=False)
RELEASE = LEGACY
