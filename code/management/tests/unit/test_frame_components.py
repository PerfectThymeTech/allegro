"""Route table, sidebar order and role filtering of the authenticated frame."""

import pytest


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
    from management_app.security import allowed_pages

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


def test_every_page_title_ends_with_allegro():
    import ast
    import inspect

    from management_app import management_app

    titles = [
        node.value.value
        for node in ast.walk(ast.parse(inspect.getsource(management_app)))
        if isinstance(node, ast.keyword)
        and node.arg == "title"
        and isinstance(node.value, ast.Constant)
    ]
    assert len(titles) == 7
    assert all(title == "Allegro" or title.endswith(" | Allegro") for title in titles), titles


def test_the_management_api_is_titled_allegro_management():
    from management_app.health import create_health_api
    from management_app.settings import Settings

    assert create_health_api(Settings()).title == "Allegro Management"
