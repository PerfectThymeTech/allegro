"""Formatted text replies in the Test console: the browser engine renders `text.formatted` trees."""

import pytest
from playwright.sync_api import Error, Page

pytestmark = pytest.mark.browser

TREE = {
    "type": "root",
    "children": [
        {"type": "h2", "children": ["Options"]},
        {
            "type": "ul",
            "children": [
                {"type": "li", "children": ["first"]},
                {"type": "li", "children": [{"type": "strong", "children": ["second"]}]},
            ],
        },
        {
            "type": "table",
            "children": [
                {
                    "type": "thead",
                    "children": [
                        {"type": "tr", "children": [{"type": "th", "children": ["Plan"]}]}
                    ],
                },
                {
                    "type": "tbody",
                    "children": [
                        {"type": "tr", "children": [{"type": "td", "children": ["Basic"]}]}
                    ],
                },
            ],
        },
        {
            "type": "p",
            "children": [
                {"type": "a", "href": "https://example.com/docs", "children": ["docs"]},
                {"type": "a", "href": "javascript:alert(1)", "children": ["script"]},
                {"type": "a", "href": "data:text/html,<b>x</b>", "children": ["data"]},
                {"type": "a", "href": "http://example.com/", "children": ["plain"]},
            ],
        },
    ],
}


def render(page: Page, tree: dict, css: str = "", console: str = "legacy") -> list[str]:
    from management_app.components.lab_audio_js import LAB_CODE
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    requests: list[str] = []
    page.on("request", lambda request: requests.append(request.url))
    page.route("https://example.com/**", lambda route: route.abort())
    page.route("http://example.com/**", lambda route: route.abort())
    # The same container attributes as `#test-messages` on the Test page.
    page.set_content(
        '<div id="test-messages" role="log" aria-label="Conversation" aria-live="polite"></div>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE + LAB_CODE)
    if css:
        page.add_style_tag(content=css)
    page.evaluate(
        """([tree, console]) => {
        const events = {begin: () => {}, control: () => {}};
        const engine = console === 'v2' ? createLabEngine(events) : new CallerTestEngine(events);
        engine.terminal = false; engine.mode = 'text'; engine.epoch = 1;
        engine.snapshot = {status: 'ready', mode: 'text', sessionId: 'fixture', generation: 1};
        engine.socket = {readyState: 1, bufferedAmount: 0, send: () => {}, close: () => {}};
        let sequence = 1;
        const receive = (type, fields) => engine.message(JSON.stringify({type,
            sequence: ++sequence, generation: 1, sessionId: 'fixture', ...fields}), 1);
        receive('text.delta', {messageId: 'reply', text: '## Options'});
        receive('text.completed', {messageId: 'reply', text: ''});
        receive('text.formatted', {messageId: 'reply', tree});
    }""",
        [tree, console],
    )
    return requests


def test_reply_with_a_list_and_a_table_renders_formatted(page: Page):
    render(page, TREE)
    row = page.locator("#test-messages > div[data-formatted='true']")
    assert row.count() == 1
    assert page.locator("#test-messages > p").count() == 0
    assert row.locator("h2").inner_text() == "Options"
    assert row.locator("ul > li").count() == 2
    assert row.locator("ul > li > strong").inner_text() == "second"
    assert row.locator("table thead th").inner_text() == "Plan"
    assert row.locator("table tbody td").inner_text() == "Basic"


def test_lists_headings_and_tables_stay_visible_under_the_app_css_reset(page: Page):
    from pathlib import Path

    import reflex_base

    from management_app import theme

    reset = Path(reflex_base.__file__).parent / ".templates/web/styles/__reflex_style_reset.css"
    # The app loads its token stylesheet beside the reset; the rendered tree uses its tokens.
    render(page, TREE, reset.read_text(encoding="utf-8") + theme.theme_css())
    row = page.locator("#test-messages > div[data-formatted='true']")
    style = "(element, name) => getComputedStyle(element)[name]"
    assert row.locator("ul").evaluate(style, "listStyleType") == "disc"
    assert row.locator("ul").evaluate(style, "paddingInlineStart") != "0px"
    assert row.locator("h2").evaluate(style, "fontWeight") == "700"
    assert row.locator("td").evaluate(style, "borderTopStyle") == "solid"


def test_unsafe_links_are_neither_clickable_nor_loaded(page: Page):
    requests = render(page, TREE)
    row = page.locator("#test-messages > div[data-formatted='true']")
    hrefs = row.locator("a").evaluate_all("links => links.map(link => link.href)")
    assert hrefs == ["https://example.com/docs"]
    for label in ("script", "data", "plain"):
        assert row.get_by_text(label, exact=True).count() == 1
    assert requests == []


@pytest.mark.parametrize("console", ["legacy", "v2"])
def test_images_in_a_reply_are_links_that_load_nothing(page: Page, console):
    from management_app.services.formatted_text import to_tree

    address = f"https://example.com/{'long' * 40}.png"
    tree = to_tree(
        f"[docs](https://example.com/docs) ![chart](https://example.com/chart.png) ![]({address}) "
        "![insecure](http://example.com/i.png) ![inline](data:image/png;base64,AAAA)"
    )
    page.set_viewport_size({"width": 320, "height": 600})
    requests = render(page, tree, console=console)
    row = page.locator("#test-messages")
    links = row.locator("a")
    assert links.all_inner_texts() == ["docs", "chart", address]
    assert links.evaluate_all("links => links.map(link => link.href)") == [
        "https://example.com/docs",
        "https://example.com/chart.png",
        address,
    ]
    for name, value in (
        ("target", "_blank"),
        ("rel", "noopener noreferrer"),
        ("referrerpolicy", "no-referrer"),
    ):
        assert (
            links.evaluate_all("(links, name) => links.map(link => link.getAttribute(name))", name)
            == [value] * 3
        )
    for label in ("insecure", "inline"):
        assert row.get_by_text(label, exact=True).count() == 1
    assert row.locator("img").count() == 0
    assert row.evaluate("row => row.scrollWidth <= row.clientWidth")
    assert requests == []


def test_messages_keep_the_log_role_and_polite_announcements(page: Page):
    render(page, TREE)
    messages = page.locator("#test-messages")
    assert messages.get_attribute("role") == "log"
    assert messages.get_attribute("aria-live") == "polite"


@pytest.fixture
def lab_thread(page: Page):
    from management_app.components.lab_audio_js import LAB_CODE
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(
        '<div id="test-session" hidden><span id="test-elapsed"></span>'
        '<span id="test-agent-label">Agent</span></div>'
        '<div id="test-messages" style="height:90px;overflow:auto" tabindex="0"></div>'
        '<div id="test-completion"></div>'
        '<div id="test-turn-samples" hidden><button></button></div>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE + LAB_CODE)
    page.evaluate("""() => {
        window.engine = createLabEngine({begin: () => {}, control: () => {}});
        engine.terminal = false;
        engine.snapshot = {status: 'ready', sessionId: 'fixture', generation: 1};
        let sequence = 1;
        window.receive = (type, fields) => engine.message(JSON.stringify({type,
            sequence: ++sequence, generation: 1, sessionId: 'fixture', ...fields}), 0);
        window.thread = document.getElementById('test-messages');
        window.spoken = [];
        new MutationObserver(records => {
            for (const record of records)
                for (const node of record.addedNodes) spoken.push(node.textContent);
        }).observe(document.getElementById('test-completion'), {childList: true});
    }""")
    return page.locator("#test-messages")


def test_lab_clock_starts_at_admission_and_survives_handover(page: Page, lab_thread):
    page.clock.install()
    elapsed = page.locator("#test-elapsed")
    page.evaluate("engine.report('starting')")
    page.clock.fast_forward(5000)
    assert elapsed.inner_text() == ""
    page.evaluate("engine.report('ready', null, 'active')")
    assert elapsed.inner_text() == "00:00"
    page.clock.fast_forward(61000)
    page.evaluate("""() => {
        receive('agent.changed', {agentId: 'private-id', communityId: null});
        receive('text.completed', {messageId: 'one', text: 'Hello'});
    }""")
    assert elapsed.inner_text() == "01:01"
    assert lab_thread.locator("article time").inner_text() == "01:01"
    page.evaluate("engine.purge()")
    page.clock.fast_forward(2000)
    assert elapsed.inner_text() == lab_thread.inner_text() == ""
    assert page.locator("#test-completion").inner_text() == ""


def test_lab_completes_interleaved_streams_once_and_formats_silently(page: Page, lab_thread):
    page.route("https://example.com/**", lambda route: route.abort())
    page.evaluate("""() => {
        engine.append('user', 'Question');
        receive('text.delta', {messageId: 'one', text: 'First'});
        receive('progress', {messageId: 'one', state: 'still_working', text: 'Checking.'});
        receive('agent.changed', {agentId: 'private-id', communityId: null});
        receive('text.delta', {messageId: 'two', text: 'Next'});
        receive('history.condensed', {});
    }""")
    assert page.evaluate("spoken") == ["You: Question"]
    assert lab_thread.locator("article").count() == 3
    assert lab_thread.locator('[data-kind="status"]').count() == 2
    assert "private-id" not in lab_thread.inner_text()
    page.evaluate(
        """tree => {
        receive('text.completed', {messageId: 'two', text: ' <script>'});
        receive('text.completed', {messageId: 'one', text: ' reply'});
        receive('text.formatted', {messageId: 'one', tree});
        receive('text.formatted', {messageId: 'two',
            tree: {type: 'root', children: [{type: 'script', children: ['unsafe']}]}});
    }""",
        TREE,
    )
    assert page.evaluate("spoken") == [
        "You: Question",
        "Agent: Next <script>",
        "Agent: First reply",
    ]
    assert lab_thread.locator("article header strong").all_inner_texts() == [
        "You",
        "Agent",
        "Agent",
    ]
    assert lab_thread.get_by_text("· Agent", exact=True).count() == 0
    assert lab_thread.locator("article").count() == 3
    assert lab_thread.locator("article h2").inner_text() == "Options"
    assert lab_thread.locator("a").all_inner_texts() == ["docs"]
    assert lab_thread.locator("script").count() == 0
    assert "Next <script>" in lab_thread.inner_text()
    assert "Agent: " not in lab_thread.inner_text()


# Only names the caller already holds for the pinned revision; the fixture host passes none.
AUTHORIZED = {
    "revisionId": "rev-7",
    "agents": {
        "agent-billing": "  Billing desk ",
        "agent-routing": "Routing",
        "agent-echo": "agent-echo",
        "agent-control": "Billing\u0007desk",
        "agent-long": "x" * 129,
    },
}


def admit(page: Page, revision: str, agent: str) -> None:
    page.evaluate(
        """([names, revisionId, agentId]) => {
        window.engine = createLabEngine({begin: () => {}, control: () => {}}, names);
        engine.terminal = false;
        engine.snapshot = {status: 'starting'};
        engine.deadline = performance.now() + 10000;
        const expiresAt = new Date(Date.now() + 600000).toISOString();
        engine.message(JSON.stringify({type: 'ready', sequence: 1, generation: 1,
            sessionId: 'fixture', mode: 'text', revisionId, revisionNumber: 7, agentId,
            expiresAt, idleExpiresAt: expiresAt, bounds: {controlBytes: 8192,
                textBytes: 4096, replyBytes: 65536, captureBytes: 12000,
                playbackBytes: 24000, inputFrameBytes: 1920}}), 0);
    }""",
        [AUTHORIZED, revision, agent],
    )


@pytest.mark.parametrize(
    ("revision", "agent", "label"),
    [
        ("rev-7", "agent-billing", "Billing desk"),
        ("rev-8", "agent-billing", "Agent"),
        ("rev-7", "agent-unknown", "Agent"),
        ("rev-7", "agent-echo", "Agent"),
        ("rev-7", "agent-control", "Agent"),
        ("rev-7", "agent-long", "Agent"),
        ("rev-7", "constructor", "Agent"),
    ],
)
def test_lab_attributes_only_an_authorized_name_for_the_pinned_revision(
    page: Page, lab_thread, revision, agent, label
):
    requests: list[str] = []
    page.on("request", lambda request: requests.append(request.url))
    admit(page, revision, agent)
    page.evaluate("""() => {
        engine.append('user', 'Question');
        receive('text.completed', {messageId: 'one', text: 'Answer'});
    }""")
    reply = lab_thread.locator('article[data-turn="assistant"]')
    assert page.locator("#test-agent-label").inner_text() == label
    assert reply.locator("header strong").inner_text() == label
    assert reply.locator(":scope > span").inner_text() == "A"
    assert reply.get_by_text("· Agent", exact=True).count() == (label != "Agent")
    assert page.evaluate("spoken") == ["You: Question", f"{label}: Answer"]
    shown = page.locator("#test-session").inner_text() + lab_thread.inner_text()
    assert "agent-" not in shown and "rev-" not in shown and "constructor" not in shown
    assert requests == []


def test_lab_clears_a_stale_name_on_handover(page: Page, lab_thread):
    admit(page, "rev-7", "agent-billing")
    label = page.locator("#test-agent-label")
    replies = lab_thread.locator('article[data-turn="assistant"] header strong')
    page.evaluate("""() => {
        receive('text.completed', {messageId: 'one', text: 'Done'});
        receive('text.delta', {messageId: 'two', text: 'Half'});
        receive('agent.changed', {agentId: 'agent-routing', communityId: null});
    }""")
    assert label.inner_text() == "Routing"
    assert replies.all_inner_texts() == ["Billing desk", "Agent"]
    page.evaluate("""() => {
        receive('text.delta', {messageId: 'three', text: 'New'});
        receive('text.completed', {messageId: 'two', text: ' done'});
    }""")
    assert replies.all_inner_texts() == ["Billing desk", "Agent", "Routing"]
    page.evaluate("""() => {
        receive('agent.changed', {agentId: 'agent-unknown', communityId: null});
        receive('text.completed', {messageId: 'three', text: '!'});
    }""")
    assert label.inner_text() == "Agent"
    assert replies.all_inner_texts() == ["Billing desk", "Agent", "Agent"]
    assert lab_thread.get_by_text("· Agent", exact=True).count() == 1
    assert page.evaluate("spoken") == ["Billing desk: Done", "Agent: Half done", "Agent: New!"]
    page.evaluate("engine.purge()")
    assert label.inner_text() == "Agent" and lab_thread.inner_text() == ""


def test_lab_names_can_arrive_late_and_leave_with_the_role(page: Page, lab_thread):
    admit(page, "rev-7", "agent-billing")
    label = page.locator("#test-agent-label")
    replies = lab_thread.locator('article[data-turn="assistant"] header strong')
    page.evaluate("engine.rename({})")
    page.evaluate("""() => {
        receive('text.completed', {messageId: 'one', text: 'Done'});
        receive('text.delta', {messageId: 'two', text: 'Half'});
        receive('agent.changed', {agentId: 'agent-routing', communityId: null});
        receive('text.completed', {messageId: 'two', text: ' done'});
        receive('text.completed', {messageId: 'three', text: 'New'});
    }""")
    assert replies.all_inner_texts() == ["Agent", "Agent", "Agent"]
    page.evaluate("names => engine.rename(names)", AUTHORIZED)
    # The second reply spans both agents, so it stays neutral.
    assert replies.all_inner_texts() == ["Billing desk", "Agent", "Routing"]
    assert label.inner_text() == "Routing"
    page.evaluate("names => engine.rename(names)", AUTHORIZED | {"revisionId": "rev-8"})
    assert replies.all_inner_texts() == ["Agent", "Agent", "Agent"]
    page.evaluate("names => engine.rename(names)", AUTHORIZED)
    page.evaluate("receive('text.completed', {messageId: 'four', text: 'Last'})")
    assert "Routing" in page.locator("#test-completion").inner_text()
    page.evaluate("engine.rename({})")
    left = page.locator("body").inner_text()
    assert "Routing" not in left and "Billing" not in left and "Last" in left


def test_lab_scroll_follows_only_at_bottom_and_limits_rows(page: Page, lab_thread):
    lab_thread.focus()
    page.evaluate("""() => {
        for (let i = 0; i < 126; i++) engine.status('Checking.');
        receive('text.delta', {messageId: 'one', text: 'Answer'});
    }""")
    at_bottom = "Math.abs(thread.scrollHeight - thread.clientHeight - thread.scrollTop) <= 1"
    assert page.evaluate(at_bottom)
    page.evaluate("""() => {
        thread.scrollTop = 25;
        receive('text.completed', {messageId: 'one', text: '!'});
        receive('text.formatted', {messageId: 'one', tree: {type: 'root', children: ['Answer!']}});
        engine.status('Last notice');
    }""")
    assert page.evaluate("thread.scrollTop === 25 && document.activeElement === thread")
    with pytest.raises(Error, match="volatile_content_limit"):
        page.evaluate("engine.append('user', 'overflow')")
    assert lab_thread.locator(":scope > *").count() == 128
    assert page.evaluate("spoken") == ["Agent: Answer!"]


def test_lab_rejects_overflow_before_rendering_or_announcing(page: Page, lab_thread):
    page.evaluate("""() => {
        for (let i = 0; i < 16; i++)
            receive('text.delta', {messageId: 'one', text: 'x'.repeat(4096)});
    }""")
    with pytest.raises(Error, match="reply_content_limit"):
        page.evaluate("receive('text.completed', {messageId: 'one', text: '!'})")
    assert "!" not in lab_thread.inner_text()
    page.evaluate("engine.contentBytes = 262144 - 9; engine.status('x')")
    with pytest.raises(Error, match="volatile_content_limit"):
        page.evaluate("engine.status('no room')")
    assert "no room" not in lab_thread.inner_text()
    assert page.evaluate("spoken") == []


@pytest.mark.parametrize(
    "node",
    [
        {"type": "script", "children": ["x"]},
        {"type": "img", "src": "https://example.com/chart.png", "alt": "chart"},
    ],
    ids=["script", "img"],
)
def test_an_invalid_tree_keeps_the_plain_text_row(page: Page, node):
    render(page, {"type": "root", "children": [node]})
    assert page.locator("#test-messages > div").count() == 0
    assert page.locator("#test-messages > p").inner_text() == "Agent: ## Options"


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_an_agent_change_updates_the_metadata_and_adds_no_conversation_row(page: Page, mode):
    # Feature 007, FR-026: handovers are quiet; only the metadata shows the active agent.
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(
        '<div id="test-messages" role="log" aria-label="Conversation" aria-live="polite"></div>'
        '<span id="test-agent"></span><span id="test-community"></span>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE)
    page.evaluate(
        """mode => {
        const engine = new CallerTestEngine({begin: () => {}, control: () => {}});
        engine.terminal = false; engine.mode = mode; engine.epoch = 1;
        engine.snapshot = {status: 'ready', mode, sessionId: 'fixture', generation: 1};
        engine.socket = {readyState: 1, bufferedAmount: 0, send: () => {}, close: () => {}};
        engine.message(JSON.stringify({type: 'agent.changed', sequence: 2, generation: 1,
            sessionId: 'fixture', agentId: 'agent-billing', communityId: 'community-billing'}), 1);
    }""",
        mode,
    )
    assert page.locator("#test-messages > *").count() == 0
    assert page.locator("#test-agent").inner_text() == "agent-billing"
    assert page.locator("#test-community").inner_text() == "community-billing"


@pytest.mark.parametrize("mode", ["text", "speech"])
def test_history_condensed_shows_one_polite_status_row(page: Page, mode):
    # Feature 007, FR-016: the notice is a status row in both modalities.
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(
        '<div id="test-messages" role="log" aria-label="Conversation" aria-live="polite"></div>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE)
    page.evaluate(
        """mode => {
        const engine = new CallerTestEngine({begin: () => {}, control: () => {}});
        engine.terminal = false; engine.mode = mode; engine.epoch = 1;
        engine.snapshot = {status: 'ready', mode, sessionId: 'fixture', generation: 1};
        engine.socket = {readyState: 1, bufferedAmount: 0, send: () => {}, close: () => {}};
        engine.message(JSON.stringify({type: 'history.condensed', sequence: 2, generation: 1,
            sessionId: 'fixture'}), 1);
    }""",
        mode,
    )
    rows = page.locator("#test-messages > [data-kind='status']")
    assert rows.count() == 1
    assert rows.inner_text() == "Older parts of this conversation were condensed."
    assert page.locator("#test-messages").get_attribute("aria-live") == "polite"


@pytest.mark.parametrize(
    "reason,shown",
    [
        ("manager_busy", "Another test is active or an earlier test is still being cleaned up"),
        ("work_busy", "Work busy"),
    ],
)
def test_a_refused_text_turn_says_when_an_earlier_test_still_holds_the_slot(
    page: Page, reason, shown
):
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE

    page.set_content(
        '<div id="test-messages" role="log" aria-live="polite"></div><p id="test-error"></p>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE)
    page.evaluate(
        """reason => {
        const engine = new CallerTestEngine({begin: () => {}, control: () => {}});
        engine.terminal = false; engine.mode = 'text'; engine.epoch = 1;
        engine.snapshot = {status: 'ready', mode: 'text', sessionId: 'fixture', generation: 1};
        engine.socket = {readyState: 1, bufferedAmount: 0, send: () => {}, close: () => {}};
        engine.message(JSON.stringify({type: 'error', sequence: 2, generation: 1,
            sessionId: 'fixture', code: 'capacity_unavailable', reason,
            cleanupStatus: 'active', correlationId: 'correlation-fixture'}), 1);
    }""",
        reason,
    )
    assert page.locator("#test-error").inner_text() == shown


def test_status_rows_look_distinct_stay_in_history_and_use_the_polite_log(page: Page):
    from management_app.components.live_audio_js import BUDGET_CODE, ENGINE_CODE
    from management_app.pages.test_console import STATUS_STYLE

    # The Test page's status row style, as the page applies it to `#test-messages`.
    css = "; ".join(f"{key.replace('_', '-')}: {value}" for key, value in STATUS_STYLE.items())
    page.set_content(
        f"<style>#test-messages [data-kind='status'] {{{css}}}</style>"
        '<div id="test-messages" role="log" aria-label="Conversation" aria-live="polite"></div>'
    )
    page.add_script_tag(content=BUDGET_CODE + ENGINE_CODE)
    page.evaluate(
        """() => {
        const engine = new CallerTestEngine({begin: () => {}, control: () => {}});
        engine.terminal = false; engine.mode = 'text'; engine.epoch = 1;
        engine.snapshot = {status: 'ready', mode: 'text', sessionId: 'fixture', generation: 1};
        engine.socket = {readyState: 1, bufferedAmount: 0, send: () => {}, close: () => {}};
        let sequence = 1;
        const receive = (type, fields) => engine.message(JSON.stringify({type,
            sequence: ++sequence, generation: 1, sessionId: 'fixture', ...fields}), 1);
        receive('progress', {messageId: 'reply', state: 'still_working', text: 'Checking.'});
        receive('text.delta', {messageId: 'reply', text: 'Here it is.'});
        receive('text.completed', {messageId: 'reply', text: ''});
        receive('progress', {messageId: 'reply', state: 'completed', text: 'Done.'});
    }"""
    )
    rows = page.locator("#test-messages > *")
    assert rows.all_inner_texts() == ["Status: Checking.", "Agent: Here it is.", "Status: Done."]
    status, reply = page.locator("[data-kind='status']").first, rows.nth(1)

    def style(locator):
        return locator.evaluate(
            "row => { const s = getComputedStyle(row);"
            " return [s.fontStyle, s.borderLeftStyle, s.backgroundColor]; }"
        )

    assert style(status) != style(reply) and style(status)[0] == "italic"
    messages = page.locator("#test-messages")
    assert messages.get_attribute("role") == "log"
    assert messages.get_attribute("aria-live") == "polite"
