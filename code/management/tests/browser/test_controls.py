"""Shared controls in both themes on the owned browser-test host."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from tests.browser.test_configuration_editor import keyboard_reach
from tests.browser.test_theme import MOTION, expect_ring, tab_to, token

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
    display = gallery.get_by_role("region", name="Layout and data display", exact=True)
    expect(display).to_be_visible()
    expect(gallery.get_by_role("heading", level=1)).to_have_count(1)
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
    expect(display).to_have_css("color-scheme", other)
    expect(toggle).to_have_accessible_name(f"Switch to {scheme} theme")
    expect(toggle).to_be_focused()
    expect_ring(gallery)
    expect(section).to_have_css("color", token(gallery, "fg"))
    assert gallery.evaluate("window.__galleryLoaded === true")
    editor = section.get_by_role("textbox", name="Display name")
    tab_to(gallery, editor, limit=80)
    gallery.keyboard.press("Control+a")
    gallery.keyboard.type("Unsaved change")
    expect(editor).to_have_value("Unsaved change")
    toggle.click()
    expect(root).to_have_css("color-scheme", scheme)
    expect(editor).to_have_value("Unsaved change")
    expect(editor).to_have_css("background-color", token(gallery, "surface-2"))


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
    activations = 0
    for name, key in (("Hover", "Enter"), ("Focus", "Space")):
        tab_to(gallery, actions.get_by_role("button", name=name, exact=True))
        gallery.keyboard.press(key)
        activations += 1
        expect(count).to_have_text(f"Activations: {activations}")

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
        activations += 1
        expect(count).to_have_text(f"Activations: {activations}")
        action.press("Enter" if i % 2 else "Space")
        activations += 1
        expect(count).to_have_text(f"Activations: {activations}")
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
    keyboard_reach(gallery, actions.get_by_role("button", name="Wide", exact=True))
    gallery.keyboard.press("Tab")
    expect(actions.get_by_role("button", name="Run checks")).to_be_focused()


def test_long_labels_remain_readable_on_narrow_screens(gallery: Page, actions: Locator):
    action_name = "Preview the full prompt and all handover instructions"
    chip_text = "Waiting for confirmation from the delegated agent"
    button = actions.get_by_role("button", name=action_name, exact=True)
    chip = gallery.locator(".allegro-chip").filter(has_text=chip_text)
    captions = gallery.locator(".allegro-full-label")
    expect(captions).to_have_count(0)
    gallery.set_viewport_size({"width": 320, "height": 800})
    tab_to(gallery, button)
    expect_ring(gallery)
    expect(button).to_have_css("height", "34px")
    expect(chip).to_have_css("height", "22px")
    expect(chip).to_have_text(chip_text)
    for control, text in ((button, action_name), (chip, chip_text)):
        caption = control.locator("..").locator(".allegro-full-label")
        expect(caption).to_be_visible()
        expect(caption).to_have_text(text)
        expect(caption).to_have_attribute("aria-hidden", "true")
        assert caption.evaluate("""el => el.scrollWidth <= el.clientWidth &&
            el.scrollHeight <= el.clientHeight && el.getBoundingClientRect().left >= 0 &&
            el.getBoundingClientRect().right <= innerWidth""")
    assert gallery.evaluate("document.documentElement.scrollWidth <= innerWidth")
    gallery.keyboard.press("Enter")
    expect(actions.get_by_test_id("activations")).to_have_text("Activations: 1")
    gallery.keyboard.press("Tab")
    expect(gallery.get_by_role("button", name="Day", exact=True)).to_be_focused()
    gallery.set_viewport_size({"width": 1280, "height": 800})
    expect(captions).to_have_count(0)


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
        expect(run.locator('svg[viewBox="0 0 24 24"] path[fill="currentColor"]')).to_be_visible()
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
    shield = group.get_by_text("Gating", exact=True).locator("svg")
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


@pytest.fixture
def fields(gallery: Page) -> Locator:
    group = gallery.get_by_role("group", name="Fields, inputs, select trigger and textareas")
    expect(group).to_be_visible()
    return group


def test_field_associations_and_input(gallery: Page, fields: Locator):
    alias = fields.get_by_role("textbox", name="Display name", exact=True)
    label = fields.locator('label[for="alias"]')
    expect_styles(label, color=token(gallery, "fg-2"), font_size="12.5px", font_weight="600")
    expect(alias).to_have_accessible_description("Optional Shown to editors")
    row = label.locator("..")
    expect(row.get_by_text("Default", exact=True)).to_be_visible()
    note = row.locator("#alias-note")
    expect_styles(note, font_size="11.5px", color=token(gallery, "fg-subtle"))
    assert note.evaluate("""el => el.parentElement.getBoundingClientRect().right
        - el.getBoundingClientRect().right < 1""")
    hint = fields.locator("#alias-hint")
    expect_styles(hint, font_size="12px", color=token(gallery, "fg-subtle"))
    expect(hint.locator('svg[aria-hidden="true"]')).to_be_visible()
    expect(alias.locator("..").locator('svg[aria-hidden="true"]')).to_be_visible()
    expect_styles(
        alias,
        border_radius="8px",
        font_size="13px",
        padding_top="7px",
        padding_right="10px",
        background_color=token(gallery, "surface-2"),
        border_color=token(gallery, "control-line"),
    )
    assert alias.evaluate("el => el.offsetHeight >= 34")
    label.click()
    expect(alias).to_be_focused()
    expect_ring(gallery)
    invalid = fields.get_by_role("textbox", name="Invalid input")
    expect(invalid).to_have_accessible_description("Choose another name.")
    tab_to(gallery, invalid)
    gallery.keyboard.press("End")
    gallery.keyboard.type("!")
    expect(invalid).to_have_value("Reserved!")
    expect(invalid).to_have_attribute("aria-invalid", "true")
    over = fields.get_by_role("textbox", name="Over limit")
    expect(over).to_have_attribute("aria-invalid", "true")
    expect(over).to_have_accessible_description("9 of 8 bytes Too long by 1 bytes.")
    tab_to(gallery, over)
    gallery.keyboard.press("End")
    gallery.keyboard.press("Backspace")
    expect(over).to_have_value("é中")
    expect(over).to_have_accessible_description("5 of 8 bytes")
    expect(over).not_to_have_attribute("aria-invalid", "true")
    gallery.keyboard.type("abc")
    expect(over).to_have_value("é中abc")
    expect(over).to_have_accessible_description("8 of 8 bytes")
    expect(over).not_to_have_attribute("aria-invalid", "true")
    ids = fields.locator("[id]").evaluate_all("els => els.map(el => el.id)")
    assert len(set(ids)) == len(ids)
    for control in fields.get_by_role("textbox").all():
        assert control.evaluate("""el => el.labels.length === 1 &&
            (el.getAttribute("aria-describedby") || "").split(" ").filter(Boolean)
              .every(id => id.startsWith(el.id + "-") && document.getElementById(id))""")


def test_field_textarea_modes_and_growth(gallery: Page, fields: Locator):
    for name, size, line_height, family in (
        ("Prompt addition", "12.5px", "20px", "mono"),
        ("Description", "13px", "19.5px", "font"),
    ):
        area = fields.get_by_role("textbox", name=name, exact=True)
        expect_styles(
            area,
            font_size=size,
            line_height=line_height,
            border_radius="9px",
            padding="10px 12px",
            background_color=token(gallery, "code-bg"),
            color=token(gallery, "fg-2"),
            border_color=token(gallery, "control-line"),
        )
        assert area.evaluate(
            """(el, family) => {
            const probe = document.createElement("span");
            probe.style.fontFamily = `var(--${family})`;
            el.after(probe);
            const same = getComputedStyle(el).fontFamily === getComputedStyle(probe).fontFamily;
            probe.remove();
            return same;
        }""",
            family,
        )
        tab_to(gallery, area, limit=80)
        gallery.keyboard.press("Control+a")
        gallery.keyboard.type("one")
        expect(area).to_have_value("one")
        small = area.evaluate("el => el.offsetHeight")
        area.fill("one\ntwo\nthree\nfour")
        assert small < area.evaluate("el => el.offsetHeight") < 160
        area.fill("line\n" * 50)
        expect(area).to_have_value("line\n" * 50)
        expect_styles(area, height="160px", overflow_y="auto")
        assert area.evaluate("el => el.scrollHeight > el.clientHeight")
        area.fill("one")
        assert area.evaluate("el => el.offsetHeight") == small
    readonly = fields.get_by_role("textbox", name="Published prompt")
    expect(readonly).to_be_enabled()
    expect(readonly).not_to_be_editable()
    readonly.press("a")
    expect(readonly).to_have_value("First line\nSecond line")
    for name in ("Disabled input", "Disabled textarea"):
        disabled = fields.get_by_role("textbox", name=name)
        expect(disabled).to_be_disabled()
        expect(disabled).to_have_value("Unavailable")
        expect_styles(
            disabled,
            color=token(gallery, "fg-subtle"),
            background_color=token(gallery, "surface-3"),
            cursor="not-allowed",
        )


@pytest.fixture(params=["pointer", "keyboard"])
def activate(gallery: Page, request):
    def perform(target: Locator, key: str):
        if request.param == "keyboard":
            tab_to(gallery, target, limit=80)
            gallery.keyboard.press(key)
        else:
            target.click()
        expect(target).to_be_focused()

    return perform


def test_field_owner_error_survives_length_recovery(gallery: Page, fields: Locator, activate):
    area = fields.get_by_role("textbox", name="Prompt addition")
    tab_to(gallery, area, limit=80)
    gallery.keyboard.press("Control+a")
    gallery.keyboard.type("Still editing")
    activate(fields.get_by_role("button", name="Simulate rejection"), "Enter")
    message = "This prompt needs review."
    error = fields.get_by_text(message, exact=True)
    expect(error).to_be_visible()
    expect(error).to_have_css("color", token(gallery, "danger-ink"))
    expect(area).to_have_value("Still editing")
    expect(area).to_have_attribute("aria-invalid", "true")
    expect(area).to_have_css("border-color", token(gallery, "danger"))
    assert error.get_attribute("id") in area.get_attribute("aria-describedby").split()
    area.fill("a" * 4098)
    expect(fields.locator("#prompt-overflow")).to_have_text("Too long by 2 bytes.")
    gallery.keyboard.press("Control+a")
    gallery.keyboard.type("Now shorter")
    expect(area).to_have_value("Now shorter")
    expect(fields.locator("#prompt-overflow")).to_have_count(0)
    expect(fields.locator("#prompt-counter")).to_have_text("11 of 4,096 bytes")
    expect(error).to_be_visible()
    expect(area).to_have_attribute("aria-invalid", "true")
    activate(fields.get_by_role("button", name="Clear rejection"), "Space")
    expect(error).to_have_count(0)
    expect(area).not_to_have_attribute("aria-invalid", "true")
    expect(area).to_have_value("Now shorter")


def test_field_text_stays_local_and_inert(controls_page: Page, controls_host):
    page = controls_page
    marker = "synthetic-field-marker-123"
    sample = f'<strong id="{marker}">plain text</strong> & é中😀\n'
    observed = []
    page.on("console", lambda msg: observed.append(msg.text))
    page.on("pageerror", lambda error: observed.append(str(error)))
    page.on("request", lambda req: observed.append(req.url + (req.post_data or "")))
    page.on("websocket", lambda ws: ws.on("framesent", lambda data: observed.append(str(data))))
    page.goto("/gallery", wait_until="networkidle")
    area = page.get_by_role("textbox", name="Prompt addition")
    area.fill(sample)
    expect(area).to_have_value(sample)
    expect(page.get_by_test_id("owner-preview")).to_have_js_property("textContent", sample)
    expect(page.locator(f"#{marker}")).to_have_count(0)
    page.get_by_test_id("theme-toggle").click()
    expect(area).to_have_value(sample)
    observed.append(page.evaluate("JSON.stringify([localStorage, sessionStorage])"))
    observed.append(Path(controls_host["log"]).read_text(encoding="utf-8", errors="replace"))
    assert not any(marker in entry for entry in observed)


def test_byte_feedback_boundaries_and_latency(gallery: Page, fields: Locator):
    prompt = fields.get_by_role("textbox", name="Prompt addition")
    counter = fields.locator("#prompt-counter")
    overflow = fields.locator("#prompt-overflow")
    expect(counter).to_have_text("10 of 4,096 bytes")
    expect(fields.get_by_text("1,760 of 12,288 bytes", exact=True)).to_be_visible()
    assert "prompt-counter" in prompt.get_attribute("aria-describedby").split()
    assert not counter.evaluate("el => el.closest('[aria-live], [role=status], [role=alert]')")
    prompt.evaluate("""el => {
        const counter = document.getElementById("prompt-counter");
        const live = document.getElementById("prompt-announcement");
        window.timings = [];
        window.announcements = [];
        el.addEventListener("input", () => {
            const start = performance.now();
            const observer = new MutationObserver(() => {
                window.timings.push(performance.now() - start);
                observer.disconnect();
            });
            observer.observe(counter, {subtree: true, characterData: true, childList: true});
        }, true);
        new MutationObserver(() => {
            if (live.textContent) window.announcements.push(live.textContent);
        }).observe(live, {subtree: true, characterData: true, childList: true});
    }""")
    expect(fields.locator("#prompt-announcement")).to_have_attribute("aria-live", "polite")
    edits = 0
    messages = []

    def check(value: str):
        nonlocal edits
        edits += 1
        count = len(value.encode("utf-8"))
        expect(counter).to_have_text(f"{count:,} of 4,096 bytes")
        times = gallery.evaluate("window.timings")
        assert len(times) == edits
        assert 0 <= times[-1] <= 100
        expect(prompt).to_have_value(value)
        expect(fields.get_by_test_id("owner-preview")).to_have_js_property("textContent", value)
        if count > 4096:
            expect(counter).to_have_css("color", token(gallery, "danger-ink"))
            expect(prompt).to_have_attribute("aria-invalid", "true")
            expect(prompt).to_have_css("border-color", token(gallery, "danger"))
            expect(overflow).to_have_text(f"Too long by {count - 4096} bytes.")
            expect(overflow).to_have_css("color", token(gallery, "danger-ink"))
            assert "prompt-overflow" in prompt.get_attribute("aria-describedby").split()
        else:
            color = "warn-ink" if count >= 3687 else "fg-subtle"
            expect(counter).to_have_css("color", token(gallery, color))
            expect(prompt).not_to_have_attribute("aria-invalid", "true")
            expect(overflow).to_have_count(0)
            assert "prompt-overflow" not in prompt.get_attribute("aria-describedby").split()
        assert gallery.evaluate("window.announcements") == messages

    prompt.fill("")
    check("")
    value = ""
    for part in ("a", "é", "中", "👩‍💻", "\n"):
        if part == "\n":
            prompt.press("Enter")
        else:
            gallery.keyboard.insert_text(part)
        value += part
        check(value)
    for count in (3686, 3687, 3688, 4095, 4096, 4097, 4098, 4096, 3687, 3686):
        if count == 4097:
            messages.append("Too long by 1 bytes.")
        text = "é" + "a" * (count - 2)
        prompt.fill(text)
        check(text)

    large = "中😀" * 1200
    source = fields.get_by_role("textbox", name="Description", exact=True)
    source.fill(large)
    source.press("Control+a")
    source.press("Control+c")
    prompt.press("Control+a")
    prompt.press("Control+v")
    messages.append("Too long by 4304 bytes.")
    check(large)
    reset = fields.get_by_role("button", name="Reset prompt", exact=True)
    tab_to(gallery, reset)
    expect_ring(gallery)
    gallery.keyboard.press("Enter")
    expect(reset).to_be_focused()
    expect(prompt).to_have_value("é中😀\n")
    expect(counter).to_have_text("10 of 4,096 bytes")
    expect(prompt).not_to_have_attribute("aria-invalid", "true")
    expect(overflow).to_have_count(0)
    expect(fields.locator("#prompt-announcement")).to_be_empty()
    expect(source).to_have_value(large)
    assert gallery.evaluate("window.announcements") == messages


def test_delayed_owner_replies_and_explicit_resets(gallery: Page):
    tab_to(gallery, gallery.get_by_text("Delayed owner replies", exact=True), limit=80)
    gallery.keyboard.press("Enter")
    prompt = gallery.get_by_role("textbox", name="Delayed prompt")
    counter = gallery.locator("#delayed-prompt-counter")
    slider = gallery.get_by_role("slider", name="Delayed timeout")
    count = gallery.get_by_role("group", name="Delayed count")
    live = count.locator('[aria-live="polite"]')
    less = count.get_by_role("button", name="Decrease delayed count")

    def send(name):
        tab_to(gallery, gallery.get_by_role("button", name=name, exact=True))
        gallery.keyboard.press("Enter")

    def edit(key):
        keyboard_reach(gallery, prompt)
        gallery.keyboard.press("End")
        gallery.keyboard.press(key)
        tab_to(gallery, slider)
        gallery.keyboard.press("ArrowRight")
        tab_to(gallery, less)
        gallery.keyboard.press("Enter")

    def check(text, seconds, number):
        expect(prompt).to_have_value(text)
        expect(counter).to_have_text(f"{len(text)} of 1 bytes")
        if len(text) > 1:
            expect(prompt).to_have_attribute("aria-invalid", "true")
            expect(gallery.locator("#delayed-prompt-overflow")).to_have_text(
                f"Too long by {len(text) - 1} bytes."
            )
        else:
            expect(prompt).not_to_have_attribute("aria-invalid", "true")
            expect(gallery.locator("#delayed-prompt-overflow")).to_have_count(0)
        expect(slider).to_have_value(str(seconds))
        expect(slider).to_have_attribute("aria-valuetext", f"{seconds} seconds")
        expect(live).to_have_text(str(number))

    edit("a")
    check("a", 50, 4)
    send("Hold first reply")
    edit("b")
    check("ab", 55, 3)
    send("Deliver held reply")
    reply = gallery.get_by_test_id("delayed-reply")
    expect(reply).to_have_text("a / 50 / 4")
    check("ab", 55, 3)
    edit("c")
    check("abc", 60, 2)
    pending = gallery.get_by_test_id("delayed-pending")
    expect(pending).to_have_text("abc / 60 / 2")
    expect(pending).to_have_attribute("data-edit", "3")
    expect(pending).to_have_attribute("data-reset", "0")
    expect(less).to_be_disabled()
    send("Reset to held values")
    check("a", 50, 4)
    expect(less).to_be_enabled()
    send("Deliver latest reply")
    expect(reply).to_have_text("abc / 60 / 2")
    check("a", 50, 4)
    edit("d")
    check("ad", 55, 3)
    expect(pending).to_have_text("ad / 55 / 3")
    expect(pending).to_have_attribute("data-edit", "1")
    expect(pending).to_have_attribute("data-reset", "1")
    tab_to(gallery, count.get_by_role("button", name="Increase delayed count"))
    gallery.keyboard.press("Space")
    expect(live).to_have_text("4")
    expect(pending).to_have_text("ad / 55 / 4")


def test_segmented_single_pressed(gallery: Page):
    group = gallery.get_by_role("group", name="Time range", exact=True)
    expect_styles(
        group,
        padding="3px",
        border_radius="9px",
        background_color=token(gallery, "surface-2"),
        border_color=token(gallery, "control-line"),
    )
    day = group.get_by_role("button", name="Day")
    week = group.get_by_role("button", name="Week")
    long_label = "All conversations since the previous release"
    all_time = group.get_by_role("button", name=long_label)
    expect_styles(
        week,
        height="26px",
        border_radius="6px",
        font_size="12.5px",
        font_weight="600",
        color=token(gallery, "fg-muted"),
    )
    expect_styles(day.locator("svg"), width="13px", height="13px")
    expect(group.get_by_role("button", name="Month")).to_be_disabled()
    tab_to(gallery, day)
    for key, target, value in (
        ("Tab", week, "day"),
        ("Enter", week, "week"),
        ("Enter", week, "week"),
        ("Tab", all_time, "week"),
        ("Space", all_time, "all"),
        ("Shift+Tab", week, "all"),
        ("Shift+Tab", day, "all"),
        ("Space", day, "day"),
        ("click", week, "week"),
    ):
        if key == "click":
            target.click()
        else:
            gallery.keyboard.press(key)
            expect_ring(gallery)
        expect(target).to_be_focused()
        pressed = group.get_by_role("button", pressed=True)
        expect(pressed).to_have_count(1)
        expect(pressed).to_have_accessible_name(long_label if value == "all" else value.title())
        expect_styles(
            pressed, color=token(gallery, "fg"), background_color=token(gallery, "surface")
        )
        assert "inset" in pressed.evaluate("el => getComputedStyle(el).boxShadow")
        expect(gallery.get_by_test_id("range-owner")).to_have_text(value)


def test_tab_navigation(gallery: Page):
    group = gallery.get_by_role("tablist", name="Agent settings")
    first = group.get_by_role("tab", name="Instructions")
    expect_styles(group, border_bottom=f"1px solid {token(gallery, 'line')}")
    expect_styles(
        first, height="38px", font_size="13px", font_weight="600", color=token(gallery, "fg")
    )
    expect(group.get_by_role("tab", name="Handovers")).to_be_disabled()
    expect(group.get_by_role("tab", name="Tools")).to_have_css("color", token(gallery, "fg-muted"))
    tab_to(gallery, first)
    for key, name in (
        ("ArrowLeft", "History"),
        ("ArrowRight", "Instructions"),
        ("ArrowRight", "Tools"),
        ("Home", "Instructions"),
        ("End", "History"),
        ("ArrowLeft", "Tools"),
    ):
        gallery.keyboard.press(key)
        current = group.get_by_role("tab", name=name, selected=True)
        expect(current).to_be_focused()
        expect_ring(gallery)
        assert current.evaluate("el => el.scrollWidth <= el.clientWidth")
        expect(current).to_have_attribute("tabindex", "0")
        expect(group.locator('[role="tab"]:not([tabindex="-1"])')).to_have_count(1)
        panel = group.locator("..").get_by_role("tabpanel", name=name, exact=True)
        expect(panel).to_be_visible()
        expect(panel).to_have_attribute("id", current.get_attribute("aria-controls"))
        expect(panel).to_have_attribute("aria-labelledby", current.get_attribute("id"))
        expect(group.locator("..").get_by_role("tabpanel")).to_have_count(1)
        gallery.keyboard.press("Tab")
        expect(panel).to_be_focused()
        gallery.keyboard.press("Shift+Tab")
        expect(current).to_be_focused()
    only = gallery.get_by_role("tablist", name="Single panel").get_by_role("tab")
    tab_to(gallery, only)
    for key in ("ArrowLeft", "ArrowRight", "Home", "End"):
        gallery.keyboard.press(key)
        expect(only).to_be_focused()
        expect(only).to_have_attribute("aria-selected", "true")


@pytest.fixture
def settings(gallery: Page) -> Locator:
    return gallery.get_by_role("group", name="Switch, slider and stepper")


def test_switch_keyboard_and_pointer(gallery: Page, settings: Locator):
    switch = settings.get_by_role("switch", name="Quiet update on delegation", exact=True)
    knob = switch.locator("span")
    expect_styles(knob, width="14px", height="14px", background_color=token(gallery, "fg-subtle"))
    assert switch.evaluate("el => el.offsetWidth >= 34 && el.offsetHeight >= 24")
    expect(switch).not_to_be_checked()
    track = """el => {
        const style = getComputedStyle(el, "::before");
        return [style.width, style.height, style.backgroundColor, style.borderColor];
    }"""
    assert switch.evaluate(track) == [
        "34px",
        "20px",
        token(gallery, "surface-3"),
        token(gallery, "control-line"),
    ]
    expect(switch.locator("..").get_by_text("Off", exact=True)).to_be_visible()
    tab_to(gallery, switch)
    expect_ring(gallery)
    start = knob.bounding_box()["x"]
    gallery.keyboard.press("Space")
    expect(switch).to_be_checked()
    assert switch.evaluate(track) == [
        "34px",
        "20px",
        token(gallery, "agent-soft"),
        token(gallery, "agent"),
    ]
    expect(switch.locator("..").get_by_text("On", exact=True)).to_be_visible()
    expect(knob).to_have_css("background-color", token(gallery, "agent"))
    assert knob.bounding_box()["x"] == pytest.approx(start + 14)
    switch.click(position={"x": 17, "y": 1})
    expect(switch).not_to_be_checked()
    expect(switch.locator("..").get_by_text("Off", exact=True)).to_be_visible()


def test_select_trigger_commit_cancel(gallery: Page, fields: Locator):
    trigger = fields.get_by_role("combobox", name="Target", exact=True)
    expect(trigger.locator(".allegro-chip")).to_have_text("Draft R14")
    expect(trigger.locator("svg:visible")).to_have_count(1)
    expect_styles(
        trigger,
        border_radius="8px",
        background_color=token(gallery, "surface-2"),
        border_color=token(gallery, "control-line"),
    )
    tab_to(gallery, trigger, limit=65)
    expect_ring(gallery)
    popup = gallery.get_by_role("listbox")
    for close in ("Escape", "Enter"):
        gallery.keyboard.press("Enter")
        expect(popup).to_be_visible()
        expect_styles(
            popup,
            border_radius="8px",
            border_color=token(gallery, "control-line"),
            background_color=token(gallery, "surface"),
        )
        draft = popup.get_by_role("option", name="Draft R14")
        live = popup.get_by_role("option", name="Live R13")
        expect(draft).to_be_focused()
        expect(draft).to_have_attribute("aria-selected", "true")
        expect(draft.locator("svg:visible")).to_have_count(1)
        expect(popup.get_by_role("option", name="Archived")).to_be_disabled()
        assert draft.bounding_box()["height"] >= 34
        for key, target in (("ArrowDown", live), ("ArrowUp", draft), ("ArrowDown", live)):
            gallery.keyboard.press(key)
            expect(target).to_be_focused()
            expect(target).to_have_css("background-color", token(gallery, "hover"))
        gallery.keyboard.press(close)
        expect(popup).to_have_count(0)
        expect(trigger).to_be_focused()
        expect(trigger).to_have_attribute("aria-expanded", "false")
        expect(trigger).to_have_text("Draft R14" if close == "Escape" else "Live R13")
    trigger.click()
    popup.get_by_role("option", name="Draft R14").click()
    expect(trigger).to_be_focused()
    expect(trigger).to_have_text("Draft R14")


def test_slider_keys_and_reset(gallery: Page, settings: Locator):
    slider = settings.get_by_role("slider", name="Idle timeout", exact=True)
    expect(slider).to_have_attribute("min", "30")
    expect(slider).to_have_attribute("max", "120")
    expect(slider).to_have_css("height", "28px")
    expect(slider).to_have_css("color", token(gallery, "voice"))
    reset = gallery.get_by_role("button", name="Reset to 47 s")

    def check(value):
        expect(slider).to_have_value(str(value))
        expect(slider).to_have_attribute("aria-valuetext", f"{value} seconds")
        expect(slider.locator("..").get_by_text(f"{value} s", exact=True)).to_be_visible()
        expect(gallery.get_by_test_id("timeout-owner")).to_have_text(str(value))

    tab_to(gallery, slider)
    expect_ring(gallery)
    check(47)
    for key, off_grid, on_grid in (
        ("ArrowRight", 50, 65),
        ("ArrowUp", 50, 65),
        ("ArrowLeft", 45, 55),
        ("ArrowDown", 45, 55),
        ("PageUp", 95, 110),
        ("PageDown", 30, 30),
        ("Home", 30, 30),
        ("End", 120, 120),
    ):
        gallery.keyboard.press(key)
        check(off_grid)
        gallery.keyboard.press("Home")
        for _ in range(6):
            gallery.keyboard.press("ArrowRight")
        check(60)
        gallery.keyboard.press(key)
        check(on_grid)
        gallery.keyboard.press("Tab")
        expect(reset).to_be_focused()
        gallery.keyboard.press("Enter")
        gallery.keyboard.press("Shift+Tab")
        expect(slider).to_be_focused()
        check(47)
    other = gallery.get_by_role("slider", name="Pass threshold")
    expect(other).to_have_css("color", token(gallery, "ok"))
    expect(other.locator("..").get_by_text("95%", exact=True)).to_be_visible()
    expect(other).to_have_attribute("aria-valuetext", "95 percent")
    tab_to(gallery, other)
    for key, expected in (
        ("ArrowLeft", 92),
        ("ArrowRight", 97),
        ("ArrowUp", 100),
        ("ArrowUp", 100),
        ("Home", 82),
        ("ArrowLeft", 82),
    ):
        gallery.keyboard.press(key)
        expect(other).to_have_value(str(expected))


def test_slider_track_click_and_drag(gallery: Page, settings: Locator):
    slider = settings.get_by_role("slider", name="Idle timeout", exact=True)
    slider.scroll_into_view_if_needed()
    box = slider.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    gallery.mouse.click(x, y)
    expect(slider).to_have_value("75")
    gallery.mouse.move(x, y)
    gallery.mouse.down()
    gallery.mouse.move(box["x"] + box["width"] - 1, y, steps=7)
    gallery.mouse.up()
    expect(slider).to_have_value("120")
    expect(gallery.get_by_test_id("timeout-owner")).to_have_text("120")
    gallery.mouse.click(box["x"] + 1, y)
    expect(slider).to_have_value("30")


def test_stepper_limits_and_focus(gallery: Page, settings: Locator):
    group = settings.get_by_role("group", name="Conversations per caller", exact=True)
    expect_styles(group, border_radius="8px", border_color=token(gallery, "control-line"))
    less = group.get_by_role("button", name="Fewer conversations")
    more = group.get_by_role("button", name="More conversations")
    for control in (less, more):
        expect_styles(control, height="28px", width="28px")
    live = group.locator('[aria-live="polite"]')
    expect(live).to_have_css("font-variant-numeric", "tabular-nums")
    expect(live).to_have_text("4")
    tab_to(gallery, less)
    gallery.keyboard.press("Enter")
    expect(live).to_have_text("3")
    expect(less).to_be_focused()
    gallery.keyboard.press("Space")
    expect(live).to_have_text("2")
    expect(less).to_be_disabled()
    expect(more).to_be_focused()
    expect_ring(gallery)
    for value in (3, 4, 5):
        gallery.keyboard.press("Enter")
        expect(live).to_have_text(str(value))
    expect(more).to_be_disabled()
    expect(less).to_be_focused()
    expect_ring(gallery)
    less.click()
    expect(live).to_have_text("4")
    expect(more).to_be_enabled()
    more.click()
    expect(live).to_have_text("5")
    expect(less).to_be_focused()


def test_key_hints_and_long_choices(gallery: Page):
    group = gallery.get_by_role("group", name="Key hints and toast")
    for label in ("Ctrl K", "Enter", "Esc", "↑"):
        hint = group.get_by_text(label, exact=True)
        expect(hint).to_have_js_property("tagName", "KBD")
        expect_styles(
            hint,
            font_size="11px",
            font_weight="600",
            padding="3px 6px",
            border_radius="5px",
            border_bottom=f"2px solid {token(gallery, 'line')}",
            color=token(gallery, "fg-muted"),
            background_color=token(gallery, "surface-2"),
        )
        assert hint.evaluate("el => el.tabIndex < 0")
    gallery.set_viewport_size({"width": 320, "height": 800})
    for role, label in (
        ("button", "All conversations since the previous release"),
        ("tab", "Conversation history and handover instructions"),
    ):
        target = gallery.get_by_role(role, name=label)
        expect(target).to_be_visible()
        assert target.evaluate("""el => el.scrollWidth <= el.clientWidth &&
            el.scrollHeight <= el.clientHeight && el.getBoundingClientRect().right <= innerWidth""")


CHECKED = "Checks run again. All services answered."
SAVED = "Sample preferences saved."


@pytest.fixture
def confirmations(gallery: Page) -> Locator:
    group = gallery.get_by_role("group", name="Key hints and toast")
    region = group.get_by_role("status")
    expect(region).to_have_count(1)
    expect(region).to_be_empty()
    expect(region).to_have_attribute("aria-live", "polite")
    expect(region).to_have_attribute("aria-atomic", "true")
    region.evaluate("""region => {
        window.toastRegion = region;
        region.toastUpdates = [];
        new MutationObserver(records => {
            for (const record of records) {
                const nodes = record.type === "characterData" ? [record.target] : record.addedNodes;
                for (const node of nodes) {
                    if (node.textContent) region.toastUpdates.push(node.textContent);
                }
            }
        }).observe(region, {subtree: true, childList: true, characterData: true});
    }""")
    gallery.clock.install(time="2026-01-01T12:00:00Z")
    gallery.clock.pause_at("2026-01-01T12:00:05Z")
    return group


def expect_confirmations(group: Locator, trigger: Locator, *updates: str, expired=False):
    region = group.get_by_role("status")
    if expired or not updates:
        expect(region).to_be_empty()
    else:
        expect(region).to_have_text(updates[-1])
        expect(region.locator(".allegro-toast")).to_be_visible()
    assert region.evaluate("el => el === window.toastRegion && el.tabIndex < 0")
    # Identical replacement text can match before the new message has mounted.
    expect(region).to_have_js_property("toastUpdates", list(updates))
    expect(trigger).to_be_focused()
    if updates:
        expect(group.get_by_test_id("latest-result")).to_have_text(updates[-1])
        expect(group.get_by_test_id("latest-result")).to_be_visible()


def test_toast_before_display_and_inline_failure(gallery: Page, confirmations: Locator, activate):
    pair = confirmations.get_by_role("button", name="Complete two actions")
    activate(pair, "Enter")
    expect_confirmations(confirmations, pair, SAVED)
    gallery.clock.fast_forward(3399)
    expect_confirmations(confirmations, pair, SAVED)
    gallery.clock.fast_forward(1)
    expect_confirmations(confirmations, pair, SAVED, expired=True)
    failure = confirmations.get_by_role("button", name="Simulate failure")
    activate(failure, "Space")
    error = confirmations.get_by_text("Could not save preferences. Try again.", exact=True)
    expect(error).to_be_visible()
    expect(error).to_have_css("color", token(gallery, "danger-ink"))
    gallery.clock.fast_forward(7000)
    expect_confirmations(confirmations, failure, SAVED, expired=True)
    expect(error).to_be_visible()


def test_toast_after_display_restarts_even_for_identical_text(
    gallery: Page, confirmations: Locator
):
    checks = confirmations.get_by_role("button", name="Run checks again")
    save = confirmations.get_by_role("button", name="Save preferences")
    tab_to(gallery, checks, limit=80)
    gallery.keyboard.press("Enter")
    expect_confirmations(confirmations, checks, CHECKED)
    gallery.clock.fast_forward(3000)
    gallery.keyboard.press("Enter")
    expect_confirmations(confirmations, checks, CHECKED, CHECKED)
    gallery.clock.fast_forward(3000)
    expect_confirmations(confirmations, checks, CHECKED, CHECKED)
    gallery.keyboard.press("Tab")
    expect(save).to_be_focused()
    gallery.keyboard.press("Space")
    expect_confirmations(confirmations, save, CHECKED, CHECKED, SAVED)
    gallery.clock.fast_forward(3399)
    expect_confirmations(confirmations, save, CHECKED, CHECKED, SAVED)
    gallery.clock.fast_forward(1)
    expect_confirmations(confirmations, save, CHECKED, CHECKED, SAVED, expired=True)


@pytest.mark.parametrize("layout", ["page", "scroll-panel", "short-panel"])
def test_toast_does_not_obscure_keyboard_focus(gallery: Page, confirmations: Locator, layout):
    gallery.set_viewport_size({"width": 320, "height": 640})
    panel = gallery.get_by_role("main")
    if layout != "page":
        panel.evaluate(
            """(main, short) => {
                Object.assign(main.style, {
                    height: short ? "80px" : "100vh", overflowY: "auto", boxSizing: "border-box",
                    marginBlock: short ? "100vh" : "0", paddingBlock: "0"
                });
            }""",
            layout == "short-panel",
        )
    checks = confirmations.get_by_role("button", name="Run checks again")
    save = confirmations.get_by_role("button", name="Save preferences")
    tab_to(gallery, checks, limit=80)
    gallery.keyboard.press("Enter")
    expect_confirmations(confirmations, checks, CHECKED)
    toast = confirmations.locator(".allegro-toast")
    toast.evaluate("el => Promise.all(el.getAnimations().map(animation => animation.finished))")
    toast.hover()
    footprint = toast.bounding_box()
    # Place the next Tab stop inside the viewport but entirely behind the hovered toast.
    save.evaluate(
        """(button, toast) => {
        const center = toast.y + toast.height / 2;
        const bottom = center + button.getBoundingClientRect().height / 2;
        button.style.scrollMarginBottom = `${innerHeight - bottom}px`;
        button.scrollIntoView({block: "end", behavior: "instant"});
        button.style.removeProperty("scroll-margin-bottom");
    }""",
        footprint,
    )
    expect(save).to_be_in_viewport(ratio=1)
    covered = save.bounding_box()
    panel_before = panel.bounding_box()
    if layout == "short-panel":
        assert panel_before["y"] > footprint["y"] - covered["height"]
    assert footprint["y"] <= covered["y"]
    assert covered["y"] + covered["height"] <= footprint["y"] + footprint["height"]
    assert save.evaluate("""button => {
        const rect = button.getBoundingClientRect();
        return !!document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2)
            .closest(".allegro-toast");
    }""")

    gallery.keyboard.press("Tab")
    expect(save).to_be_focused()
    expect_ring(gallery)
    gallery.clock.fast_forward(5000)
    expect_confirmations(confirmations, save, CHECKED)
    assert toast.bounding_box() == footprint
    visible = save.bounding_box()
    # The shared 2 px outline is offset by another 2 px.
    assert visible["y"] >= 4
    assert visible["y"] + visible["height"] + 4 <= footprint["y"]
    assert save.evaluate("""button => {
        const rect = button.getBoundingClientRect();
        return button.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.bottom - 1));
    }""")
    if layout != "page":
        panel_after = panel.bounding_box()
        assert panel_after["y"] <= visible["y"] - 4
        assert visible["y"] + visible["height"] + 4 <= panel_after["y"] + panel_after["height"]
        if layout == "short-panel":
            assert panel_after["y"] < panel_before["y"]
        else:
            assert panel_after["y"] == panel_before["y"]
    gallery.mouse.move(0, 0)
    gallery.clock.fast_forward(3400)
    expect_confirmations(confirmations, save, CHECKED, expired=True)


def test_toast_hover_replacement_and_geometry(gallery: Page, confirmations: Locator):
    checks = confirmations.get_by_role("button", name="Run checks again")
    save = confirmations.get_by_role("button", name="Save preferences")
    checks.click()
    expect_confirmations(confirmations, checks, CHECKED)
    toast = confirmations.get_by_role("status").locator(".allegro-toast")
    expect_styles(
        toast,
        background_color=token(gallery, "fg"),
        color=token(gallery, "bg"),
        font_weight="600",
        font_size="13px",
        border_radius="10px",
        max_width="620px",
        animation_duration="0.25s",
    )
    frames = toast.evaluate("""async el => {
        const [animation] = el.getAnimations();
        const frames = animation.effect.getKeyframes();
        await animation.finished;
        return frames;
    }""")
    assert float(frames[0]["opacity"]) == 0 and float(frames[-1]["opacity"]) == 1
    assert frames[0]["transform"] != frames[-1]["transform"]
    box = toast.bounding_box()
    viewport = gallery.viewport_size
    assert box["width"] <= 620
    assert box["x"] + box["width"] / 2 == pytest.approx(viewport["width"] / 2, abs=1)
    assert viewport["height"] - box["y"] - box["height"] == pytest.approx(24, abs=1)
    gallery.clock.fast_forward(3000)
    toast.hover()
    gallery.clock.fast_forward(5000)
    expect_confirmations(confirmations, checks, CHECKED)
    gallery.keyboard.press("Tab")
    expect(save).to_be_focused()
    gallery.keyboard.press("Enter")
    gallery.clock.fast_forward(5000)
    expect_confirmations(confirmations, save, CHECKED, SAVED)
    gallery.mouse.move(0, 0)
    gallery.clock.fast_forward(3399)
    expect_confirmations(confirmations, save, CHECKED, SAVED)
    gallery.clock.fast_forward(1)
    expect_confirmations(confirmations, save, CHECKED, SAVED, expired=True)


FAMILIES = [
    "Buttons",
    "Chips, badges and dots",
    "Segmented control and tabs",
    "Switch, slider and stepper",
    "Fields, inputs, select trigger and textareas",
    "Key hints and toast",
]
COMPOSITIONS = ["Run setup", "Conversation timing", "Agent editor"]


def test_gallery_uses_shared_cards_tiles_and_icons(gallery: Page, actions: Locator):
    section = gallery.get_by_role("region", name="Actions and form controls")
    catalogue = gallery.get_by_role("list", name="Design symbols")
    for title in COMPOSITIONS:
        example = section.get_by_role("group", name=title, exact=True)
        card = example.locator(":scope > div")
        expect_styles(card, border_radius="14px", background_color=token(gallery, "surface"))
        expect(card.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(card.locator(":scope > div").first.locator("svg")).to_be_visible()
    run = section.get_by_role("group", name="Run setup")
    estimates = run.get_by_role("group", name="Run estimates")
    expect(estimates.locator(":scope > div")).to_have_count(3)
    gating = section.get_by_role("group", name="Chips, badges and dots").get_by_text("Gating")
    fields = section.get_by_role("group", name="Fields, inputs, select trigger and textareas")
    for owner, icon in (
        (gating, "i-shield"),
        (actions.get_by_role("button", name="End", exact=True), "i-stop"),
        (actions.get_by_role("button", name="Copy conversation id"), "i-copy"),
        (run.get_by_role("button", name="Start run"), "i-play"),
        (run.get_by_role("combobox", name="Target"), "i-chev-d"),
        (run.get_by_role("button", name="Fewer conversations"), "i-minus"),
        (run.get_by_role("button", name="More conversations"), "i-plus"),
        (fields.locator("#alias").locator(".."), "i-user"),
    ):
        graphic = owner.locator("svg:visible")
        expect(graphic).to_be_visible()
        expect(graphic).to_have_attribute("aria-hidden", "true")
        reference = catalogue.get_by_text(icon, exact=True).locator("..").locator("svg").first
        assert graphic.inner_html() == reference.inner_html()
    busy = actions.get_by_role("button", name="Busy", exact=True)
    expect(busy.locator("svg.lucide-loader-circle")).to_have_attribute("stroke-width", "1.75")


def test_gallery_inventory_and_previews(gallery: Page, actions: Locator, fields: Locator):
    section = gallery.get_by_role("region", name="Actions and form controls")
    expect(section.get_by_role("heading", level=3)).to_have_text(FAMILIES)
    ending = section.locator(":scope > :nth-last-child(-n+3)")
    expect(ending.get_by_role("heading", level=2)).to_have_text(COMPOSITIONS)
    for name in FAMILIES + COMPOSITIONS:
        expect(section.get_by_role("group", name=name, exact=True)).to_be_visible()
    ids = section.locator("[id]").evaluate_all("els => els.map(el => el.id)")
    assert len(set(ids)) == len(ids)
    default = actions.get_by_role("button", name="Default", exact=True)
    default.hover()
    hover = actions.get_by_role("button", name="Hover", exact=True)
    expect(hover).to_have_css("border-color", token(gallery, "line-strong"))
    expect(default).to_have_css("border-color", token(gallery, "line-strong"))
    tab_to(gallery, default)
    expect_ring(gallery)
    preview = actions.get_by_role("button", name="Focus", exact=True)
    expect_styles(
        preview,
        outline_color=token(gallery, "focus"),
        outline_style="solid",
        outline_width="2px",
        outline_offset="2px",
    )
    expect(actions.get_by_role("button", name="Disabled", exact=True)).to_be_disabled()
    expect(actions.get_by_role("button", name="Busy", exact=True)).to_have_attribute(
        "aria-busy", "true"
    )
    for name in ("Invalid input", "Over limit"):
        expect(fields.get_by_role("textbox", name=name)).to_have_attribute("aria-invalid", "true")


def test_gallery_compositions(gallery: Page):
    run, timing, agent = [gallery.get_by_role("group", name=n, exact=True) for n in COMPOSITIONS]
    target = run.get_by_role("combobox", name="Target")
    expect(target.locator(".allegro-chip-sm.allegro-family-draft")).to_have_text("Draft R14")
    count = run.get_by_role("group", name="Conversations per caller")
    expect(count.locator('[aria-live="polite"]')).to_have_text("4")
    expect(run.get_by_role("switch", name="Vary voice, accent and noise")).to_be_checked()
    start = run.get_by_role("button", name="Start run")
    expect(start).to_have_css("height", "40px")
    assert start.evaluate("el => el.matches('.allegro-button-primary.allegro-size-wide')")
    expect(timing.locator(".allegro-family-draft")).to_have_text("30 s → 45 s")
    timeout = timing.get_by_role("slider", name="Idle timeout")
    expect(timeout).to_have_value("45")
    expect(timeout).to_have_accessible_description(
        "The conversation ends after 30 to 120 seconds without the caller speaking or writing."
    )
    expect(timing.get_by_text("45 s", exact=True)).to_be_visible()
    expect(timing.get_by_role("switch", name="Quiet update on delegation")).to_be_checked()
    expect(timing.get_by_text("On", exact=True)).to_be_visible()
    expect(agent.locator(".allegro-chip")).to_have_text(
        ["Changed in draft", "2 tools", "2 handovers"]
    )
    expect(agent.locator(".allegro-family-text .allegro-dot")).to_be_visible()
    expect(agent.get_by_role("switch", name="Agent enabled")).to_be_checked()
    tabs = agent.get_by_role("tab")
    expect(tabs).to_have_count(4)
    for index, name in enumerate(("Instructions", "Handovers", "Tools", "History")):
        expect(tabs.nth(index)).to_have_accessible_name(name)
    stack = agent.get_by_role("group", name="Show the stack for")
    expect(stack.get_by_role("button")).to_have_text(["Voice", "Text"])
    expect(agent.get_by_role("textbox")).to_have_accessible_description(
        "Routing reads this to choose where to hand over 55 of 1,024 bytes"
    )
    for label in ("Preview full prompt", "Try in Test Lab"):
        expect(agent.get_by_role("button", name=label)).to_have_css("height", "28px")


def test_gallery_compositions_operate_by_keyboard(gallery: Page):
    run, timing, agent = [gallery.get_by_role("group", name=n, exact=True) for n in COMPOSITIONS]
    target = run.get_by_role("combobox", name="Target")
    tab_to(gallery, target, limit=65)
    gallery.keyboard.press("Enter")
    expect(gallery.get_by_role("option", name="Draft R14")).to_be_focused()
    gallery.keyboard.press("ArrowDown")
    expect(gallery.get_by_role("option", name="Live R13")).to_be_focused()
    gallery.keyboard.press("Enter")
    expect(target).to_be_focused()
    expect(target).to_have_text("Live R13")

    count = run.get_by_role("group", name="Conversations per caller")
    for button, key, value in (
        ("Fewer conversations", "Space", "3"),
        ("More conversations", "Enter", "4"),
    ):
        tab_to(gallery, count.get_by_role("button", name=button))
        gallery.keyboard.press(key)
        expect(count.locator('[aria-live="polite"]')).to_have_text(value)
        estimates = run.get_by_role("group", name="Run estimates")
        expect(estimates.get_by_text("Conversations", exact=True).locator("..")).to_have_text(
            f"Conversations{int(value) * 3}"
        )
    vary = run.get_by_role("switch", name="Vary voice, accent and noise")
    tab_to(gallery, vary)
    gallery.keyboard.press("Space")
    expect(vary).not_to_be_checked()
    tab_to(gallery, run.get_by_role("button", name="Start run"))
    expect(run.get_by_text("Sample runs started: 0", exact=True)).to_be_visible()
    gallery.keyboard.press("Enter")
    expect(run.get_by_text("Sample runs started: 1", exact=True)).to_be_visible()

    timeout = timing.get_by_role("slider", name="Idle timeout")
    tab_to(gallery, timeout)
    gallery.keyboard.press("ArrowRight")
    expect(timeout).to_have_value("50")
    expect(timeout).to_have_attribute("aria-valuetext", "50 seconds")
    expect(timing.get_by_text("50 s", exact=True)).to_be_visible()
    quiet = timing.get_by_role("switch", name="Quiet update on delegation")
    tab_to(gallery, quiet)
    gallery.keyboard.press("Space")
    expect(quiet).not_to_be_checked()
    expect(timing.get_by_text("Off", exact=True)).to_be_visible()

    enabled = agent.get_by_role("switch", name="Agent enabled")
    tab_to(gallery, enabled)
    gallery.keyboard.press("Space")
    expect(enabled).not_to_be_checked()
    tab_to(gallery, agent.get_by_role("tab", name="Instructions"))
    for key, name in (
        ("ArrowRight", "Handovers"),
        ("ArrowRight", "Tools"),
        ("ArrowRight", "History"),
        ("Home", "Instructions"),
    ):
        gallery.keyboard.press(key)
        tab = agent.get_by_role("tab", name=name)
        expect(tab).to_be_focused()
        expect(tab).to_have_attribute("aria-selected", "true")
        expect(agent.get_by_role("tabpanel", name=name)).to_be_visible()

    stack = agent.get_by_role("group", name="Show the stack for")
    for name, key in (("Text", "Space"), ("Voice", "Enter")):
        if name == "Voice":
            gallery.keyboard.press("Shift+Tab")
        else:
            tab_to(gallery, stack.get_by_role("button", name=name))
        button = stack.get_by_role("button", name=name)
        expect(button).to_be_focused()
        gallery.keyboard.press(key)
        expect(button).to_have_attribute("aria-pressed", "true")
    textbox = agent.get_by_role("textbox", name="Routing description")
    tab_to(gallery, textbox)
    gallery.keyboard.press("Control+End")
    gallery.keyboard.type("!")
    expect(textbox).to_have_value("Help callers reschedule or cancel existing appointments!")
    expect(agent.get_by_text("56 of 1,024 bytes", exact=True)).to_be_visible()
    for name, key, result in (
        ("Preview full prompt", "Enter", "Sample prompt: Help callers manage bookings."),
        ("Try in Test Lab", "Space", "Sample Test Lab ready."),
    ):
        tab_to(gallery, agent.get_by_role("button", name=name))
        gallery.keyboard.press(key)
        expect(agent.get_by_text(result, exact=True)).to_be_visible()


def test_gallery_keyboard_route_and_targets(gallery: Page):
    gallery.set_viewport_size({"width": 320, "height": 800})
    assert gallery.evaluate("document.documentElement.scrollWidth <= innerWidth")
    controls = gallery.locator(".allegro-control:is(button, a, input, textarea):visible")
    assert controls.evaluate_all("""els => els.every(el => {
        const box = el.getBoundingClientRect();
        return box.width >= 24 && box.height >= 24 && box.left >= 0 && box.right <= innerWidth;
    })""")
    toggle = gallery.get_by_test_id("theme-toggle")
    gallery.keyboard.press("Tab")
    expect(toggle).to_be_focused()
    gallery.evaluate("window.visitedControls = new Set()")
    for _ in range(gallery.locator("button, a, input, textarea, [tabindex], summary").count() + 2):
        gallery.keyboard.press("Tab")
        if toggle.evaluate("el => el === document.activeElement"):
            break
        if gallery.evaluate("""() => {
            const el = document.activeElement;
            if (!el.matches(".allegro-control")) return false;
            window.visitedControls.add(el);
            return true;
        }"""):
            expect_ring(gallery)
    expect(toggle).to_be_focused()
    assert (
        controls.evaluate_all("""els => els.filter(el => {
        const skipped = el.matches(':disabled, [aria-disabled="true"], [aria-selected="false"]');
        return window.visitedControls.has(el) === skipped;
    }).map(el => el.outerHTML.slice(0, 150))""")
        == []
    )


UNAVAILABLE = [
    ("button", "Disabled"),
    ("link", "Disabled link"),
    ("button", "Busy"),
    ("button", "Month"),
    ("tab", "Handovers"),
    ("switch", "Disabled switch"),
    ("slider", "Disabled slider"),
    ("button", "Decrease disabled count"),
    ("button", "Increase disabled count"),
    ("combobox", "Disabled target"),
    ("textbox", "Disabled input"),
    ("textbox", "Disabled textarea"),
]


def control_state(page: Page):
    # Radix's option aria-selected tracks focus too; data-state tracks the committed selection.
    return page.evaluate("""() => [
        location.href,
        ...Array.from(document.querySelectorAll('.allegro-control, .allegro-stepper span, ' +
            '[data-testid="activations"], [data-testid$="-owner"]'), el => [
                el.value, el.textContent, el.ariaChecked,
                el.role === "option" ? el.dataset.state : el.ariaSelected, el.ariaPressed,
                el.ariaExpanded, el.ariaValueText
            ])
    ]""")


def check_unavailable(page: Page, control: Locator, role: str) -> None:
    expect(control).to_be_disabled()
    before = control_state(page)
    muted = dict(
        background_color=token(page, "surface-3"),
        border_color=token(page, "line"),
        color=token(page, "fg-subtle"),
        background_image="none",
        box_shadow="none",
        cursor="not-allowed",
        opacity="1",
    )
    expect_styles(control, **muted)
    try_inert_pointer(page, control)
    expect_styles(control, **muted)
    assert control_state(page) == before
    keys = {
        "slider": ("ArrowRight", "PageDown", "Home", "End"),
        "textbox": ("a", "Backspace"),
        "switch": ("Space",),
        "combobox": ("ArrowDown", "Enter", "Space"),
        "tab": ("ArrowRight", "Enter", "Space"),
    }.get(role, ("Enter", "Space"))
    for key in keys:
        if control.evaluate("el => el === document.activeElement"):
            page.keyboard.press(key)
        else:
            # Native disabled elements skip focus. Probe their handlers without forcing focus.
            for event in ("keydown", "keyup"):
                control.dispatch_event(event, {"key": " " if key == "Space" else key})
        assert control_state(page) == before


def test_gallery_unavailable_matrix(
    gallery: Page, actions: Locator, fields: Locator, settings: Locator
):
    disabled = gallery.locator('.allegro-control:is(:disabled, [aria-disabled="true"])')
    expect(disabled).to_have_count(len(UNAVAILABLE))
    for role, name in UNAVAILABLE:
        check_unavailable(
            gallery, gallery.get_by_role(role, name=name, exact=True, disabled=True), role
        )
    inactive = settings.get_by_role("group", name="Disabled stepper", exact=True)
    expect_styles(
        inactive,
        background_color=token(gallery, "surface-3"),
        border=f"1px solid {token(gallery, 'line')}",
        cursor="not-allowed",
    )
    value = inactive.locator('[aria-live="polite"]')
    expect(value).to_have_text("4")
    expect(value).to_have_css("color", token(gallery, "fg-subtle"))
    trigger = fields.get_by_role("combobox", name="Target", exact=True)
    trigger.click()
    option = gallery.get_by_role("option", name="Archived")
    check_unavailable(gallery, option, "option")
    gallery.keyboard.press("Home")
    expect(gallery.get_by_role("option", name="Draft R14")).to_be_focused()
    gallery.keyboard.press("ArrowDown")
    expect(gallery.get_by_role("option", name="Live R13")).to_be_focused()
    gallery.keyboard.press("Escape")
    expect(trigger).to_have_text("Draft R14")
    active = settings.get_by_role("group", name="Conversations per caller", exact=True)
    less = settings.get_by_role("button", name="Fewer conversations")
    more = settings.get_by_role("button", name="More conversations")
    for limit, other, steps, key in ((more, less, 1, "Shift+Tab"), (less, more, 3, "Tab")):
        for _ in range(steps):
            limit.click()
        expect(other).to_be_focused()
        expect_styles(
            active,
            background_color=token(gallery, "surface-2"),
            border=f"1px solid {token(gallery, 'control-line')}",
            color=token(gallery, "fg"),
        )
        check_unavailable(gallery, limit, "button")
        gallery.keyboard.press(key)
        expect(other).to_be_focused()
    gallery.clock.install(time="2026-01-01T12:00:00Z")
    gallery.clock.pause_at("2026-01-01T12:00:05Z")
    run = actions.get_by_role("button", name="Run checks", exact=True)
    run.click()
    expect(run).to_have_attribute("aria-busy", "true")
    check_unavailable(gallery, run, "button")
    gallery.keyboard.press("Shift+Tab")
    expect(actions.get_by_role("button", name="Wide", exact=True)).to_be_focused()
    gallery.keyboard.press("Tab")
    expect(
        actions.get_by_role("button", name="Preview the full prompt", exact=False)
    ).to_be_focused()
    expect(actions.get_by_test_id("activations")).to_have_text("Activations: 1")


def test_gallery_reduced_motion_including_portals(
    gallery: Page, fields: Locator, settings: Locator
):
    gallery.emulate_media(reduced_motion="reduce")
    still = {"animations": [], "transitions": []}
    settings.get_by_role("switch", name="Quiet update on delegation").click()
    gallery.get_by_role("button", name="Save preferences").click()
    expect(gallery.locator(".allegro-toast")).to_be_visible()
    assert gallery.evaluate(MOTION) == still
    fields.get_by_role("combobox", name="Target", exact=True).click()
    expect(gallery.get_by_role("listbox")).to_be_visible()
    gallery.keyboard.press("ArrowDown")
    assert gallery.evaluate(MOTION) == still
    gallery.keyboard.press("Escape")
    gallery.get_by_role("button", name="Mute replies").hover()
    expect(gallery.get_by_role("tooltip")).to_be_visible()
    assert gallery.evaluate(MOTION) == still


def test_gallery_forced_colours(gallery: Page, fields: Locator, settings: Locator):
    gallery.emulate_media(forced_colors="active")
    for control in fields.locator(".allegro-editor, .allegro-select").all():
        expect(control).to_have_css("border-style", "solid")
    day = gallery.get_by_role("button", name="Day", exact=True)
    tab_to(gallery, day)
    expect_styles(day, outline_style="solid", outline_width="2px", outline_offset="2px")
    gallery.keyboard.press("Tab")
    expect(day).to_have_css("border-style", "solid")
    tab = gallery.get_by_role("tablist", name="Agent settings").get_by_role("tab", selected=True)
    assert tab.evaluate("el => getComputedStyle(el, '::after').borderBottomStyle") == "solid"
    switch = settings.get_by_role("switch", name="Quiet update on delegation")
    knob = switch.locator("span")
    expect(knob).to_have_css("border-style", "solid")
    assert switch.evaluate("el => getComputedStyle(el, '::before').borderStyle") == "solid"
    tab_to(gallery, switch)
    start = knob.bounding_box()["x"]
    gallery.keyboard.press("Space")
    expect(switch).to_be_checked()
    assert knob.bounding_box()["x"] == pytest.approx(start + 14)
    trigger = fields.get_by_role("combobox", name="Target", exact=True)
    tab_to(gallery, trigger)
    gallery.keyboard.press("Enter")
    option = gallery.get_by_role("option", name="Draft R14")
    expect(option).to_be_focused()
    expect(option.locator("svg:visible")).to_have_count(1)
    expect(option).to_have_css("outline-style", "solid")
