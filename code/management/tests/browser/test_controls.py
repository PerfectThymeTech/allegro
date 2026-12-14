"""Shared controls in both themes on the owned browser-test host."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_theme import expect_ring, tab_to, token

pytestmark = pytest.mark.browser

USER = "controls-editor"


@pytest.fixture(scope="module")
def controls_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local"
    ) as host:
        yield host


@pytest.fixture(params=["light", "dark"])
def scheme(request):
    return request.param


@pytest.fixture
def controls_page(browser: Browser, controls_host, scheme) -> Iterator[Page]:
    with browser.new_context(
        base_url=controls_host["ui"], ignore_https_errors=True, color_scheme=scheme
    ) as context:
        login = controls_host["management"] + f"/_test/login/{USER}"
        assert context.request.get(login, params={"target": "/"}).ok
        yield context.new_page()


@pytest.fixture
def gallery(controls_page: Page) -> Page:
    response = controls_page.goto("/gallery", wait_until="networkidle")
    assert response is not None and response.ok
    expect(controls_page.get_by_role("heading", name="Component gallery", level=1)).to_be_visible()
    return controls_page


def test_signed_in_fixture_switches_theme(controls_page: Page, scheme):
    controls_page.goto("/", wait_until="networkidle")
    expect(controls_page.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()
    expect(controls_page.get_by_test_id("control-styles")).to_have_count(0)
    root = controls_page.locator("html")
    expect(root).to_have_css("color-scheme", scheme)

    other = "dark" if scheme == "light" else "light"
    controls_page.get_by_role("button", name=f"Switch to {other} theme", exact=True).click()
    expect(root).to_have_css("color-scheme", other)
    expect(controls_page.get_by_role("button", name=f"Switch to {scheme} theme")).to_be_visible()


def test_gallery_switches_theme_without_reloading(gallery: Page, scheme):
    title = "Actions and form controls"
    section = gallery.get_by_role("region", name=title, exact=True)
    expect(section.get_by_role("heading", name=title, level=2)).to_be_visible()
    expect(section).to_have_css("color", token(gallery, "fg"))
    expect(gallery.get_by_test_id("control-styles")).to_have_count(1)
    root = gallery.locator("html")
    expect(root).to_have_css("color-scheme", scheme)
    toggle = gallery.get_by_test_id("theme-toggle")
    expect(toggle).to_have_count(1)
    other = "dark" if scheme == "light" else "light"
    expect(toggle).to_have_accessible_name(f"Switch to {other} theme")
    gallery.keyboard.press("Tab")
    expect(toggle).to_be_focused()
    expect_ring(gallery)
    gallery.evaluate("window.__galleryLoaded = true")
    gallery.keyboard.press("Enter")
    expect(root).to_have_css("color-scheme", other)
    expect(toggle).to_have_accessible_name(f"Switch to {scheme} theme")
    expect(toggle).to_be_focused()
    expect_ring(gallery)
    expect(section).to_have_css("color", token(gallery, "fg"))
    assert gallery.evaluate("window.__galleryLoaded === true")


@pytest.fixture
def actions(gallery: Page) -> Locator:
    group = gallery.get_by_role("group", name="Buttons", exact=True)
    expect(group).to_be_visible()
    return group


def expect_styles(element: Locator, **styles: str) -> None:
    for prop, value in styles.items():
        expect(element).to_have_css(prop.replace("_", "-"), value)


def test_button_variants(gallery: Page, actions: Locator):
    default = actions.get_by_role("button", name="Default", exact=True)
    expect_styles(
        default,
        height="34px",
        padding="0px 13px",
        border_radius="9px",
        font_size="13px",
        font_weight="600",
        color=token(gallery, "fg"),
        background_color=token(gallery, "surface-2"),
        border=f"1px solid {token(gallery, 'line')}",
    )
    default.hover()
    expect(default).to_have_css("border-color", token(gallery, "line-strong"))
    primary = actions.get_by_role("button", name="Primary", exact=True)
    expect_styles(primary, color=token(gallery, "on-btn"), border_width="0px")
    assert primary.evaluate("""el => {
        const probe = document.createElement("div");
        probe.style.background = "var(--btn)";
        probe.style.boxShadow = "var(--btn-shadow)";
        el.after(probe);
        const matches = ["backgroundImage", "boxShadow"].every(key =>
            getComputedStyle(el)[key] === getComputedStyle(probe)[key] &&
            getComputedStyle(el)[key] !== "none");
        probe.remove();
        return matches;
    }""")
    ghost = actions.get_by_role("button", name="Ghost", exact=True)
    expect_styles(ghost, color=token(gallery, "fg-2"), background_color="rgba(0, 0, 0, 0)")
    ghost.hover()
    expect(ghost).to_have_css("background-color", token(gallery, "hover"))
    danger = actions.get_by_role("button", name="End", exact=True)
    expect_styles(
        danger,
        color=token(gallery, "danger-ink"),
        background_color=token(gallery, "danger-soft"),
        border_color=token(gallery, "danger-line"),
    )
    expect_styles(danger.locator('svg[aria-hidden="true"]'), width="14px", height="14px")
    expect_styles(
        actions.get_by_role("button", name="Small", exact=True),
        height="28px",
        font_size="12.5px",
        border_radius="7px",
    )
    wide = actions.get_by_role("button", name="Wide", exact=True)
    expect_styles(wide, height="40px", font_size="14px")
    assert wide.evaluate("el => el.offsetWidth === el.parentElement.clientWidth")
    for name, size in (("Copy conversation id", "34px"), ("Mute replies", "28px")):
        icon = actions.get_by_role("button", name=name)
        expect_styles(icon, height=size, width=size)
        expect(icon.locator("svg")).to_have_attribute("aria-hidden", "true")


def test_icon_tooltip_by_keyboard_and_pointer(gallery: Page, actions: Locator):
    name = "Copy conversation id"
    icon = actions.get_by_role("button", name=name)
    tooltip = gallery.get_by_role("tooltip", name=name)
    tab_to(gallery, icon)
    expect_ring(gallery)
    expect(tooltip).to_be_visible()
    gallery.keyboard.press("Escape")
    expect(tooltip).to_have_count(0)
    expect(icon).to_be_focused()
    gallery.keyboard.press("Tab")
    icon.hover()
    expect(tooltip).to_be_visible()
    gallery.get_by_text(name, exact=True).filter(visible=True).first.hover()
    expect(tooltip).to_be_visible()
    gallery.keyboard.press("Escape")
    expect(tooltip).to_have_count(0)


def test_enabled_actions_and_link(gallery: Page, actions: Locator):
    count = actions.get_by_test_id("activations")
    for i, name in enumerate(
        (
            "Default",
            "Primary",
            "Ghost",
            "Small",
            "End",
            "Wide",
            "Copy conversation id",
            "Mute replies",
        ),
        start=1,
    ):
        action = actions.get_by_role("button", name=name, exact=True)
        action.click()
        expect(count).to_have_text(f"Activations: {2 * i - 1}")
        action.press("Enter" if i % 2 else "Space")
        expect(count).to_have_text(f"Activations: {2 * i}")
    link = actions.get_by_role("link", name="Dashboard", exact=True)
    expect(link).to_have_attribute("href", "/")
    tab_to(gallery, link)
    expect_ring(gallery)
    gallery.keyboard.press("Enter")
    expect(gallery.get_by_role("heading", name="Welcome to Allegro")).to_be_visible()


def try_inert_pointer(page: Page, control: Locator) -> None:
    control.hover()
    box = control.bounding_box()
    assert box
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def test_unavailable_actions(gallery: Page, actions: Locator):
    original_url = gallery.url
    link = actions.get_by_role("link", name="Disabled link")
    assert link.get_attribute("href") is None
    for item in (
        actions.get_by_role("button", name="Disabled", exact=True),
        link,
        actions.get_by_role("button", name="Busy", exact=True),
    ):
        expect(item).to_be_disabled()
        try_inert_pointer(gallery, item)
        expect_styles(
            item,
            color=token(gallery, "fg-subtle"),
            background_color=token(gallery, "surface-3"),
            border_color=token(gallery, "line"),
            cursor="not-allowed",
            box_shadow="none",
            background_image="none",
        )
        assert item.evaluate("el => el.disabled || el.tabIndex === -1")
        if item.evaluate("el => el === document.activeElement"):
            for key in ("Enter", "Space"):
                gallery.keyboard.press(key)
        expect(actions.get_by_test_id("activations")).to_have_text("Activations: 0")
        assert gallery.url == original_url
    tab_to(gallery, actions.get_by_role("button", name="Wide", exact=True))
    gallery.keyboard.press("Tab")
    expect(actions.get_by_role("button", name="Run checks")).to_be_focused()


def test_long_labels_remain_readable_on_narrow_screens(gallery: Page, actions: Locator):
    gallery.set_viewport_size({"width": 320, "height": 800})
    button = actions.get_by_role("button", name="Preview the full prompt", exact=False)
    chip = gallery.get_by_text("Waiting for confirmation from the delegated agent", exact=True)
    expect(button).to_have_css("height", "34px")
    expect(chip).to_have_css("height", "22px")
    assert gallery.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for label in (button, chip):
        assert label.evaluate("""el => {
            if (el.scrollWidth <= el.clientWidth) return true;
            if (getComputedStyle(el).overflowX !== "auto") return false;
            el.scrollLeft = el.scrollWidth;
            return el.scrollLeft + el.clientWidth >= el.scrollWidth - 1;
        }""")
    tab_to(gallery, button)
    gallery.keyboard.press("Tab")
    assert not gallery.get_by_role("group", name="Chips, badges and dots").evaluate(
        "group => group.contains(document.activeElement)"
    )


def test_busy_guards_activation_without_moving_focus(gallery: Page, actions: Locator):
    run = actions.get_by_role("button", name="Run checks", exact=True)
    count = actions.get_by_test_id("activations")
    tab_to(gallery, run)
    width = run.evaluate("el => el.getBoundingClientRect().width")
    actions.evaluate("""group => {
        window.workingUpdates = [];
        new MutationObserver(records => {
            for (const record of records) {
                const target = record.target.parentElement.closest('[aria-live="polite"]')
                    || record.target.closest?.('[aria-live="polite"]');
                if (target?.textContent === 'Working') window.workingUpdates.push('Working');
            }
        }).observe(group, {subtree: true, childList: true, characterData: true});
    }""")
    for attempt in (1, 2):
        gallery.keyboard.press("Enter")
        expect(run).to_be_disabled()
        expect(run).to_be_focused()
        expect(run.locator("svg.lucide-loader-circle")).to_be_visible()
        assert run.evaluate("el => el.getBoundingClientRect().width") == width
        gallery.keyboard.press("Space")
        gallery.keyboard.press("Enter")
        try_inert_pointer(gallery, run)
        expect(count).to_have_text(f"Activations: {attempt}")
        expect(run).to_be_enabled()
        expect(run).to_be_focused()
        expect(run.locator("svg.lucide-play")).to_be_visible()
        assert run.evaluate("el => el.getBoundingClientRect().width") == width
        assert gallery.evaluate("window.workingUpdates") == ["Working"] * attempt


def test_chips_badges_and_status(gallery: Page):
    group = gallery.get_by_role("group", name="Chips, badges and dots")
    expect(group).to_be_visible()
    for family in (
        "default",
        "voice",
        "text",
        "agent",
        "warn",
        "danger",
        "ok",
        "tool",
        "draft",
        "gating",
    ):
        chip = group.get_by_text(family.title(), exact=True)
        ink = {"gating": "ok", "draft": "text"}.get(family, family)
        expect_styles(
            chip,
            height="22px",
            padding="0px 8px",
            border_radius="99px",
            font_size="11.5px",
            font_weight="600",
            color=token(gallery, "fg-2" if family == "default" else f"{ink}-ink"),
        )
        fill = token(gallery, "chip-bg" if family == "default" else f"{ink}-soft")
        expect(chip).to_have_css(
            "background-color", "rgba(0, 0, 0, 0)" if family == "draft" else fill
        )
        if family == "tool":
            expect(chip).to_have_css("border-width", "0px")
        else:
            border = token(gallery, "line" if family == "default" else f"{ink}-line")
            expect_styles(
                chip, border_color=border, border_style="dashed" if family == "draft" else "solid"
            )
    shield = group.get_by_text("Gating", exact=True).locator("svg.lucide-shield")
    expect_styles(shield, width="12px", height="12px")
    expect(shield).to_have_attribute("aria-hidden", "true")
    expect_styles(group.get_by_text("Small chip"), height="18px", font_size="10.5px")
    for label, family in (
        ("8", None),
        ("3 live", "ok"),
        ("2 warnings", "warn"),
        ("5 passed", "ok"),
        ("1 draft", "text"),
    ):
        badge = group.get_by_text(label, exact=True)
        expect_styles(
            badge,
            height="19px",
            border_radius="99px",
            font_size="11px",
            font_weight="700",
            color=token(gallery, f"{family}-ink" if family else "fg-muted"),
            background_color=token(gallery, f"{family}-soft" if family else "chip-bg"),
        )
    for label, size in (
        ("Idle", "8px"),
        ("Live", "8px"),
        ("Changed in draft", "8px"),
        ("3 live", "6px"),
    ):
        state = group.get_by_text(label, exact=True)
        dot = state.locator('[aria-hidden="true"]')
        color = (
            token(gallery, "ok")
            if label == "Live"
            else state.evaluate("el => getComputedStyle(el).color")
        )
        expect_styles(dot, width=size, height=size, background_color=color)
        if label == "Live":
            assert dot.evaluate("el => getComputedStyle(el, '::after').animationDuration") == "2s"
    expect(group.locator('button, a, [tabindex]:not([tabindex="-1"])')).to_have_count(0)
