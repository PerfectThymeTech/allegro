"""What WCAG 2.2 AA adds, on every v2 page, the sign-in page and the shared menus and dialogs.

Each theme loads each page once and measures it at 1440 and 320 px: the focus is never completely
covered (2.4.11), and every control is large enough or far enough from the next one (2.5.8).
Compact has the smallest controls. Two exceptions:

- The points that connect two items on the canvas are smaller. The tab Neighbours in the inspector
  makes the same connection with full-size controls (2.5.8, "equivalent").
- The items on the canvas are measured at 100 percent. The person chooses the zoom, and the
  toolbar and the outline keep their size at every zoom.
"""

import re

import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_preferences import (
    CONTENT,
    CONTROLS,
    console,
    host,  # noqa: F401 - the fixture
    open_menu,
    open_notifications,
)
from tests.browser.test_studio import node, two_frames

pytestmark = pytest.mark.browser

WIDTHS = (1440, 320)

# Whether a sampled point of the focused control is on top, once scrolling has come to rest.
FOCUSED = (
    """async () => {"""
    + CONTROLS
    + """
    const item = document.activeElement;
    if (item === document.body) return {};
    const again = item === window.wcagFirst;
    window.wcagFirst ??= item;
    const onTop = () => [...item.getClientRects()].some(box =>
        [0.02, 0.25, 0.5, 0.75, 0.98].some(x => [0.05, 0.5, 0.95].some(y => {
            const top = document.elementFromPoint(
                box.left + box.width * x, box.top + box.height * y);
            return top && (item.contains(top) || item.closest("label")?.contains(top));
        })));
    let seen = onTop();
    for (let frame = 0; !seen && frame < 40; frame++) {
        await new Promise(requestAnimationFrame);
        seen = onTop();
    }
    return {again, covered: seen ? null : `covered: ${name(item)}`};
}"""
)

# Controls under 24 px whose 24 px circle meets another control or the circle of another small one.
SMALL = (
    """root => {"""
    + CONTROLS
    + """
    // A table has only one selectable row in the Tab order, so the rows are named here.
    const targets = "[role^=menuitem], [role=option], [role=tab], [role=button], summary, "
        + "[tabindex='0'], tr[aria-selected]";
    const boxes = [...document.querySelectorAll(root + " *")]
        .filter(item => shown(item) && (isControl(item) || item.matches(targets)))
        .map(item => ({item, box: (item.closest("label") ?? item).getBoundingClientRect()}));
    const small = ({box}) => Math.min(box.width, box.height) < 23.9;
    const reach = ({box}, x, y) => Math.hypot(
        Math.max(box.left - x, 0, x - box.right), Math.max(box.top - y, 0, y - box.bottom));
    const center = ({box}) => [box.left + box.width / 2, box.top + box.height / 2];
    return boxes.filter(small).flatMap(one => {
        const near = boxes.find(other => other.item !== one.item
            && !other.item.contains(one.item) && !one.item.contains(other.item)
            && (reach(other, ...center(one)) < 12 || small(other)
                && Math.hypot(center(one)[0] - center(other)[0],
                              center(one)[1] - center(other)[1]) < 24));
        return near ? [`small: ${name(one.item)} ${one.box.width}x${one.box.height}`
                       + ` next to ${name(near.item)}`] : [];
    });
}"""
)


def problems(page: Page, *, root: str = "body", keyboard: bool = True) -> list[str]:
    """What fails below `root`. Tab goes through everything until it starts again."""
    found = page.evaluate(SMALL, root)
    if not keyboard:
        return found
    page.evaluate("delete window.wcagFirst")
    for _ in range(200):
        page.keyboard.press("Tab")
        step = page.evaluate(FOCUSED)
        if step.get("again"):
            return found
        if step.get("covered"):
            found.append(step["covered"])
    return [*found, "Tab never comes back to the first control"]


@pytest.mark.parametrize(
    ("target", "name"),
    [
        ("<details><summary>Legend</summary></details>", "SUMMARY Legend"),
        (
            '<table role="grid"><tr role="row" aria-selected="false" tabindex="-1">'
            "<td>Conversation</td></tr></table>",
            "TR Conversation",
        ),
    ],
    ids=["disclosure", "selectable-row"],
)
def test_an_undersized_target_needs_spacing(page: Page, target: str, name: str):
    page.set_content(
        "<style>summary, td { line-height: 16px; padding: 0; }"
        "details, table { width: 120px; } table { border-spacing: 0; }"
        "button { display: block; width: 120px; height: 24px; }</style>"
        f"<button>Neighbor</button>{target}"
    )

    (issue,) = problems(page, keyboard=False)
    assert issue.startswith(f"small: {name} ")
    assert issue.endswith(" next to BUTTON Neighbor")

    page.add_style_tag(content="button { margin-bottom: 24px; }")
    assert problems(page, keyboard=False) == []


def shared(page: Page, width: int) -> dict[str, list[str]]:
    """The menus and dialogs that every page has."""
    found = {}
    if width == 320:
        page.get_by_role("button", name="Menu", exact=True).click()
        found["sidebar"] = problems(page)
    open_menu(page)
    # A menu has one Tab stop; the arrow keys move inside it.
    found["account menu"] = problems(page, root="[role=menu]", keyboard=False)
    for _ in range(page.get_by_role("menu").locator("[role^=menuitem]").count()):
        if covered := page.evaluate(FOCUSED).get("covered"):
            found["account menu"].append(covered)
        page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")
    if width == 320:
        page.keyboard.press("Escape")
    page.get_by_role("button", name="Search or jump to", exact=True).click()
    expect(page.get_by_role("dialog", name="Jump to")).to_be_visible()
    found["search"] = problems(page, root="[role=dialog]")
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(open_notifications(page)).to_be_visible()
    found["notifications"] = problems(page, root="[role=dialog]")
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).to_have_count(0)
    return found


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_focus_and_target_size_on_every_page(browser: Browser, host, theme):  # noqa: F811
    found: dict[str, list[str]] = {}
    stored = {"theme": theme, "caller-density": "compact"}
    with console(browser, host, "/", stored=stored, session_seconds=290) as page:

        def measure(place: str, *, menus: bool = False) -> None:
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 640})
                if place == "/studio":
                    # The canvas first fits its new size, which would undo the zoom.
                    two_frames(page)
                    node(page, "a-agent-alpha").press("0")
                    expect(page.get_by_test_id("studio-zoom-level")).to_have_text("100%")
                if place == "/studio, inspector":
                    # On a narrow screen the inspector takes the focus; Tab starts after that.
                    background = page.locator(".studio-background[inert]")
                    expect(background).to_have_count(int(width == 320))
                found[f"{place} {width}"] = problems(page)
                for name, items in shared(page, width).items() if menus else ():
                    found[f"{place} {width}, {name}"] = items

        warning = page.get_by_test_id("session-warning")
        expect(warning).to_be_visible()
        measure("session warning", menus=True)
        warning.get_by_role("button", name="Stay signed in").click()
        expect(warning).to_be_hidden()

        routes = page.locator(".caller-nav-link[href^='/']").evaluate_all(
            "items => items.map(item => item.getAttribute('href'))"
        )
        assert set(routes) == set(CONTENT)
        for route in routes:
            if route != "/":
                page.goto(host["ui"] + route, wait_until="networkidle")
            expect(page.locator("main").get_by_text(CONTENT[route]).first).to_be_visible()
            measure(route)
            if route == "/studio":
                node(page, "a-agent-alpha").press("Enter")
                expect(page.get_by_role("group", name="Move", exact=True)).to_be_visible()
                measure("/studio, inspector")

        page.context.clear_cookies()
        page.goto(host["ui"] + "/login", wait_until="networkidle")
        expect(page.get_by_role("link", name=re.compile("Sign in"))).to_be_visible()
        measure("/login")
    assert not {place: items for place, items in found.items() if items}
