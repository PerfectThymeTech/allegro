"""Route table, sidebar order and role filtering of the authenticated frame."""

from dataclasses import replace

import pytest


def test_shipped_registry_matches_legacy_shell():
    from management_app.components.frame import REDIRECTS, SIDEBAR
    from management_app.page_registry import LEGACY, RELEASE
    from management_app.security import PAGE_ROUTES

    assert RELEASE is LEGACY
    assert list(LEGACY.routes.items()) == list(PAGE_ROUTES.items())
    assert LEGACY.redirects == REDIRECTS
    assert tuple((p.id, p.label, p.icon) for p in LEGACY.pages) == SIDEBAR


@pytest.mark.parametrize("name", ["RELEASE", "LEGACY", "V2"])
def test_test_route_shows_the_lab_only_in_v2(name):
    from management_app import page_registry
    from management_app.frontend_export import export_editor
    from management_app.management_app import create_app, export_app
    from management_app.pages.test_console import test_console_content
    from management_app.pages.test_lab import lab_content
    from management_app.state.save_case import SaveCaseState
    from management_app.state.session_caller import SessionCallerState
    from management_app.state.test_console import TestConsoleState
    from management_app.state.test_session import TestSessionState
    from management_app.state.turn_judging import TurnJudgingState

    registry = getattr(page_registry, name)
    page = next(page for page in registry.pages if page.id == "test")
    assert (page.route, page.access, page.aliases) == ("/test", "test", ("/configuration/test",))
    content = lab_content if registry.v2 else test_console_content
    enter = TestConsoleState.enter_view
    v2_enter = [
        enter,
        TestSessionState.enter,
        SaveCaseState.offer,
        TurnJudgingState.enter_judging,
        SessionCallerState.enter_writing,
    ]
    on_load = v2_enter if registry.v2 else enter
    assert page.bind(registry) == (content, on_load)
    assert registry.return_path("/test?lab=true") is None
    assert registry.return_path("/test#lab") is None

    shown = ("CallerLabAudio", "test-channel-dialog", "Behind the scenes")
    hidden = ("Start published test", "Stop test")
    if not registry.v2:
        shown, hidden = hidden, shown
    for application in (
        create_app(editor=export_editor(), registry=registry),
        export_app(registry=registry),
    ):
        pages = application._unevaluated_pages
        assert pages["test"].on_load == on_load
        assert 'to:"/test"' in str(pages["configuration/test"].component().render())
        rendered = str(pages["test"].component().render())
        for marker in ("CallerLeaveNotice", "Role required", 'when:"allowed"', *shown):
            assert marker in rendered
        assert not any(marker in rendered for marker in hidden)


def test_only_v2_reads_the_preferences_in_the_head():
    from management_app.frontend_export import export_editor
    from management_app.management_app import create_app
    from management_app.page_registry import LEGACY, V2

    for registry, scripts in ((LEGACY, 0), (V2, 1)):
        head = create_app(editor=export_editor(), registry=registry).head_components
        assert sum("caller-time-zone" in str(item) for item in head) == scripts


def test_who_can_see_a_text_test_names_the_summary_everywhere():
    from management_app.components.lab_replay import replay_dialog
    from management_app.pages.test_console import TEXT_RETENTION_NOTICE
    from management_app.state.test_session import TEXT_KEPT

    for text in (TEXT_RETENTION_NOTICE, TEXT_KEPT, str(replay_dialog().render())):
        assert (
            "deleted automatically. If summaries are on, editors can see a short summary "
            "for 30 days."
        ) in text


def test_the_note_of_a_voice_test_names_the_summary():
    from management_app.state.test_session import VOICE_KEPT

    assert "If summaries are on, editors can see a short summary for 30 days." in VOICE_KEPT


def test_lab_guards_the_entire_workspace_and_keeps_the_composer_before_the_tabs():
    from management_app.pages.test_console import TEXT_RETENTION_NOTICE
    from management_app.pages.test_lab import lab_content
    from management_app.state.test_console import TestConsoleState

    (guard,) = lab_content().render()["children"]
    assert guard["cond_state"] == str(TestConsoleState.authorized)
    denied = str(guard["false_value"])
    assert "Unavailable" in denied and "New session" not in denied and "test-text" not in denied
    header, _, notes, *_, grid = guard["true_value"]["children"]
    assert '"Test Lab"' in str(header) and '"aria-label":"New session"' in str(header)
    assert 'id:"test-revision-choice"' in str(header) and 'id:"test-revision-notes"' in str(notes)
    conversation, panel = map(str, grid["children"])
    order = [
        conversation.index(marker)
        for marker in (
            '"Not started"',
            'id:"test-messages"',
            '"aria-label":"Start voice"',
            '"aria-label":"Message"',
            '"aria-label":"Send text"',
        )
    ]
    assert order == sorted(order)
    assert 'placeholder:"Type a message, or press Space to talk"' in conversation
    assert "rule_notices" in conversation and TEXT_RETENTION_NOTICE in conversation
    assert 'id:"test-error"' in conversation and 'id:"test-error-hint"' in conversation
    assert '"aria-live":"off"' in conversation and '"aria-label":"Conversation"' in conversation
    assert 'autoComplete:"off"' in conversation and "onChange:" not in conversation
    assert '"aria-label":"Behind the scenes"' in panel and 'activationMode:"automatic"' in panel
    assert panel.index('"Trace"') < panel.index('"Session"')
    assert "No trace yet" in panel and "Starts with the first message" in panel
    css = str(grid["props"])
    assert '["gridTemplateColumns"] : "minmax(0, 1fr) minmax(' in css
    assert '["@media (max-width: 1180px)"] : ({ ["gridTemplateColumns"] : "minmax(0, 1fr)"' in css


def test_quality_keeps_run_actions_and_empty_results_out_of_the_initial_read_states():
    from management_app.pages.quality import quality_content
    from management_app.state.quality import QualityState

    _, content = quality_content().render()["children"]
    loading, error, configured = content["children"]
    assert str(QualityState.loading) in str(loading)
    (error,) = error["children"]
    assert str(QualityState.error) in error["cond_state"]
    (configured,) = configured["children"]
    (overview,) = configured["false_value"]["children"]
    assert overview["cond_state"] == str(QualityState.has_overview)
    for message in ("quality-run", "Nothing to run."):
        assert message in str(overview["true_value"])
        for branch in (loading, error, overview["false_value"]):
            assert message not in str(branch)


def test_v2_registry_has_only_delivered_pages_and_fixed_redirects():
    from management_app.page_registry import V2

    assert [(p.id, p.route, p.group, p.label) for p in V2.pages] == [
        ("overview", "/", None, "Overview"),
        ("studio", "/studio", "BUILD", "Agent Studio"),
        ("channels", "/channels", "BUILD", "Channels"),
        ("test", "/test", "TEST", "Test Lab"),
        ("quality", "/quality", "TEST", "Quality"),
        ("callers", "/callers", "TEST", "Simulated callers"),
        ("datasets", "/datasets", "TEST", "Datasets"),
        ("judges", "/judges", "TEST", "Judges"),
        ("conversations", "/conversations", "OPERATE", "Conversations"),
        ("releases", "/releases", "OPERATE", "Releases"),
    ]
    assert V2.redirects == {
        "/status": "/",
        "/communities": "/studio",
        "/configuration": "/studio",
        "/configuration/communities/[community_id]": "/studio",
        "/settings": "/channels",
        "/configuration/test": "/test",
    }
    for page in V2.pages:
        assert page.breadcrumb == page.title == page.label
        icons = {
            "callers": "i-sim",
            "datasets": "i-dataset",
            "judges": "i-judge",
            "conversations": "i-conv",
            "releases": "i-release",
        }
        assert page.icon == icons.get(page.id, f"i-{page.id}")
        assert (page.badge_provider is None) == (page.id not in {"callers", "datasets", "judges"})
        assert V2.return_path(page.route) == page.route
    for path in [*V2.redirects, "/login", "//host", "/test/", "/studio?x", "/test#x", None]:
        assert V2.return_path(path) is None


@pytest.mark.parametrize(
    "change",
    [
        {"id": "studio"},
        {"id": "login"},
        {"route": "/studio"},
        {"route": "/communities"},
        {"route": "/index"},
        {"route": "/configuration/communities/another"},
        {"route": "//external"},
        {"route": "/test?next=x"},
        {"aliases": ("/studio",)},
        {"aliases": ("/login",)},
        {"aliases": ("/settings",)},
        {"aliases": ("/old", "/old")},
    ],
)
def test_registry_rejects_ambiguous_or_unsafe_destinations(change):
    from management_app.page_registry import V2

    with pytest.raises(ValueError):
        replace(V2, pages=(replace(V2.pages[0], **change), *V2.pages[1:]))


def test_one_new_entry_extends_only_its_registry():
    from management_app.page_registry import V2

    extra = replace(V2.pages[-1], id="extra", route="/extra", aliases=("/old",), access="editor")
    extended = replace(V2, pages=(*V2.pages, extra))
    assert extended.routes["extra"] == extended.redirects["/old"] == "/extra"
    assert extended.return_path("/extra") == "/extra"
    assert extended.allowed_pages(editor=True, tester=False)[-1] == "extra"
    assert "extra" not in extended.allowed_pages(editor=False, tester=True)
    assert V2.return_path("/extra") is None


@pytest.mark.parametrize(
    "editor,tester,switch,expected",
    [
        (
            True,
            True,
            False,
            [
                "overview",
                "studio",
                "channels",
                "test",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        (
            True,
            True,
            True,
            [
                "overview",
                "studio",
                "channels",
                "test",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        (
            True,
            False,
            False,
            [
                "overview",
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        (
            True,
            False,
            True,
            [
                "overview",
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            ],
        ),
        (
            False,
            True,
            False,
            ["overview", "quality", "callers", "datasets", "judges", "conversations"],
        ),
        (
            False,
            True,
            True,
            ["overview", "test", "quality", "callers", "datasets", "judges", "conversations"],
        ),
        (False, False, False, []),
        (False, False, True, []),
    ],
)
def test_v2_role_matrix(editor, tester, switch, expected):
    from management_app.page_registry import V2

    assert V2.allowed_pages(editor=editor, tester=tester, tester_only_tests=switch) == expected


def test_routes_match_the_shell_contract():
    from management_app.components.frame import LOGIN_ROUTE, REDIRECTS
    from management_app.security import PAGE_ROUTES

    assert LOGIN_ROUTE == "/login"
    assert PAGE_ROUTES == {
        "dashboard": "/",
        "communities": "/communities",
        "test": "/test",
        "status": "/status",
        "settings": "/settings",
    }
    assert REDIRECTS == {
        "/configuration": "/communities",
        "/configuration/communities/[community_id]": "/communities",
        "/configuration/test": "/test",
    }


def test_sidebar_order_and_labels():
    from management_app.components.frame import SIDEBAR

    assert [label for _page, label, _icon in SIDEBAR] == [
        "Dashboard",
        "Community and Agent",
        "Test",
        "Status",
        "Settings",
    ]


@pytest.mark.parametrize(
    "editor,tester,switch,expected",
    [
        (True, True, False, ["dashboard", "communities", "test", "status", "settings"]),
        (True, True, True, ["dashboard", "communities", "test", "status", "settings"]),
        (True, False, False, ["dashboard", "communities", "status", "settings"]),
        (True, False, True, ["dashboard", "communities", "status", "settings"]),
        (False, True, False, ["dashboard", "status"]),
        (False, True, True, ["dashboard", "test", "status"]),
        (False, False, False, []),
        (False, False, True, []),
    ],
)
def test_entries_follow_roles_and_the_tester_switch(editor, tester, switch, expected):
    from management_app.page_registry import LEGACY
    from management_app.security import allowed_pages

    assert LEGACY.allowed_pages(editor=editor, tester=tester, tester_only_tests=switch) == expected
    assert allowed_pages(editor=editor, tester=tester, tester_only_tests=switch) == expected


def test_sidebar_marks_only_the_current_entry():
    from management_app.components.frame import sidebar_entries

    entries = sidebar_entries("status")
    assert [entry[0] for entry in entries if entry[3]] == ["status"]
    assert [entry[1] for entry in entries] == ["/", "/communities", "/test", "/status", "/settings"]


@pytest.mark.parametrize(
    "value,accepted",
    [
        ("/", "/"),
        ("/status", "/status"),
        ("/communities", "/communities"),
        ("/login", None),
        ("//evil.example", None),
        ("https://evil.example/status", None),
        ("/status?x=1", None),
        ("/status#top", None),
        ("\\\\evil.example", None),
        ("/status/", None),
        ("", None),
        (None, None),
    ],
)
def test_return_path_accepts_only_exact_page_routes(value, accepted):
    from management_app.security import return_path

    assert return_path(value) == accepted


@pytest.mark.parametrize("page", ["dashboard", "communities", "test", "status", "settings"])
def test_every_page_renders_inside_the_frame(page):
    import reflex as rx

    from management_app.components.frame import frame

    component = frame(page, lambda: rx.text("content"))
    rendered = str(component.render())
    assert "CallerSessionGate" in rendered and "CallerSessionProbe" in rendered
    # Without personal drafts, the page must not gain an empty child.
    assert "{'contents': 'null'}, {'name': 'CallerLeaveNotice'" not in rendered


def test_editor_pages_gain_no_empty_child_without_personal_drafts():
    from management_app.pages.community_agent import community_agent_content
    from management_app.pages.settings import settings_content
    from management_app.pages.studio import studio_content

    for content in (community_agent_content, settings_content, studio_content):
        assert "{'contents': 'null'}" not in str(content().render())


def test_save_draft_says_that_other_editors_can_read_it():
    from management_app.pages.channels import channels_content
    from management_app.pages.community_agent import community_agent_content
    from management_app.pages.settings import settings_content
    from management_app.pages.studio import studio_content

    for content in (community_agent_content, studio_content, settings_content, channels_content):
        assert "Other editors can read" in str(content(personal=True).render())
        assert "Other editors can read" not in str(content().render())


def test_releases_shows_drafts_only_with_personal_drafts():
    from management_app.pages.releases import releases_content
    from management_app.state.drafts import draft_page

    today = str(releases_content().render())
    assert "draft" not in today.lower() and "Ready to publish?" not in today
    review = str(draft_page(releases_content)().render())
    assert "Draft details" in review and "Drafts" in review
    assert "Ready to publish?" in review


def test_open_draft_announces_warning_updates_in_one_status_region():
    from management_app.components.draft_card import draft_card
    from management_app.state.draft_review import DraftReviewState

    (card,) = draft_card().render()["children"]
    _, body = card["children"]
    _, _, content = body["children"]
    (condition,) = content["children"][-1]["children"]
    open_draft = condition["true_value"]
    region = open_draft["children"][0]
    assert 'role:"status"' in region["props"]
    moved, overlap = region["children"]
    assert str(DraftReviewState.moved) in str(moved["children"][0]["true_value"])
    assert str(DraftReviewState.overlap) in str(overlap["children"][0]["true_value"])


def test_unknown_page_is_refused():
    import reflex as rx

    from management_app.components.frame import frame

    with pytest.raises(ValueError, match="unknown_page"):
        frame("admin", lambda: rx.text("content"))


# Feature 008 (FR-007): the product is called Allegro. The old name is built from parts.
OLD_NAME = "Caller" + " AI"


def test_the_header_and_the_sign_in_page_name_allegro():
    import reflex as rx

    from management_app.components.frame import frame
    from management_app.pages.login import login_page

    header = str(frame("dashboard", lambda: rx.text("content")).render())
    assert '"Allegro"' in header and "aria-label" in header.replace("ariaLabel", "aria-label")
    login = str(login_page().render())
    assert '"Allegro"' in login and "manage Allegro" in login
    for rendered in (header, login):
        assert OLD_NAME.lower() not in rendered.lower()


def test_default_export_keeps_legacy_routes_and_titles_in_order():
    from management_app.management_app import export_app

    pages = export_app()._unevaluated_pages
    assert [(route, page.title) for route, page in pages.items()] == [
        ("index", "Dashboard | Allegro"),
        ("login", "Sign in | Allegro"),
        ("communities", "Community and Agent | Allegro"),
        ("test", "Test | Allegro"),
        ("status", "Status | Allegro"),
        ("settings", "Settings | Allegro"),
        ("configuration", "Allegro"),
        ("configuration/communities/[community_id]", "Allegro"),
        ("configuration/test", "Allegro"),
    ]


def test_candidate_home_is_neutral_and_contains_no_configured_labels(monkeypatch):
    from management_app.management_app import create_app, export_app
    from management_app.page_registry import V2
    from tests.unit.test_live_settings import DISPLAY

    for key, value in DISPLAY.items():
        monkeypatch.setenv(key, value)
    pages = export_app(registry=V2)._unevaluated_pages
    assert pages["index"].title == "Allegro Console"
    assert pages["login"].title == "Sign in | Allegro"
    home = pages["index"].component()
    exported = str(home.render()) + str(home._get_all_custom_code())
    assert "environmentCode" in exported and "tenantDisplayName" in exported
    assert not any(value in exported for value in DISPLAY.values())
    assert "tenantDisplayName" not in str(pages["login"].component().render())
    health = create_app(registry=V2)._unevaluated_pages
    assert list(health) == ["index", "login"]
    assert health["index"].title == "Dashboard | Allegro"


def test_candidate_export_binds_canonical_pages_and_redirects_without_probes():
    from management_app.management_app import export_app
    from management_app.page_registry import V2

    pages = export_app(registry=V2)._unevaluated_pages
    assert len(pages) == len(V2.pages) + len(V2.redirects) + 1
    for entry in V2.pages:
        route = pages[entry.route.lstrip("/") or "index"]
        assert route.title == "Allegro Console"
        if entry.id == "overview":
            assert route.on_load is None, "Reads must not start before the access gate"
        else:
            assert route.on_load is not None
        rendered = str(route.component().render())
        assert f'titleStem:"{entry.title}"' in rendered
        assert f'route:"{entry.route}"' in rendered
    for alias, target in V2.redirects.items():
        rendered = str(pages[alias.lstrip("/")].component().render())
        assert "CallerRedirect" in rendered and f'to:"{target}"' in rendered
        assert "CallerSessionProbe" not in rendered


def test_overview_reads_run_in_the_allowed_content_mount_effect():
    import re

    from reflex.compiler.compiler import compile_memo_components, compile_page
    from reflex_base.components.memo import MEMOS

    from management_app.management_app import export_app
    from management_app.page_registry import V2
    from management_app.pages.overview import overview_content

    home = export_app(registry=V2)._unevaluated_pages["index"].component()
    _, route = compile_page("index", home)
    assert re.search(
        r'jsx\(CallerSessionGate,\{page:"overview",when:"allowed"\},jsx\(OverviewContent_\w+',
        route,
    )

    modules, _ = compile_memo_components(
        definition for definition in MEMOS.values() if definition.fn is overview_content.__wrapped__
    )
    ((_, content),) = modules
    for event in ("overview_state.load", "status_state.load", "overview_kpi_state.load"):
        assert event not in route
        assert re.search(r"useEffect\(\(\) => \{\s*\(\(\.\.\.args\).*" + re.escape(event), content)


def test_candidate_groups_and_overview_cards_follow_the_registry():
    from management_app.components.frame import _shell_sidebar
    from management_app.page_registry import V2
    from management_app.pages.dashboard import dashboard_content

    sidebar = _shell_sidebar(V2, "studio")
    rendered = str(sidebar.render())
    cards = str(dashboard_content(V2).render())
    assert "dashboard-overview" not in cards
    assert (
        rendered.index("Overview")
        < rendered.index("BUILD")
        < rendered.index("TEST")
        < rendered.index("OPERATE")
    )
    assert rendered.count("CallerNavLink") == 10 and rendered.count("current:true") == 1
    for page in V2.pages:
        assert f'page:"{page.id}"' in rendered and f'route:"{page.route}"' in rendered
        if page.route != "/":
            assert f"dashboard-{page.id}" in cards and page.description in cards
            assert f'page:"{page.id}"' in cards and f'to:"{page.route}"' in cards
    code = "\n".join(sidebar._get_all_custom_code())
    assert "accessibleText" in code and "aria-current" in code


@pytest.mark.parametrize(
    "page_id",
    [
        "overview",
        "studio",
        "channels",
        "test",
        "quality",
        "callers",
        "datasets",
        "judges",
        "conversations",
        "releases",
    ],
)
def test_v2_frame_uses_session_text_and_current_page_metadata(page_id):
    import reflex as rx

    from management_app.components.frame import frame
    from management_app.page_registry import V2

    page = next(item for item in V2.pages if item.id == page_id)
    component = frame(page.id, lambda: rx.text("content"), registry=V2)
    rendered = str(component.render())
    assert "CallerSessionProbe" in rendered and f'titleStem:"{page.title}"' in rendered
    assert "Breadcrumb" in rendered and "aria-current" in rendered and '"page"' in rendered
    assert f'"{page.breadcrumb}"' in rendered
    assert "Voice and text agents" in rendered and "var(--tempo)" in rendered
    assert rendered.count("CallerEnvironment") == 2
    assert "Switch to" in rendered
    for field in (
        "environmentCode",
        "environmentName",
        "environmentDescription",
        "tenantDisplayName",
    ):
        assert field in rendered
    code = "\n".join(component._get_all_custom_code())
    assert "document.title" in code and "· Allegro Console" in code
    assert "innerHTML" not in code


def test_judges_gate_switch_uses_the_visible_reason_as_its_description():
    import reflex as rx

    from management_app.pages.judges import _gate_switch

    label, reason = _gate_switch().render()["children"]
    control, *_ = label["children"]
    (branches,) = reason["children"]
    (paragraph,) = branches["true_value"]["children"]
    reason_id = "judge-gate-reason"
    condition = rx.Var(branches["cond_state"]).to(bool)
    description = rx.cond(condition, reason_id, None)
    assert f'"aria-describedby":{description!s}' in control["props"]
    assert f'id:"{reason_id}"' in paragraph["props"]
    assert reason_id not in str(branches["false_value"])


def test_candidate_header_slots_and_flush_content():
    import reflex as rx

    from management_app.components.frame import HeaderSlots, _shell_header, frame
    from management_app.page_registry import V2

    slots = HeaderSlots(
        search=rx.text("Search slot"),
        draft=rx.text("Draft slot"),
        publish=rx.text("Publish slot"),
        help=rx.text("Help slot"),
        notifications=rx.text("Notifications slot"),
    )
    rendered = str(_shell_header(V2.pages[0], slots).render())
    positions = [
        rendered.index(name)
        for name in (
            "Search slot",
            "Draft slot",
            "Publish slot",
            "caller-separator",
            "theme-toggle",
            "Help slot",
            "Notifications slot",
        )
    ]
    assert positions == sorted(positions)
    assert "caller-separator" not in str(_shell_header(V2.pages[0], HeaderSlots()).render())
    flush = str(frame("studio", lambda: rx.text("Body"), registry=V2, flush=True).render())
    default = str(frame("overview", lambda: rx.text("Body"), registry=V2).render())
    assert flush.count("caller-content-flush") == default.count("caller-content-flush") + 1


def test_the_bell_follows_help_and_needs_the_session_field_and_the_v2_shell():
    import reflex as rx

    from management_app.components.frame import FRAME_CODE, frame
    from management_app.page_registry import LEGACY, V2

    console = str(frame("overview", lambda: rx.text("Body"), registry=V2).render())
    gated = console.index("has_notifications")
    assert console.index("CallerKeyboardHelp") < gated < console.index("CallerNotificationBell")
    assert 'when === "has_notifications") shown = !!session?.notifications' in FRAME_CODE
    older = str(frame("communities", lambda: rx.text("Body"), registry=LEGACY).render())
    assert "Notification" not in older


def test_only_a_narrow_header_with_the_bell_shortens_the_page_name():
    from management_app.components.frame import SHELL_CSS
    from management_app.components.notifications import BELL_CSS
    from management_app.theme import NARROW_BREAKPOINT_PX
    from tests.unit.test_theme_css import block, declarations

    narrow = f"@media (width < {NARROW_BREAKPOINT_PX}px)"
    name = ".caller-breadcrumb [aria-current]"
    assert name not in block(SHELL_CSS, narrow)
    assert declarations(block(SHELL_CSS, name))["flex"] == "none"
    with_bell = block(block(BELL_CSS, narrow), f".caller-topbar:has(.caller-bell) {name}")
    assert declarations(with_bell)["text-overflow"] == "ellipsis"


def test_only_the_v2_studio_page_uses_the_studio_canvas():
    from management_app.management_app import export_app
    from management_app.page_registry import LEGACY, V2

    legacy = export_app(registry=LEGACY)._unevaluated_pages["communities"].component()
    studio = export_app(registry=V2)._unevaluated_pages["studio"].component()
    assert "CallerStudioCanvas" not in str(legacy.render())
    assert "caller-content-flush" not in str(legacy.render())
    assert "CallerStudioCanvas" in str(studio.render())
    assert "caller-content-flush" in str(studio.render())


def test_the_management_api_is_titled_allegro_management():
    from management_app.health import create_health_api
    from management_app.settings import Settings

    assert create_health_api(Settings()).title == "Allegro Management"


# Feature 117 (FR-006, FR-007): the top-bar theme button (contracts/theme-tokens.md).
def _theme_toggle() -> dict:
    from management_app.components.theme_toggle import theme_toggle

    return theme_toggle().render()


def _branches(rendered: dict) -> tuple[str, str]:
    """The (light, dark) icon names of the button's colour-mode condition."""
    (cond,) = rendered["children"][0]["children"]
    assert cond["cond_state"] == '(resolvedColorMode?.valueOf?.() === "light"?.valueOf?.())'
    return (
        cond["true_value"]["children"][0]["name"],
        cond["false_value"]["children"][0]["name"],
    )


def test_theme_toggle_is_a_ghost_icon_button_of_34_px():
    rendered = _theme_toggle()
    props = rendered["props"]
    assert rendered["name"] == "RadixThemesIconButton"
    assert '"data-testid":"theme-toggle"' in props
    assert 'variant:"ghost"' in props
    css = next(prop for prop in props if prop.startswith("css:"))
    assert '["width"] : "34px"' in css and '["height"] : "34px"' in css


def test_theme_toggle_shows_the_moon_in_light_and_the_sun_in_dark():
    assert _branches(_theme_toggle()) == ("LucideMoon", "LucideSun")


def test_theme_toggle_names_the_action_not_the_state():
    props = _theme_toggle()["props"]
    light_first = (
        '((resolvedColorMode?.valueOf?.() === "light"?.valueOf?.())'
        ' ? "Switch to dark theme" : "Switch to light theme")'
    )
    assert '"aria-label":' + light_first in props
    assert "title:" + light_first in props


def test_theme_toggle_switches_on_the_client_without_a_server_event():
    props = _theme_toggle()["props"]
    (click,) = [prop for prop in props if prop.startswith("onClick:")]
    assert click == "onClick:((_e) => (toggleColorMode(_e)))"
    assert "addEvents" not in click and "Event(" not in click


def test_theme_toggle_sits_directly_before_the_profile_trigger():
    from management_app.components.frame import _top_bar

    children = [str(child.render()) for child in _top_bar("dashboard").children]
    (index,) = [i for i, child in enumerate(children) if "theme-toggle" in child]
    assert "CallerSessionGate" in children[index] and '"allowed"' in children[index]
    assert "open-profile" in children[index + 1]
    assert all("open-profile" not in child for child in children[: index + 1])


def test_a_fault_in_the_v2_canvas_data_cannot_reach_the_legacy_editor(
    monkeypatch, configuration_graph
):
    import reflex as rx

    from management_app.pages.studio import StudioState
    from management_app.services import graph_view
    from management_app.state.configuration_editor import ConfigurationEditorState
    from management_app.state.editor_draft import EditorDraft

    def values(cls):
        root = rx.State(_reflex_internal_init=True)
        state = root.get_substate(cls.get_full_name().split("."))
        state._draft = EditorDraft.from_revision(configuration_graph, '"etag-one"')
        state.authorized = True
        return state

    studio = values(StudioState)
    assert all(node["data"]["card"] for node in studio.studio_nodes) and studio.studio_paths
    assert not {"studio_nodes", "studio_paths"} & set(ConfigurationEditorState.computed_vars)

    def broken(graph):
        raise RuntimeError("synthetic")

    monkeypatch.setattr(graph_view, "cards", broken)
    monkeypatch.setattr(graph_view, "paths", broken)
    legacy = values(ConfigurationEditorState)
    assert legacy.graph_nodes and legacy.graph_edges
