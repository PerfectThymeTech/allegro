"""Shared display components in the owned fixture gallery."""

from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Locator, Request, expect

from tests.browser.test_configuration_editor import keyboard_reach
from tests.browser.test_theme import token as theme_token
from tests.conftest import configuration_graph_document
from tests.icon_reference import assert_design_drawings
from tests.unit.test_theme import contrast, flatten

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def gallery_host(editor_host_factory):
    with editor_host_factory(
        graph=configuration_graph_document(), identities=("gallery-user",), mode="local"
    ) as host:
        yield host


def _check_trends(section: Locator):
    trend = section.get_by_role("img", name="Resolution held steady at 78%")
    expect(trend).to_be_visible()
    assert trend.locator("path[vector-effect]").evaluate("el => el.getBBox().height === 0")
    expect(section.get_by_text("Conversations today")).to_be_visible()
    expect(section.get_by_role("img")).to_have_count(2)
    shares = section.get_by_role("list", name="Routing shares").get_by_role("listitem")
    expect(shares.first).to_have_text("Billing 46%")
    expect(shares.last).to_contain_text("Advisor handover 7%")
    expect(shares.last.get_by_text("Above budget")).to_be_visible()
    for row, percent in ((shares.first, 46), (shares.last, 7)):
        track = row.locator('[aria-hidden="true"] > span')
        width = track.evaluate("""el => 100 * el.firstElementChild.getBoundingClientRect().width
            / el.getBoundingClientRect().width""")
        assert width == pytest.approx(percent, abs=0.1)


def _check_latency(section: Locator):
    percentiles = section.get_by_role("list", name="Latency percentiles")
    expect(section.get_by_text("Marker shows the 2.0 s target")).to_be_visible()
    expect(percentiles.get_by_role("listitem")).to_have_text(
        ["p50 1.2 s", "p95 1.9 s", "p99 2.6 s · above target"]
    )
    for drawing, value in zip(
        percentiles.locator('[aria-hidden="true"]').all(), (1.2, 1.9, 2.6), strict=True
    ):
        fill, marker = drawing.evaluate("""el => {
            const track = el.getBoundingClientRect();
            const mark = el.lastElementChild.getBoundingClientRect();
            const width = el.firstElementChild.firstElementChild.getBoundingClientRect().width;
            return [width / track.width,
                    (mark.left + mark.width / 2 - track.left) / track.width];
        }""")
        assert (fill, marker) == pytest.approx((value / 2.6, 2 / 2.6), abs=0.001)

    trace = section.get_by_role("list", name="Message → reply shown")
    steps = trace.get_by_role("listitem")
    expect(steps).to_have_text(
        [
            "Message received 0 ms · start 0 ms",
            "Delegated to agents 40 ms · start 0 ms",
            "Billing Desk reasons 560 ms · start 40 ms",
            "Substep: get_credit_note 290 ms · start 180 ms",
            "Reply streamed 250 ms · start 600 ms",
        ]
    )
    expect(section.get_by_text("Message → reply shown 850 ms")).to_be_visible()
    for index, (start, duration) in enumerate(((0, 0), (0, 40), (40, 560), (180, 290), (600, 250))):
        drawing = steps.nth(index).locator('[aria-hidden="true"]')
        offset, width = drawing.evaluate("""el => {
            const track = el.getBoundingClientRect();
            const bar = el.firstElementChild.getBoundingClientRect();
            return [(bar.left - track.left) / track.width, bar.width / track.width];
        }""")
        assert (offset, width) == pytest.approx((start / 850, duration / 850), abs=0.001)
    expect(steps.nth(3).locator("div").first).to_have_css("padding-left", "12px")

    legend = section.get_by_role("list", name="Caller stops → first audio")
    expect(legend.get_by_role("listitem")).to_have_text(
        ["End of turn 0.35 s", "Agents 0.84 s", "Speech starts 0.41 s"]
    )
    expect(section.get_by_text("Caller stops → first audio 1.6 s")).to_be_visible()
    bar = legend.locator("..").locator(':scope > [aria-hidden="true"]')
    assert bar.evaluate("el => parseFloat(getComputedStyle(el).columnGap) >= 2")
    widths = bar.locator(":scope > *").evaluate_all(
        "parts => parts.map(part => part.getBoundingClientRect().width)"
    )
    assert [w / sum(widths) for w in widths] == pytest.approx(
        [0.35 / 1.6, 0.84 / 1.6, 0.41 / 1.6], abs=0.001
    )


def _check_count_tables(section: Locator):
    coverage = section.get_by_role("table", name="Cases per scenario and source")
    expect(coverage.get_by_role("columnheader")).to_have_text(
        ["Synthetic speech", "Recorded calls", "Simulated callers", "Chats"]
    )
    expect(coverage.get_by_role("rowheader")).to_have_text(
        ["Billing dispute", "Plan change", "Device repair"]
    )
    cells = coverage.locator("tbody td")
    expect(cells).to_have_text(["34", "9", "4", "6", "17", "0", "8", "3", "0", "5", "2", "0"])
    gaps = coverage.get_by_role("cell", name="0 · No cases yet", exact=True)
    expect(gaps).to_have_count(3)
    for gap in gaps.all():
        expect(gap).to_have_attribute("title", "No cases yet")
        expect(gap).to_have_css("border-top-style", "dashed")
        expect(gap).to_have_css("background-color", "rgba(0, 0, 0, 0)")
    assert cells.nth(0).evaluate("""el => {
        const tint = cell => getComputedStyle(cell.firstElementChild);
        const smaller = el.parentElement.nextElementSibling.cells[1];
        return Number(tint(el).opacity) > Number(tint(smaller).opacity)
            && tint(smaller).backgroundColor !== 'rgba(0, 0, 0, 0)'
            && getComputedStyle(el.lastElementChild).opacity === '1';
    }""")

    matrix = section.get_by_role("table", name="Judge and people agreement")
    expect(matrix.get_by_role("columnheader")).to_have_text(["People: pass", "People: fail"])
    expect(matrix.get_by_role("rowheader")).to_have_text(["Judge: pass", "Judge: fail"])
    expected = ["27 agree", "2 disagree", "1 disagree", "10 agree"]
    expect(matrix.locator("tbody td")).to_have_text(expected)
    for name in expected:
        expect(matrix.get_by_role("cell", name=name, exact=True)).to_be_visible()


def _check_audio(section: Locator, *, reduced: bool):
    for text, count, height, animated in (
        ("1:20", 66, "22px", False),
        ("3.1 s", 32, "16px", False),
        ("Agent speaking", 12, "20px", True),
        ("Agent typing", 3, "6px", True),
    ):
        label = section.get_by_text(text, exact=True)
        expect(label).to_be_visible()
        if not animated:
            assert label.evaluate("""el => {
                const range = document.createRange();
                range.selectNodeContents(el);
                return range.getClientRects().length === 1
                    && el.getBoundingClientRect().right <= innerWidth;
            }""")
        decoration = label.locator("..").locator(':scope > [aria-hidden="true"]')
        expect(decoration).to_have_css("height", height)
        shapes = decoration.locator(":scope > span")
        expect(shapes).to_have_count(count)
        assert shapes.evaluate_all("""els => els.every(el => {
            const box = el.getBoundingClientRect();
            return box.width > 0 && box.height > 0;
        })""")
        if reduced or not animated:
            assert shapes.evaluate_all("""els => els.every(el => {
                const style = getComputedStyle(el);
                return style.animationName === 'none' && style.opacity === '1';
            })""")
        else:
            assert shapes.evaluate_all("""els => {
                const styles = els.map(el => getComputedStyle(el));
                return new Set(styles.map(s => s.animationDelay)).size === els.length
                    && styles.every(s => s.animationName !== 'none'
                        && parseFloat(s.animationDuration) * Number(s.animationIterationCount)
                            + parseFloat(s.animationDelay) <= 5);
            }""")


def _check_visual_contrast(section: Locator):
    """Measure computed paints, including cell tints and both sides of chart boundaries."""
    samples = section.evaluate(r"""section => {
        const samples = [];
        const paint = (el, prop, opacity = 1) => {
            const style = getComputedStyle(el);
            const [r,g,b,a=1] = style[prop].match(/[\d.]+/g).map(Number);
            return [r,g,b,a * style.opacity * opacity];
        };
        const behind = el => {
            const layers = [];
            for (; el; el = el.parentElement) {
                const layer = paint(el, 'backgroundColor');
                if (layer[3]) layers.push(layer);
                if (layer[3] === 1) break;
            }
            return layers;
        };
        const walker = document.createTreeWalker(section, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const el = node.parentElement;
            if (!node.data.trim() || !el.checkVisibility({visibilityProperty: true})) continue;
            const layers = behind(el);
            const tint = el.closest('td')?.querySelector(':scope > [aria-hidden=true]');
            if (tint) layers.unshift(paint(tint, 'backgroundColor'));
            samples.push([node.data.trim(), paint(el, 'color'), layers, 4.5]);
        }
        for (const line of section.querySelectorAll('path[vector-effect]')) {
            const layers = behind(line);
            const stroke = paint(line, 'stroke');
            samples.push(['stroke', stroke, layers, 3]);
            for (const band of line.ownerSVGElement.querySelectorAll('path:not([vector-effect])')) {
                const tint = paint(band, 'fill', getComputedStyle(band).fillOpacity);
                samples.push(['stroke on band', stroke, [tint, ...layers], 3]);
                const peak = line.closest('[role=img]')?.querySelector('[data-peak]');
                if (peak)
                    samples.push(['peak', paint(peak, 'borderLeftColor'), [tint, ...layers], 3]);
            }
        }
        for (const el of section.querySelectorAll(
            '[aria-hidden=true] :is(span,div):empty, td[title], ' +
            // The numbers and signs of compared lines are text, which is measured above.
            'li:not([aria-label=Lines] > li) > span[aria-hidden=true]'
        )) {
            if (!el.getBoundingClientRect().width) continue;
            const style = getComputedStyle(el);
            const prop = style.borderTopStyle === 'none' ? 'backgroundColor' : 'borderTopColor';
            const layers = behind(el.parentElement);
            // The meter target has a solid one-pixel surround over the fill.
            if (style.boxShadow !== 'none') {
                layers.unshift(style.boxShadow.match(/[\d.]+/g).slice(0,3).map(Number).concat(1));
            }
            samples.push([el.closest('[aria-label]')?.ariaLabel, paint(el, prop), layers, 3]);
        }
        return samples;
    }""")
    assert samples
    for label, foreground, layers, minimum in samples:
        ratio = contrast(flatten([foreground, *layers]), flatten(layers))
        assert ratio >= minimum, (label, ratio, foreground, layers)


def _check_visual_layout(section: Locator, image: Locator, disclosure: Locator):
    """Keep overflow local to keyboard-scrollable tables at any tested width."""
    expect(disclosure).to_be_focused()
    expect(disclosure).to_have_css("outline-style", "solid")
    assert image.evaluate("""image => {
        const bounds = image.getBoundingClientRect();
        return [...image.querySelectorAll('span, strong')].every(label => {
            if (getComputedStyle(label).visibility === 'hidden') return true;
            const rect = label.getBoundingClientRect();
            return rect.left >= bounds.left && rect.right <= bounds.right
                && rect.top >= bounds.top && rect.bottom <= bounds.bottom;
        });
    }""")
    assert section.evaluate("""section => {
        const bounds = section.getBoundingClientRect();
        return bounds.left >= 0 && bounds.right <= innerWidth
            && section.scrollWidth <= section.clientWidth
            && !section.getAnimations({subtree: true}).length
            && [...section.querySelectorAll('table')].every(table => {
                const wrapper = table.parentElement;
                return wrapper.tabIndex === 0 && getComputedStyle(wrapper).overflowX === 'auto'
                    && wrapper.getBoundingClientRect().right <= innerWidth;
            });
    }""")


def test_traffic_gallery(browser: Browser, gallery_host):
    with browser.new_context(ignore_https_errors=True, color_scheme="light") as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.add_init_script("""window.ResizeObserver = class extends ResizeObserver {
            constructor(callback) {
                super(callback);
                this.notify = callback;
            }
            observe(el, options) {
                if (el.querySelector(':scope > * > [data-peak]')) window.plotObserver = this;
                super.observe(el, options);
            }
            disconnect() {
                this.disconnected = true;
                super.disconnect();
            }
        }""")
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        requests = []
        page.on("request", lambda request: requests.append(request.resource_type))
        section = page.get_by_role("region", name="Charts and audio visuals")
        _check_trends(section)
        _check_latency(section)
        _check_count_tables(section)
        _check_audio(section, reduced=False)
        page.emulate_media(reduced_motion="reduce")
        _check_audio(section, reduced=True)
        header = section.get_by_role("heading", name="Voice and text").locator("../..")
        keys = header.get_by_role("list", name="Series").get_by_role("listitem")
        expect(keys).to_have_text(["Voice", "Text"])
        expect(keys.first.locator("span")).to_have_css("border-top-style", "solid")
        expect(keys.last.locator("span")).to_have_css("border-top-style", "dashed")
        image = section.get_by_role("img", name="Hourly conversations by voice and text")
        expect(image).to_have_accessible_name(
            "Hourly conversations by voice and text, peaking at 101 at 16:00"
        )
        expect(image.get_by_text("peak 101 at 16:00")).to_be_visible()
        expect(image.locator("[data-peak]")).to_have_css("border-left-style", "dashed")
        expect(image.locator("svg")).to_have_attribute("preserveAspectRatio", "none")
        expect(image.locator("path").first).to_have_css("fill-opacity", "0.18")
        lines = image.locator("path[vector-effect]")
        expect(lines).to_have_count(2)
        expect(lines.last).to_have_attribute("stroke-dasharray", "6 3")
        assert lines.last.evaluate("""line => {
            const peak = line.getBoundingClientRect().top;
            const marker = line.closest('[role=img]').querySelector('[data-peak]');
            return Math.abs(marker.getBoundingClientRect().top - peak) < 1;
        }""")
        light = lines.first.evaluate("line => getComputedStyle(line).stroke")
        disclosure = section.locator("summary", has_text="Show data")
        table = section.get_by_role("table", name="Voice and text")
        expect(table).to_have_count(0)
        keyboard_reach(page, disclosure)
        page.keyboard.press("Enter")
        expect(table).to_be_visible()
        _check_visual_contrast(section)
        _check_visual_layout(section, image, disclosure)
        page.set_viewport_size({"width": 320, "height": 720})
        expect(image.get_by_text("12:00")).to_be_hidden()
        _check_visual_layout(section, image, disclosure)
        page.set_viewport_size({"width": 1280, "height": 720})
        expect(image.get_by_text("12:00")).to_be_visible()
        page.get_by_test_id("theme-toggle").click()
        expect(page.locator("html")).to_contain_class("dark")
        expect(lines.first).not_to_have_css("stroke", light)
        _check_trends(section)
        _check_latency(section)
        _check_count_tables(section)
        _check_audio(section, reduced=True)

        keyboard_reach(page, disclosure)
        _check_visual_contrast(section)
        expect(table.get_by_role("columnheader")).to_have_text(["Time", "Voice", "Text", "Total"])
        rows = table.locator("tbody tr")
        expect(rows).to_have_count(24)
        voice_counts = [9, 7, 5, 4, 4, 8, 15, 23, 31, 45, 49, 43] + [
            36,
            42,
            52,
            57,
            63,
            56,
            44,
            36,
            31,
            26,
            18,
            12,
        ]
        text_counts = [5, 4, 3, 3, 5, 6, 10, 14, 18, 23, 28, 26] + [
            24,
            27,
            30,
            35,
            38,
            33,
            29,
            22,
            17,
            14,
            12,
            8,
        ]
        for hour, row in enumerate(rows.all()):
            expect(row.get_by_role("rowheader")).to_have_text(f"{hour:02}:00")
            voice, text, total = map(int, row.get_by_role("cell").all_text_contents())
            assert (voice, text) == (voice_counts[hour], text_counts[hour])
            assert total == voice + text <= 101
        expect(rows.nth(16).get_by_role("cell")).to_have_text(["63", "38", "101"])

        page.set_viewport_size({"width": 320, "height": 720})
        expect(image.get_by_text("12:00")).to_be_hidden()
        _check_visual_layout(section, image, disclosure)
        _check_audio(section, reduced=True)
        coverage = section.get_by_role("table", name="Cases per scenario and source")
        assert coverage.evaluate("""table => {
            const wrapper = table.parentElement;
            return wrapper.tabIndex === 0 && wrapper.scrollWidth > wrapper.clientWidth
                && wrapper.getBoundingClientRect().right <= innerWidth;
        }""")
        expect(image.get_by_text("peak 101 at 16:00")).to_be_visible()
        assert image.evaluate("el => el.scrollWidth <= el.clientWidth")
        page.set_viewport_size({"width": 1280, "height": 720})
        expect(image.get_by_text("12:00")).to_be_visible()
        _check_visual_layout(section, image, disclosure)
        expect(table).to_be_visible()
        page.keyboard.press("Space")
        expect(table).to_have_count(0)

        # A burst of parent-only resizes must not redraw synchronously.
        assert (
            image.evaluate("""el => {
            for (const size of [210, 215, 220]) {
                el.style.width = `${size}px`;
                window.plotObserver.notify();
            }
            return getComputedStyle(el.querySelectorAll('[data-tick]')[2]).visibility;
        }""")
            == "visible"
        )
        expect(image.get_by_text("12:00")).to_be_hidden()
        assert not {"document", "fetch", "xhr"}.intersection(requests)
        page.evaluate("""() => {
            window.plotObserver.notify();
            history.pushState({}, '', '/');
            dispatchEvent(new PopStateEvent('popstate'));
        }""")
        page.wait_for_function("window.plotObserver.disconnected")


def _check_catalogue(section: Locator):
    catalogue = {
        "group": [
            "KPI cards",
            "Card layouts",
            "Persona",
            "Estimates",
            "Key values",
            "Metrics",
            "Meters",
            "Browser time",
            "Filled symbols",
            "No datasets yet",
            "No runs yet",
        ],
        "grid": ["Queues", "Channels"],
        "table": ["Queue notes", "Archived queues"],
        "list": [
            "Bordered rows",
            "Divided rows",
            "Plain rows",
            "Profiles",
            "Checks",
            "Checklist",
            "Session timeline",
            "Audit log",
            "Design symbols",
            "Icon tiles",
        ],
        "note": ["Info", "Warning", "Danger"],
        "region": ["Datasets · page area", "Runs · card area"],
        "heading": ["Live now", "Facts", "Sample dataset", "Service health", "Datasets"],
    }
    for role, names in catalogue.items():
        for name in names:
            expect(section.get_by_role(role, name=name, exact=True)).to_be_visible()
    expect(section.locator("dl").filter(has_text="Retention")).to_be_visible()
    expect(section.get_by_role("separator").first).to_be_visible()


def _check_compositions(section: Locator):
    grid = section.get_by_role("grid", name="Datasets", exact=True)
    expect(grid.get_by_role("columnheader")).to_have_text(
        ["Dataset", "Source", "Cases", "Version", "Used by", "Updated"]
    )
    selected = grid.get_by_role("row", selected=True)
    expect(selected.get_by_role("gridcell")).to_have_text(
        ["GPT-Live samples", "Imported", "50", "v4", "Billing", "2 Dec"]
    )
    expect(selected.locator("strong")).to_have_text("GPT-Live samples")
    expect(selected.get_by_role("gridcell").nth(2)).to_have_css("text-align", "end")
    _expect_token(selected, "background-color", "sel-bg")
    literal = grid.get_by_text("<em>Draft</em>", exact=True)
    expect(literal).to_be_visible()
    expect(grid.locator("em")).to_have_count(0)
    literal.click()
    expect(selected).to_contain_text("<em>Draft</em>")
    grid.get_by_text("GPT-Live samples", exact=True).click()

    health = section.get_by_role("group", name="Service health")
    expect(health).to_contain_text("Checked 23:43 · times in CET")
    rows = health.get_by_role("listitem")
    expect(rows).to_have_count(3)
    for row, title, status in zip(
        rows.all(),
        ["Conversation service", "Text model", "Voice model"],
        ["Healthy", "Healthy", "Idle 3 days"],
        strict=True,
    ):
        expect(row.locator("strong")).to_have_text(title)
        expect(row).to_contain_text(status)
        expect(row.locator("svg")).to_have_attribute("aria-hidden", "true")
    expect(rows.first).to_contain_text("Reachable")
    expect(rows.nth(1)).to_contain_text("gpt-6.2-sol · aif-caller-int")
    expect(rows.last).to_contain_text("last call 7 Dec")
    expect(rows.first).to_have_css("border-bottom-width", "1px")
    expect(rows.last).to_have_css("border-bottom-width", "0px")
    health.get_by_role("button", name="Refresh").click()
    expect(health).to_contain_text("Checked 23:44 · times in CET")
    expect(rows.first).to_contain_text("checked 23:44")

    call = section.get_by_role("group", name="Conversation example")
    expect(call.get_by_role("heading")).to_have_accessible_name("23:41 · 3 min 12 s")
    for channel in ("Voice", "Text"):
        expect(call.get_by_text(channel, exact=True)).to_be_visible()
    tiles = call.get_by_role("group", name="Conversation metrics")
    expect(tiles.locator(":scope > div")).to_have_text(
        ["p501.2 s", "p951.6 s", "Interrupts1", "Tools2"]
    )
    items = call.locator("ol").get_by_role("listitem")
    expect(items.first.locator("time")).to_have_text("23:41:02")
    expect(items.first).to_contain_text("Session started")
    expect(items.last).to_contain_text("+3:12")
    expect(items.last).to_contain_text("Goodbye")
    expect(items.last).to_contain_text("Resolved")


def test_gallery_switches_theme_without_fetching_data(browser: Browser, gallery_host):
    requests = []

    def record_request(request: Request) -> None:
        path = urlsplit(request.url).path
        if request.resource_type in {"fetch", "xhr"} and path.rstrip("/") != "/_event":
            requests.append(path)

    with browser.new_context(
        ignore_https_errors=True, color_scheme="light", timezone_id="Europe/Berlin"
    ) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.clock.set_fixed_time("2026-12-10T22:43:00Z")
        page.on("request", record_request)
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        section = page.get_by_role("region", name="Layout and data display")
        toggle = page.get_by_test_id("theme-toggle")
        for theme, other in (("light", "dark"), ("dark", "light")):
            expect(page.locator("html")).to_contain_class(theme)
            _check_catalogue(section)
            _check_compositions(section)
            expect(toggle).to_have_accessible_name(f"Switch to {other} theme")
            toggle.click()
            if other == "dark":
                page.reload(wait_until="networkidle")
        expect(page.locator("html")).to_contain_class("light")
        assert not requests


def test_checks_run_on_time_while_the_page_keeps_rendering(browser: Browser, gallery_host):
    with browser.new_context(ignore_https_errors=True) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        now = datetime.now(UTC)
        page.clock.install(time=now)
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        # From here only the steps of the test move the browser's clock.
        page.clock.pause_at(now + timedelta(minutes=5))
        section = page.get_by_role("region", name="Repeating checks")
        section.get_by_role("button", name="Start checks").click()
        for render in (1, 2, 3):
            page.clock.fast_forward(19_000)
            section.get_by_role("button", name="Render again").click()
            expect(section.get_by_text(f"Render: {render}")).to_be_visible()
        for check in ("Always", "While visible"):
            expect(section.get_by_text(f"{check}: none")).to_be_visible()
        # 60 seconds after the start, but only three after the last render.
        page.clock.fast_forward(3_000)
        for check in ("Always", "While visible"):
            expect(section.get_by_text(f"{check}: 3")).to_be_visible()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_gallery_control_handoff(browser: Browser, gallery_host, theme):
    """The display section uses real shared controls, including the area-local Retry."""
    with browser.new_context(ignore_https_errors=True, color_scheme=theme) as context:
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=gallery_host["ui"])
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        expect(page.get_by_test_id("theme-toggle")).to_have_count(1)
        facts = page.locator("dl").filter(has_text="Retention")
        expect(facts.locator("dd .allegro-chip")).to_have_text("Private")
        copy = facts.get_by_role("button", name="Copy reference")
        expect(copy).to_contain_class("allegro-icon-button")
        expect(copy.locator("svg")).to_have_attribute("aria-hidden", "true")
        page.evaluate("navigator.clipboard.writeText('')")
        copy.press("Enter")
        page.wait_for_function("async () => await navigator.clipboard.readText() === 'DEMO-42'")
        metrics = page.get_by_role("link", name="View metrics")
        expect(metrics).to_contain_class("allegro-button")
        metrics.press("Enter")
        expect(page.locator("#metrics")).to_be_in_viewport()

        datasets = page.get_by_role("grid", name="Datasets", exact=True)
        for version in ("v2", "v4", "v1"):
            cell = datasets.get_by_role("gridcell", name=version, exact=True)
            expect(cell.locator(".allegro-chip")).to_have_text(version)
        health = page.get_by_role("group", name="Service health")
        rows = health.get_by_role("listitem")
        expect(rows).to_have_count(3)
        for row, state in zip(rows.all(), ("Healthy", "Healthy", "Idle 3 days"), strict=True):
            expect(row.locator(".allegro-chip")).to_have_text(state)
        refresh = health.get_by_role("button", name="Refresh")
        expect(refresh).to_contain_class("allegro-button-ghost")
        call = page.get_by_role("group", name="Conversation example")
        expect(call.locator(".allegro-chip")).to_have_text(["Voice", "Text"])
        for example in (facts, datasets, health, call):
            expect(example.locator(".rt-Badge")).to_have_count(0)
        area = page.get_by_role("region", name="Runs · card area")
        _area_action(area, "Fail")
        retry = area.get_by_role("button", name="Retry")
        expect(retry).to_contain_class("allegro-size-sm")
        expect(retry).to_have_css("height", "28px")
        expect(page.get_by_test_id("control-styles")).to_have_count(1)
        keyboard_reach(page, retry)
        expect(retry).to_have_css("outline-style", "solid")
        expect(retry).to_have_css("box-shadow", f"{theme_token(page, 'surface')} 0px 0px 0px 4px")
        page.keyboard.press("Space")
        expect(area.get_by_text("Retries: 1")).to_be_visible()
        _area_action(area, "Complete")
        expect(area.get_by_text("Runs loaded.")).to_be_visible()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_gallery_focus_targets_and_system_preferences(browser: Browser, gallery_host, theme):
    with browser.new_context(
        ignore_https_errors=True,
        color_scheme=theme,
        reduced_motion="reduce",
        viewport={"width": 320, "height": 720},
    ) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        main = page.get_by_role("main")
        dataset = main.get_by_role("grid", name="Datasets", exact=True)
        expect(dataset).to_be_visible()
        assert dataset.locator("..").evaluate("el => el.scrollWidth > el.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        area = main.get_by_role("region", name="Datasets · page area")
        _area_action(area, "Load")
        expect(area.get_by_role("status")).to_be_visible()
        assert main.evaluate("el => el.getAnimations({subtree: true}).length") == 0
        _area_action(area, "Fail")
        expect(area.get_by_role("alert")).to_be_visible()
        display = main.get_by_role("region", name="Layout and data display")
        targets = (
            main.locator("header").or_(display).locator("button, a[href], input, tr[aria-selected]")
        )
        assert targets.evaluate_all("""elements => {
            const boxes = elements.map(el => el.getBoundingClientRect());
            return boxes.every((a, i) => {
                if (a.width >= 24 && a.height >= 24) return true;
                const x = a.left + a.width / 2, y = a.top + a.height / 2;
                return boxes.every((b, j) => {
                    if (i === j) return true;
                    if (b.width < 24 || b.height < 24)
                        return Math.hypot(x-b.left-b.width/2, y-b.top-b.height/2) >= 24;
                    return Math.hypot(Math.max(b.left-x, 0, x-b.right),
                                      Math.max(b.top-y, 0, y-b.bottom)) >= 12;
                });
            });
        }""")
        page.emulate_media(forced_colors="active")
        for target in targets.all():
            if target.get_attribute("tabindex") != "-1":
                keyboard_reach(page, target)
                expect(target).to_have_css("outline-style", "solid")
        for selected in display.locator('[aria-selected="true"], [aria-pressed="true"]').all():
            expect(selected).to_have_css("outline-style", "solid")
        dot = (
            main.get_by_role("list", name="Session timeline").locator('[aria-hidden="true"]').first
        )
        expect(dot).to_have_css("outline-style", "solid")
        track = (
            main.get_by_role("group", name="Meters").locator('[aria-hidden="true"] > span').first
        )
        assert track.evaluate("""el => getComputedStyle(el).backgroundColor !==
            getComputedStyle(el.firstElementChild).backgroundColor""")


def _expect_token(element: Locator, prop: str, token: str) -> None:
    expected = element.evaluate(
        """(el, [prop, token]) => {
            const probe = document.createElement("div");
            probe.style.setProperty(prop, `var(--${token})`);
            document.body.appendChild(probe);
            const value = getComputedStyle(probe).getPropertyValue(prop);
            probe.remove();
            return value;
        }""",
        [prop, token],
    )
    expect(element).to_have_css(prop, expected)


def _check_page_header(page):
    title = page.get_by_role("heading", level=1, name="Component gallery", exact=True)
    expect(page.locator("h1")).to_have_count(1)
    expect(page.get_by_role("heading").first).to_have_text("Component gallery")
    expect(title).to_have_css("font-size", "24px")
    expect(title).to_have_css("font-weight", "650")
    expect(title).to_have_css("line-height", "28.8px")
    _expect_token(title, "font-family", "font-d")
    header = page.locator("header").filter(has=title)
    expect(header.locator("..")).to_have_css("padding", "18px 24px 20px")
    expect(header).to_have_css("margin-bottom", "14px")
    subtitle = header.get_by_text("Preview the shared Console components.")
    _expect_token(subtitle, "color", "fg-muted")
    expect(subtitle).to_have_css("margin-top", "4px")
    toggle = header.get_by_role("button", name="Compact header")
    expect(header.get_by_text("Regular", exact=True)).to_be_visible()
    actions = toggle.locator("../..")
    expect(actions).to_have_css("gap", "8px")
    right = "el => el.getBoundingClientRect().right"
    bottom = "el => el.getBoundingClientRect().bottom"
    assert actions.evaluate(right) == pytest.approx(header.evaluate(right), abs=1)
    assert actions.evaluate(bottom) == pytest.approx(subtitle.evaluate(bottom), abs=1)
    toggle.click()
    expect(title).to_have_css("font-size", "18px")
    expect(header.get_by_text("Compact", exact=True)).to_be_visible()
    expect(page.locator("h1")).to_have_count(1)
    expect(toggle).to_have_attribute("aria-pressed", "true")
    toggle.click()
    expect(title).to_have_css("font-size", "24px")


def _check_cards(section: Locator):
    grid = section.get_by_role("group", name="Card layouts").locator(":scope > div")
    full, minimal, plain, no_delta = grid.locator(":scope > *").all()
    expect(no_delta.get_by_text("Active agents", exact=True)).to_be_visible()
    expect(no_delta.get_by_text("vs. yesterday")).to_have_count(0)
    _expect_token(full, "background-color", "surface")
    _expect_token(full, "border-top-color", "line")
    _expect_token(full, "box-shadow", "shadow")
    expect(full).to_have_css("border-radius", "14px")
    expect(full).to_have_css("border-top-width", "1px")
    header, body = full.locator(":scope > *").all()
    expect(header).to_have_css("padding", "14px 16px 0px")
    expect(body).to_have_css("padding", "14px 16px 16px")
    title = header.get_by_role("heading", level=2, name="Sample dataset")
    expect(title).to_have_css("font-size", "14.5px")
    expect(title).to_have_css("font-weight", "650")
    expect(header.locator("svg")).to_be_visible()
    expect(header.get_by_role("link", name="View metrics")).to_be_visible()
    subtext = header.get_by_text("Updated just now")
    expect(subtext).to_have_css("font-size", "12px")
    _expect_token(subtext, "color", "fg-subtle")
    expect(minimal.get_by_role("heading", level=2)).to_be_visible()
    expect(plain.get_by_role("heading")).to_have_count(0)
    expect(plain.locator(":scope > *")).to_have_count(1)
    expect(section.get_by_test_id("flush-example").locator(":scope > *")).to_have_css(
        "padding", "0px"
    )
    number = minimal.get_by_text("12", exact=True)
    expect(number).to_have_css("font-size", "54px")
    expect(number).to_have_css("font-weight", "650")
    expect(number).to_have_css("font-variant-numeric", "tabular-nums")
    label = plain.get_by_text("Last turn · text · 00:38", exact=True)
    expect(label).to_have_css("text-transform", "uppercase")
    expect(label).to_have_css("font-weight", "700")
    expect(label).to_have_css("font-size", "10.5px")
    _expect_token(label, "color", "fg-subtle")
    rule = plain.get_by_role("separator")
    expect(rule).to_have_css("height", "1px")
    _expect_token(rule, "background-color", "line")


def _check_kpis(group: Locator, *, forced_colors: bool = False):
    cards = group.locator(":scope > div > *")
    expect(cards).to_have_count(4)
    first = cards.first
    expect(first).to_have_css("padding", "16px")
    label = first.get_by_text("Conversations", exact=True)
    expect(label).to_have_css("font-size", "12.5px")
    if not forced_colors:
        _expect_token(label, "color", "fg-muted")
    expect(first.locator("svg")).to_have_css("width", "14px")
    value = first.get_by_text("1,284", exact=True)
    expect(value).to_have_css("font-size", "30px")
    expect(value).to_have_css("font-weight", "650")
    expect(value).to_have_css("font-variant-numeric", "tabular-nums")
    _expect_token(value, "font-family", "font-d")
    comparison = first.get_by_text("vs. yesterday", exact=True)
    expect(comparison).to_have_css("font-size", "12px")
    if not forced_colors:
        _expect_token(comparison, "color", "fg-subtle")
    for text, spoken, ink in (
        ("▲ 8%, better", "up 8%, better", "ok-ink"),
        ("▼ 0.2 s, better", "down 0.2 s, better", "ok-ink"),
        ("▲ 3%, worse", "up 3%, worse", "danger-ink"),
        ("▼ 2%, worse", "down 2%, worse", "danger-ink"),
    ):
        delta = group.get_by_text(text, exact=True)
        expect(delta).to_be_visible()
        expect(delta).to_have_css("clip-path", "none")
        expect(delta).to_have_css("font-weight", "700")
        expect(delta).to_have_css("font-size", "12px")
        if not forced_colors:
            _expect_token(delta, "color", ink)
        expect(group.get_by_text(spoken, exact=True)).to_have_css("clip-path", "inset(50%)")
        snapshot = delta.locator("..").aria_snapshot()
        assert spoken in snapshot and text not in snapshot


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_layout_gallery_and_inclusive_grid_breakpoint(browser: Browser, gallery_host, theme):
    with browser.new_context(ignore_https_errors=True, color_scheme=theme) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.set_viewport_size({"width": 1181, "height": 900})
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        section = page.get_by_role("region", name="Layout and data display")
        kpis = section.get_by_role("group", name="KPI cards")
        _check_page_header(page)
        _check_cards(section)
        _check_kpis(kpis)
        layouts = section.get_by_role("group", name="Card layouts")
        for width, four, multi in (
            (1181, 4, 3),
            (1180, 2, 1),
            (769, 2, 1),
            (768, 1, 1),
            (320, 1, 1),
        ):
            page.set_viewport_size({"width": width, "height": 900})
            for group, count in ((kpis, four), (layouts, multi)):
                grid = group.locator(":scope > div")
                tracks = grid.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ')")
                assert len(tracks) == count
                assert grid.evaluate("el => el.scrollWidth <= el.clientWidth")
            wide, single = layouts.locator(":scope > div > *").all()[:2]
            if multi == 1:
                assert wide.bounding_box()["width"] == single.bounding_box()["width"]
            else:
                assert wide.bounding_box()["width"] >= 2 * single.bounding_box()["width"]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.emulate_media(forced_colors="active")
        _check_kpis(kpis, forced_colors=True)


def _check_table_styles(page, grid: Locator):
    headers = grid.get_by_role("columnheader")
    expect(headers).to_have_text(["Queue", "Calls", "Routing group"])
    for header in headers.all():
        expect(header).to_have_attribute("scope", "col")
        expect(header).to_have_css("white-space", "nowrap")
        expect(header).to_have_css("padding", "10px 12px")
        expect(header).to_have_css("font-size", "10.5px")
        expect(header).to_have_css("font-weight", "700")
        expect(header).to_have_css("text-transform", "uppercase")
        _expect_token(header, "color", "fg-subtle")
        _expect_token(header, "border-bottom-color", "line")
    cells = grid.get_by_role("gridcell")
    expect(cells).to_have_count(9)
    expect(cells.first).to_have_css("padding", "9px 12px")
    expect(cells.first).to_have_css("border-bottom-width", "1px")
    _expect_token(cells.first, "border-bottom-color", "line-soft")
    expect(cells.last).to_have_css("border-bottom-width", "0px")
    for number in (headers.nth(1), cells.nth(1)):
        expect(number).to_have_css("text-align", "end")
        expect(number).to_have_css("font-variant-numeric", "tabular-nums")

    empty = page.get_by_role("table", name="Archived queues")
    message = empty.get_by_role("cell")
    expect(message).to_have_text("No archived queues")
    expect(message).to_have_attribute("colspan", "2")
    expect(message).to_have_css("white-space", "nowrap")
    notes = page.get_by_role("table", name="Queue notes")
    expect(notes.get_by_role("columnheader")).to_have_count(2)
    expect(notes.locator("[aria-selected], [tabindex]")).to_have_count(0)
    page.set_viewport_size({"width": 320, "height": 700})
    note = notes.get_by_role("cell").last
    expect(note).to_have_css("white-space", "normal")
    lines = """el => {
        const range = document.createRange();
        range.selectNodeContents(el);
        return range.getClientRects().length;
    }"""
    assert note.evaluate(lines) > 1
    assert notes.get_by_role("cell").first.evaluate(lines) == 1
    expect(cells.last).to_have_css("white-space", "nowrap")
    assert grid.locator("..").evaluate("el => el.scrollWidth > el.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def _press(page, key: str, times: int):
    for _ in range(times):
        page.keyboard.press(key)


def _check_grid_navigation(page, grid: Locator, other: Locator):
    first, middle, last = grid.locator("tbody tr").all()
    expect(grid.get_by_role("row", selected=True)).to_have_count(1)
    expect(middle).to_have_attribute("aria-selected", "true")
    assert "[selected]" in middle.aria_snapshot()
    _expect_token(middle, "background-color", "sel-bg")
    bar = middle.locator("td").first
    assert bar.evaluate("""el => {
        const style = getComputedStyle(el, '::before');
        const probe = document.createElement('span');
        probe.style.color = 'var(--voice)';
        el.appendChild(probe);
        const matches = style.width === '3px'
            && style.backgroundColor === getComputedStyle(probe).color;
        probe.remove();
        return matches;
    }""")
    first.hover()
    _expect_token(first, "background-color", "hover")
    before = page.get_by_role("button", name="Remove selected queue")
    before.focus()
    for key, target in (
        ("Tab", page.get_by_role("region", name="Queues data", exact=True)),
        ("Tab", middle),
        ("ArrowUp", first),
        ("ArrowUp", first),
        ("End", last),
        ("ArrowDown", last),
        ("Home", first),
        ("ArrowDown", middle),
        ("ArrowDown", last),
    ):
        page.keyboard.press(key)
        expect(target).to_be_focused()
        expect(target).to_have_attribute("tabindex", "0")
        expect(grid.locator('[tabindex="0"]')).to_have_count(1)
        expect(target).to_have_css("outline-style", "solid")
        expect(target).to_be_in_viewport()
        expect(middle).to_have_attribute("aria-selected", "true")
    _press(page, "Tab", 2)
    expect(other.locator("tbody tr").first).to_be_focused()
    expect(other.get_by_role("row", selected=True)).to_have_count(0)
    _press(page, "Shift+Tab", 2)
    expect(middle).to_be_focused()
    _press(page, "Shift+Tab", 2)
    expect(before).to_be_focused()
    expect(page.get_by_text("Queue activations: 0", exact=True)).to_be_visible()


def _check_grid_activation(page, grid: Locator, other: Locator):
    announcement = grid.locator("..").locator('[aria-live="polite"]')
    expect(announcement).to_have_text("")
    billing = grid.get_by_role("row").filter(has_text="Billing")
    returns = grid.get_by_role("row").filter(has_text="Returns")
    remove = page.get_by_role("button", name="Remove selected queue")
    remove.focus()
    # The scroll area is a stop before the rows.
    _press(page, "Tab", 2)
    for count, (move, key, target) in enumerate(
        [("Home", "Enter", billing), ("End", "Space", returns)], start=1
    ):
        page.keyboard.press(move)
        expect(announcement).to_have_text("")
        page.keyboard.press(key)
        expect(target).to_be_focused()
        expect(target).to_have_attribute("aria-selected", "true")
        expect(announcement).to_have_text("Row 1 selected" if key == "Enter" else "Row 3 selected")
        expect(grid.get_by_role("row", selected=True)).to_have_count(1)
        expect(page.get_by_text(f"Queue activations: {count}", exact=True)).to_be_visible()
    billing.get_by_role("gridcell").last.click()
    expect(billing).to_be_focused()
    expect(billing).to_have_attribute("aria-selected", "true")
    expect(announcement).to_have_text("Row 1 selected")
    expect(other.locator("..").locator('[aria-live="polite"]')).to_have_text("")
    expect(page.get_by_text("Queue activations: 3", exact=True)).to_be_visible()
    _press(page, "Tab", 2)
    page.keyboard.press("End")
    page.keyboard.press("Space")
    expect(other.locator("tbody tr").last).to_have_attribute("aria-selected", "true")
    expect(billing).to_have_attribute("aria-selected", "true")

    reverse = page.get_by_role("button", name="Reverse queues")
    reverse.click()
    expect(reverse).to_be_focused()
    expect(announcement).to_have_text("")
    expect(grid.locator("tbody tr").last).to_contain_text("Billing")
    expect(billing).to_have_attribute("tabindex", "0")
    expect(billing).to_have_attribute("aria-selected", "true")
    remove.click()
    expect(remove).to_be_focused()
    expect(remove).to_be_disabled()
    page.keyboard.press("Enter")
    expect(grid.locator("tbody tr")).to_have_count(2)
    expect(billing).to_have_count(0)
    expect(grid.get_by_role("row", selected=True)).to_have_count(0)
    _press(page, "Tab", 2)
    expect(returns).to_be_focused()
    expect(page.get_by_text("Queue activations: 3", exact=True)).to_be_visible()
    for _ in range(2):
        page.keyboard.press("Enter")
        remove.click()
        _press(page, "Tab", 2)
    # An empty grid has no row to stop at.
    page.keyboard.press("Tab")
    expect(other.locator("tbody tr").last).to_be_focused()
    expect(grid.locator("[aria-selected], [tabindex]")).to_have_count(0)
    expect(grid.get_by_text("No queues left")).to_be_visible()
    expect(page.get_by_text("Queue activations: 5", exact=True)).to_be_visible()
    page.get_by_role("button", name="Reset queues").click()
    expect(grid.get_by_role("row", selected=True)).to_contain_text("Support")
    expect(grid.locator('[tabindex="0"]')).to_have_count(1)


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_tables_and_independent_single_select_grids(browser: Browser, gallery_host, theme):
    with browser.new_context(ignore_https_errors=True, color_scheme=theme) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        grid = page.get_by_role("grid", name="Queues", exact=True)
        other = page.get_by_role("grid", name="Channels", exact=True)
        expect(grid).to_be_visible()
        _check_grid_navigation(page, grid, other)
        _check_table_styles(page, grid)
        _check_grid_activation(page, grid, other)


def _check_icon_catalogue(page):
    catalogue = page.get_by_role("list", name="Design symbols")
    expect(catalogue.get_by_role("listitem")).to_have_count(52)
    drawings = catalogue.evaluate("""list => Array.from(list.children, item => ({
        name: item.innerText.trim(),
        icons: Array.from(item.querySelectorAll('svg'), svg => ({
            attrs: Object.fromEntries(Array.from(svg.attributes, a => [a.name, a.value])),
            shapes: Array.from(svg.children, shape => [shape.localName,
                Object.fromEntries(Array.from(shape.attributes, a => [a.name, a.value]))])
        }))
    }))""")
    for size in (11, 14, 18, 22):
        by_name = {}
        for item in drawings:
            assert len(item["icons"]) == 4
            (svg,) = [s for s in item["icons"] if s["attrs"]["width"] == str(size)]
            assert {
                "height": str(size),
                "viewBox": "0 0 24 24",
                "aria-hidden": "true",
                "stroke": "currentColor",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
                "stroke-width": "2.2" if size == 11 else "1.75",
                "fill": "none",
            }.items() <= svg["attrs"].items()
            by_name[item["name"]] = svg["shapes"]
        assert_design_drawings(by_name)
    filled = page.get_by_role("group", name="Filled symbols").locator("svg")
    expect(filled).to_have_count(2)
    for svg in filled.all():
        expect(svg).to_have_attribute("fill", "currentColor")
    tiles = page.get_by_role("list", name="Icon tiles")
    for tone in ("ok", "warn", "voice", "danger", "agent", "text", "tool", "neutral"):
        row = tiles.get_by_role("listitem").filter(has_text=tone)
        for tile, (size, radius, inner) in zip(
            row.locator("svg").all(), [(28, 8, 14), (30, 9, 14), (42, 12, 22)], strict=True
        ):
            expect(tile).to_have_attribute("aria-hidden", "true")
            expect(tile).to_have_css("width", f"{inner}px")
            box = tile.locator("..")
            expect(box).to_have_css("width", f"{size}px")
            expect(box).to_have_css("height", f"{size}px")
            expect(box).to_have_css("border-radius", f"{radius}px")
            _expect_token(box, "color", "fg-2" if tone == "neutral" else f"{tone}-ink")
            _expect_token(
                box, "background-color", "surface-3" if tone == "neutral" else f"{tone}-soft"
            )


def _check_tile_groups(page):
    groups = {"Persona": 3, "Estimates": 3, "Key values": 4, "Metrics": 2}
    tracks = "el => getComputedStyle(el).gridTemplateColumns.split(' ').length"
    for name, columns in groups.items():
        group = page.get_by_role("group", name=name, exact=True)
        assert group.evaluate(tracks) == columns
        expect(group).to_have_css("gap", "8px")
        first = group.locator(":scope > *").first
        _expect_token(first, "background-color", "surface-2")
        _expect_token(first, "border-top-color", "line")
        _expect_token(first.locator(":scope > *").first, "color", "fg-subtle")
    persona = page.get_by_role("group", name="Persona")
    name = persona.get_by_text("International customer support", exact=False)
    expect(name.locator("..")).to_have_css("border-radius", "9px")
    expect(name).to_have_css("font-size", "13px")
    expect(name).to_have_css("font-weight", "600")
    expect(name).to_have_css("text-overflow", "ellipsis")
    estimate = page.get_by_role("group", name="Estimates").get_by_text("42 min")
    expect(estimate.locator("..")).to_have_css("border-radius", "10px")
    expect(estimate).to_have_css("white-space", "nowrap")
    expect(estimate).to_have_css("font-variant-numeric", "tabular-nums")
    expect(estimate).to_have_css("font-size", "15px")
    metrics = page.get_by_role("group", name="Metrics", exact=True)
    expect(metrics.get_by_text("0.9 s of 10 s")).to_be_visible()
    expect(metrics.locator('[aria-hidden="true"]')).to_have_count(2)
    page.set_viewport_size({"width": 320, "height": 800})
    for group_name, columns in groups.items():
        group = page.get_by_role("group", name=group_name, exact=True)
        assert group.evaluate(tracks) < columns
        assert group.evaluate("el => el.scrollWidth <= el.clientWidth")
    assert name.evaluate("el => el.scrollWidth > el.clientWidth")
    assert "International customer support" in persona.aria_snapshot()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def _check_facts_and_checks(page):
    facts = page.locator("dl").filter(has_text="Retention")
    expect(facts.get_by_role("term")).to_have_text(["Retention", "Access", "Reference"])
    term = facts.locator("dt").first
    _expect_token(term, "color", "fg-subtle")
    expect(term).to_have_css("width", "96px")
    values = facts.get_by_role("definition")
    expect(values).to_have_count(3)
    expect(values.first).to_have_css("font-size", "12.5px")
    expect(values.nth(1)).to_contain_text("Private")
    copy = values.last.get_by_role("button", name="Copy reference")
    expect(copy.locator("svg")).to_have_attribute("aria-hidden", "true")
    for group in ("Checks", "Checklist"):
        items = page.get_by_role("list", name=group, exact=True).get_by_role("listitem")
        for index, (state, token, symbol) in enumerate(
            [
                ("Warning", "warn-ink", "i-warn"),
                ("Done", "ok-ink", "i-check"),
                ("Pending", "fg-muted", "i-clock"),
            ]
        ):
            item = items.nth(index)
            assert state in item.aria_snapshot()
            svg = item.locator("svg")
            expect(svg).to_have_css("width", "14px")
            _expect_token(svg, "color", token)
            original = page.get_by_role("list", name="Design symbols").get_by_text(
                symbol, exact=True
            )
            assert svg.inner_html() == original.locator("..").locator("svg").first.inner_html()
    checklist = page.get_by_role("list", name="Checklist")
    expect(checklist.get_by_text("Validation", exact=True)).to_have_css("font-weight", "700")
    _expect_token(checklist.get_by_text("Two open warnings"), "color", "fg-subtle")


def _check_list_variants(page):
    bordered = page.get_by_role("list", name="Bordered rows").get_by_role("listitem").first
    expect(bordered).to_have_css("padding", "9px 10px")
    expect(bordered).to_have_css("border-radius", "10px")
    _expect_token(bordered, "background-color", "surface-2")
    expect(bordered.locator("svg").first.locator("..")).to_have_css("width", "30px")
    title = bordered.get_by_text("International support desk", exact=False)
    detail = bordered.get_by_text("Available for incoming calls", exact=False)
    for text in (title, detail):
        expect(text).to_have_css("text-overflow", "ellipsis")
        assert text.evaluate("el => el.scrollWidth > el.clientWidth")
        assert text.text_content() in bordered.aria_snapshot()
    expect(title).to_have_css("font-weight", "700")
    expect(detail).to_have_css("font-size", "12px")
    _expect_token(detail, "color", "fg-subtle")
    divided = page.get_by_role("list", name="Divided rows").get_by_role("listitem")
    expect(divided.first).to_have_css("border-bottom-width", "1px")
    _expect_token(divided.first, "border-bottom-color", "line-soft")
    expect(divided.last).to_have_css("border-bottom-width", "0px")
    expect(page.get_by_role("list", name="Plain rows")).to_have_css("gap", "11px")


def _check_pressed_rows(page):
    profiles = page.get_by_role("list", name="Profiles")
    first, second, _ = profiles.get_by_role("button").all()
    new = profiles.get_by_role("button", name="Create profile")
    expect(first).to_have_css("padding", "8px")
    expect(first).to_have_css("border-radius", "10px")
    expect(first).to_have_attribute("aria-pressed", "true")
    expect(second).to_have_attribute("aria-pressed", "false")
    second.hover()
    _expect_token(second, "background-color", "hover")
    first.focus()
    page.keyboard.press("Tab")
    expect(second).to_be_focused()
    expect(second).to_have_css("outline-style", "solid")
    page.keyboard.press("Space")
    expect(second).to_have_attribute("aria-pressed", "true")
    expect(second.locator("svg")).to_have_count(2)
    expect(first.locator("svg")).to_have_count(1)
    _expect_token(second, "background-color", "sel-bg")
    _expect_token(second, "border-top-color", "voice-line")
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Enter")
    expect(first).to_have_attribute("aria-pressed", "true")
    expect(second).to_have_attribute("aria-pressed", "false")
    second.click()
    expect(first).to_have_attribute("aria-pressed", "false")
    page.keyboard.press("Tab")
    expect(new).to_be_focused()
    expect(new).to_have_css("border-top-style", "dashed")
    _expect_token(new, "border-top-color", "line-strong")
    _expect_token(new, "color", "fg-2")
    page.keyboard.press("Enter")
    expect(profiles.get_by_role("button", pressed=True)).to_contain_text("New profile 1")
    new.click()
    expect(profiles.get_by_role("button", pressed=True)).to_contain_text("New profile 2")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_collections_and_original_design_symbols(browser: Browser, gallery_host, theme):
    with browser.new_context(ignore_https_errors=True, color_scheme=theme) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        _check_icon_catalogue(page)
        _check_facts_and_checks(page)
        _check_tile_groups(page)
        _check_list_variants(page)
        _check_pressed_rows(page)


def _check_meters(group: Locator):
    samples = [
        ("Agent 60% · target 75%", 6, [("agent", 60)], 75),
        ("Voice 35% · text 25% · tools 20%", 7, [("voice", 35), ("text", 25), ("tool", 20)], None),
        ("Muted 40% · warning 80% · target 100%", 8, [("fg-muted", 40), ("warn", 60)], 100),
        ("0% · target 0%", 6, [], 0),
        ("No value", 6, [], None),
    ]
    for label, height, segments, target in samples:
        value = group.get_by_text(label, exact=True)
        expect(value).to_be_visible()
        assert label in group.aria_snapshot()
        drawing = value.locator("..").locator('[aria-hidden="true"]')
        expect(drawing).to_have_css("height", f"{height}px")
        track = drawing.locator(":scope > span").first
        _expect_token(track, "background-color", "surface-3")
        _expect_token(track, "border-radius", "r-pill")
        bounds = track.bounding_box()
        assert bounds and bounds["height"] == height
        previous = None
        for fill, (tone, percent) in zip(track.locator("span").all(), segments, strict=True):
            _expect_token(fill, "background-color", tone)
            expect(fill).to_have_css("opacity", "0.8" if tone == "text" else "1")
            box = fill.bounding_box()
            assert box and box["width"] == pytest.approx(bounds["width"] * percent / 100, abs=2)
            assert box["x"] + box["width"] <= bounds["x"] + bounds["width"] + 0.1
            if previous is not None:
                assert box["x"] - previous == pytest.approx(2)
            previous = box["x"] + box["width"]
        marker = drawing.locator(":scope > span + span")
        if target is None:
            expect(marker).to_have_count(0)
            continue
        _expect_token(marker, "background-color", "fg-muted")
        box = marker.bounding_box()
        assert box and box["width"] == 2 and box["height"] == height + 6
        assert box["y"] == bounds["y"] - 3
        left = min(bounds["width"] - 2, max(0, bounds["width"] * target / 100 - 1))
        assert box["x"] - bounds["x"] == pytest.approx(left, abs=0.02)


def _check_timeline(events: Locator):
    assert events.evaluate("el => el.tagName") == "OL"
    expected = [
        ("23:41:02", "Session started", "Voice · R13", "voice"),
        ("+0:04", "Message received", "Text · invoice question", "text"),
        ("+0:05", "Agent replied", "Billing agent", "agent"),
        ("+0:06", "Tool finished", "lookup_invoice · 380 ms · ok", "tool"),
        ("+0:07", "Waiting", "Caller paused", "fg-muted"),
        ("+3:12", "Goodbye", "Resolved", "ok"),
    ]
    expect(events.locator("time")).to_have_attribute("datetime", "2026-11-11T22:41:02Z")
    assert events.locator("li").evaluate_all(
        'rows => rows.map(row => getComputedStyle(row, "::before").borderInlineStartWidth)'
    ) == ["1px"] * (len(expected) - 1) + ["0px"]
    for row, (clock, title, detail, tone) in zip(
        events.get_by_role("listitem").all(), expected, strict=True
    ):
        snapshot = row.aria_snapshot()
        assert snapshot.index(clock) < snapshot.index(title) < snapshot.index(detail)
        stamp = row.locator(":scope > :first-child")
        expect(stamp).to_have_css("width", "56px")
        expect(stamp).to_have_css("text-align", "end")
        expect(stamp).to_have_css("font-variant-numeric", "tabular-nums")
        dot = row.locator('[aria-hidden="true"]')
        expect(dot).to_have_css("width", "11px")
        expect(dot).to_have_css("height", "11px")
        _expect_token(dot, "background-color", tone)
        _expect_token(dot, "outline-color", "surface")
        expect(row.get_by_text(title, exact=True)).to_have_css("font-weight", "700")
        _expect_token(row.get_by_text(detail, exact=True), "color", "fg-subtle")


def _check_audit(page):
    audit = page.get_by_role("list", name="Audit log", exact=True)
    expect(audit).to_have_css("border-top-width", "1px")
    _expect_token(audit, "border-top-color", "line-soft")
    expected = [
        ("23:43", "i-user", "You changed the voice idle timeout to 45 s."),
        ("23:41", "i-quality", "The billing agent passed review."),
    ]
    for row, (clock, symbol, sentence) in zip(
        audit.get_by_role("listitem").all(), expected, strict=True
    ):
        snapshot = row.aria_snapshot()
        assert snapshot.index(clock) < snapshot.index(sentence)
        expect(row.locator("time")).to_have_text(clock)
        expect(row.locator(":scope > :first-child")).to_have_css("width", "44px")
        svg = row.locator("svg")
        expect(svg).to_have_attribute("aria-hidden", "true")
        expect(svg).to_have_css("width", "14px")
        _expect_token(svg, "color", "fg-subtle")
        original = page.get_by_role("list", name="Design symbols").get_by_text(symbol, exact=True)
        assert svg.inner_html() == original.locator("..").locator("svg").first.inner_html()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_meters_timeline_and_audit(browser: Browser, gallery_host, theme):
    with browser.new_context(
        ignore_https_errors=True, color_scheme=theme, timezone_id="Europe/Berlin"
    ) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        group = page.get_by_role("group", name="Meters", exact=True)
        timeline = page.get_by_role("list", name="Session timeline", exact=True)
        _check_meters(group)
        _check_timeline(timeline)
        _check_audit(page)
        page.set_viewport_size({"width": 320, "height": 800})
        for block in (group, timeline, page.get_by_role("list", name="Audit log")):
            assert block.evaluate("el => el.scrollWidth <= el.clientWidth")


def _area_action(area: Locator, name: str):
    area.get_by_role("button", name=name, exact=True).press("Enter")


def _check_area_delay(page, area: Locator, sibling: Locator):
    status = area.get_by_role("status")
    _area_action(area, "Load")
    page.clock.run_for(999)
    expect(status).to_have_count(0)
    _area_action(area, "Complete")
    expect(area.get_by_text("Datasets loaded.")).to_be_visible()
    page.clock.run_for(1001)
    expect(status).to_have_count(0)

    _area_action(area, "Load")
    page.clock.run_for(500)
    _area_action(sibling, "Load")
    page.clock.run_for(499)
    expect(page.get_by_test_id("page-loading")).to_have_count(0)
    page.clock.run_for(1)
    expect(status).to_have_text("Loading")
    expect(status.locator(".rt-Spinner")).to_be_visible()
    compact = sibling.get_by_role("status")
    page.clock.run_for(499)
    expect(compact).to_have_count(0)
    page.clock.run_for(1)
    expect(compact).to_have_text("Loading")
    assert compact.bounding_box()["height"] < status.bounding_box()["height"]
    _area_action(sibling, "Complete")
    expect(compact).to_have_count(0)
    expect(status).to_be_visible()


def _check_area_retry(page, area: Locator, sibling: Locator):
    alert = area.get_by_role("alert")
    status = area.get_by_role("status")
    for attempt in (1, 2):
        _area_action(area, "Fail")
        expect(status).to_have_count(0)
        expect(alert).to_contain_text("Datasets unavailable")
        _expect_token(alert, "background-color", "danger-soft")
        _expect_token(alert, "color", "danger-ink")
        for detail in ("RuntimeError", "503", "trace-private", "request-private"):
            assert detail not in area.inner_text() and detail not in area.aria_snapshot()
        _area_action(alert, "Retry")
        expect(alert).to_have_count(0)
        expect(area.get_by_text(f"Retries: {attempt}", exact=True)).to_be_visible()
        page.clock.run_for(999)
        expect(status).to_have_count(0)
        page.clock.run_for(1)
        expect(status).to_have_text("Loading")
        expect(sibling.get_by_text("Retries: 0")).to_be_visible()
        expect(sibling.get_by_text("Runs loaded.")).to_be_visible()
    _area_action(area, "Complete")
    expect(area.get_by_text("Datasets loaded.")).to_be_visible()
    expect(status).to_have_count(0)
    expect(alert).to_have_count(0)


def _check_empty_and_notices(page, area: Locator, sibling: Locator):
    for owner, title in ((area, "No datasets yet"), (sibling, "No runs yet")):
        _area_action(owner, "Empty")
        empty = owner.get_by_role("group", name=title)
        expect(empty.get_by_text(title, exact=True)).to_be_visible()
        expect(empty.locator("p")).to_be_visible()
        tile = empty.locator("svg").locator("..")
        _expect_token(tile, "background-color", "surface-3")
        _expect_token(tile, "color", "fg-2")
    expect(sibling.get_by_role("group", name="No runs yet").get_by_role("button")).to_have_count(0)
    _area_action(area, "Create dataset")
    expect(area.get_by_text("Datasets loaded.")).to_be_visible()
    expect(sibling.get_by_text("No runs yet")).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 800})
    for kind, family, sentence in (
        ("Info", "voice", "These examples use sample data."),
        ("Warning", "warn", "The runtime can't be reached. Settings are read-only."),
        ("Danger", "danger", "Your changes could not be saved."),
    ):
        notice = page.get_by_role("note", name=kind)
        expect(notice.locator("svg")).to_have_attribute("aria-hidden", "true")
        expect(notice.locator("svg")).to_have_css("width", "18px")
        expect(notice).to_have_text(sentence)
        _expect_token(notice, "color", f"{family}-ink")
        _expect_token(notice, "background-color", f"{family}-ghost")
        _expect_token(notice, "border-top-color", f"{family}-line")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_independent_data_areas_and_notices(browser: Browser, gallery_host, theme):
    with browser.new_context(ignore_https_errors=True, color_scheme=theme) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.clock.install(time="2026-11-11T10:00:00Z")
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        page.clock.pause_at("2026-11-11T10:01:00Z")
        area = page.get_by_role("region", name="Datasets · page area")
        sibling = page.get_by_role("region", name="Runs · card area")
        expect(area).to_be_visible()
        expect(sibling).to_be_visible()
        _check_area_delay(page, area, sibling)
        _check_area_retry(page, area, sibling)
        _check_empty_and_notices(page, area, sibling)


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize(
    ("zone", "clock", "name", "date", "summer"),
    [
        ("Europe/Berlin", "00:00:07", "CET", "1 Jan", "14:00:00 CEST"),
        ("UTC", "23:00:07", "UTC", "31 Dec", "12:00:00 UTC"),
        ("Asia/Kathmandu", "04:45:07", "UTC+5:45", "1 Jan", "17:45:00 UTC+5:45"),
        ("America/New_York", "18:00:07", "UTC-5", "31 Dec", "08:00:00 UTC-4"),
    ],
)
def test_browser_local_time_modes_and_hydration(
    browser: Browser, gallery_host, theme, zone, clock, name, date, summer
):
    with browser.new_context(
        ignore_https_errors=True, timezone_id=zone, locale="en-US", color_scheme=theme
    ) as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.clock.set_fixed_time("2026-12-31T23:30:00Z")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.add_init_script("""
            const observer = new MutationObserver(() => {
                const stamp = document.querySelector('[aria-label="Browser time"] dd');
                if (stamp?.textContent) {
                    window.initialTime = stamp.textContent;
                    observer.disconnect();
                }
            });
            observer.observe(document, {childList: true, subtree: true});
        """)
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        expect(page.locator("html")).to_contain_class(theme)
        examples = page.get_by_role("group", name="Browser time")
        fields = examples.locator("dd")
        expect(fields).to_have_text(
            [clock[:5], clock, date, name, clock[:5], f"{date}, {clock} {name}"]
        )
        assert page.evaluate("window.initialTime") == "–"
        instant = examples.get_by_label("ISO instant")
        expect(instant).to_have_value("2026-12-31T23:00:07Z")
        instant.fill("2026-12-07T12:00:00+01:00")
        expect(fields.nth(2)).to_have_text("7 Dec 2026" if date == "1 Jan" else "7 Dec")
        instant.fill("2027-01-02T12:00:00Z")
        expect(fields.nth(2)).to_have_text("2 Jan" if date == "1 Jan" else "2 Jan 2027")
        instant.fill("2026-07-01T12:00:00Z")
        expect(fields.nth(5)).to_contain_text(
            f"1 Jul{' 2026' if date == '1 Jan' else ''}, {summer}"
        )
        assert not errors


def test_browser_time_reacts_to_dst_offsets_and_invalid_instants(browser: Browser, gallery_host):
    with browser.new_context(ignore_https_errors=True, timezone_id="Europe/Berlin") as context:
        context.add_cookies(gallery_host["sessions"]["gallery-user"])
        page = context.new_page()
        page.clock.set_fixed_time("2026-11-11T10:00:00Z")
        page.goto(gallery_host["ui"] + "/gallery", wait_until="networkidle")
        examples = page.get_by_role("group", name="Browser time")
        instant = examples.get_by_label("ISO instant")
        fields = examples.locator("dd")
        for value, stamp in (
            ("2026-12-31T22:59:59.999999Z", "31 Dec, 23:59:59 CET"),
            ("2026-12-31T23:00:00Z", "1 Jan 2027, 00:00:00 CET"),
            ("2026-03-29T00:59:59Z", "29 Mar, 01:59:59 CET"),
            ("2026-03-29T01:00:00Z", "29 Mar, 03:00:00 CEST"),
            ("2026-10-25T02:30:00+02:00", "25 Oct, 02:30:00 CEST"),
            ("2026-10-25T02:30:00+01:00", "25 Oct, 02:30:00 CET"),
            ("2024-02-29T23:43:02+01:00", "29 Feb 2024, 23:43:02 CET"),
        ):
            instant.fill(value)
            expect(fields.last).to_have_text(stamp)
        for value, recent in (
            ("2026-11-10T23:00:00Z", "00:00"),
            ("2026-11-10T22:59:59Z", "10 Nov"),
            ("2025-11-11T10:00:00Z", "11 Nov 2025"),
        ):
            instant.fill(value)
            expect(fields.nth(4)).to_have_text(recent)
        for invalid in (
            "2026-02-29T10:00:00Z",
            "2026-04-31T23:59:59Z",
            "2026-11-11T10:00:00",
            "2026-11-11",
            "2026-11-11T24:01:00Z",
            "2026-11-11T10:00:00+25:00",
            "not an instant",
            "",
        ):
            instant.fill(invalid)
            expect(fields).to_have_text(["–"] * 6)
        instant.fill("2026-11-11T10:00:00Z")
        expect(fields.last).to_have_text("11 Nov, 11:00:00 CET")
