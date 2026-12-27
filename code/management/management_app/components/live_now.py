"""The Live now card of the Overview, and the timer that refreshes live data on every page."""

from typing import Any, Final, cast

import reflex as rx
from reflex.event import passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.audio_visuals import live_wave, typing_dots
from management_app.components.charts import legend
from management_app.components.controls import button, chip
from management_app.components.display import card, large_number
from management_app.components.states import empty_state
from management_app.components.time_display import time_display
from management_app.state.live_now import KEEP_SECONDS, LiveNow, LiveNowState
from management_app.theme import var

_RESULT: Final = "live-now-result"
_WAIT_SECONDS: Final = 10

# The timer, the card and the sidebar live in separate modules, so they share the start of the
# oldest unanswered request through `window`.
LIVE_CODE: Final = (
    f"""
const callerLive = typeof window === "undefined" ? {{since: 0}}
    : (window.callerLive = window.callerLive || {{since: 0}});
const callerLiveWait = {_WAIT_SECONDS * 1000};
"""
    + """
function CallerLiveTimer({seconds, asked, onAsk}) {
    const ask = useRef();
    ask.current = onAsk;
    useEffect(() => {
        if (asked >= callerLive.since) callerLive.since = 0;
    }, [asked]);
    useEffect(() => {
        let timer;
        const request = () => {
            const now = Date.now();
            callerLive.since = callerLive.since || now;
            window.dispatchEvent(new Event("caller-live"));
            ask.current(now);
        };
        const start = () => {
            clearInterval(timer);
            if (document.hidden) return;
            callerLive.since = 0;
            request();
            // Slightly longer, or the server's limit would answer every other request from memory.
            timer = setInterval(request, seconds * 1000 + 100);
        };
        start();
        document.addEventListener("visibilitychange", start);
        return () => {
            clearInterval(timer);
            document.removeEventListener("visibilitychange", start);
        };
    }, [seconds]);
    return null;
}
function useCallerLive(live, limit) {
    const [now, setNow] = useState(0);
    const active = !!live;
    useEffect(() => {
        if (!active) return;
        const tick = () => setNow(Date.now());
        tick();
        const timer = setInterval(tick, 1000);
        window.addEventListener("caller-live", tick);
        return () => {
            clearInterval(timer);
            window.removeEventListener("caller-live", tick);
        };
    }, [active]);
    if (!live || !now) return {phase: "loading", age: 0};
    const age = live.age + Math.max(0, now - live.asked) / 1000;
    if (live.asked && !live.updated_at) return {phase: "unavailable", age};
    if (!live.asked || age >= limit) {
        // Old values are only "loading" while a request is on its way.
        const late = callerLive.since ? now - callerLive.since >= callerLiveWait : live.asked;
        return {phase: late ? "unavailable" : "loading", age};
    }
    return {phase: live.total ? "running" : "nothing", age};
}
function CallerLivePhase({live, limit, when, children}) {
    return useCallerLive(live, limit).phase === when
        ? createElement(Fragment, null, children) : null;
}
function CallerLiveElapsed({live, startedAt}) {
    const {age} = useCallerLive(live, Infinity);
    const before = (Date.parse(live.updated_at) - Date.parse(startedAt)) / 1000;
    const total = Math.max(0, Math.floor(before + age)) || 0;
    const two = value => String(value).padStart(2, "0");
    const hours = Math.floor(total / 3600), minutes = Math.floor(total / 60) % 60;
    return (hours ? hours + ":" + two(minutes) : minutes) + ":" + two(total % 60);
}
"""
)


class _LiveComponent(rx.Component):
    live: rx.Var[LiveNow]

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in ("createElement", "Fragment", "useEffect", "useRef", "useState")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [LIVE_CODE]


class _Timer(_LiveComponent):
    tag = "CallerLiveTimer"
    seconds: rx.Var[int]
    asked: rx.Var[int]
    on_ask: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_ask": passthrough_event_spec(int)}


class _Phase(_LiveComponent):
    tag = "CallerLivePhase"
    limit: rx.Var[int]
    when: rx.Var[str]


class _Elapsed(_LiveComponent):
    tag = "CallerLiveElapsed"
    started_at: rx.Var[str]


def _live() -> Any:
    return LiveNowState.live


def _refresh(asked: rx.Var[int], again: bool = False) -> Any:
    return cast(Any, LiveNowState.refresh)(asked, again)


def live_timer(seconds: int) -> rx.Component:
    """Ask for live data now and every `seconds`, but only while the tab is visible."""
    return _Timer.create(seconds=seconds, asked=_live().asked, on_ask=lambda asked: _refresh(asked))


def _phase(when: str, *children: rx.Component | str) -> rx.Component:
    return _Phase.create(*children, live=_live(), limit=KEEP_SECONDS, when=when)


def _share(count: rx.Var[int], tone: str, style: str) -> rx.Component:
    """The part of the bar for `count`, drawn like its entry in the legend."""
    return cast(
        rx.Component,
        rx.el.span(
            border_top=f"6px {style} {var(f'{tone}-ink')}",
            style={"flex": "0 0 0", "flex_grow": count},
        ),
    )


def _counts() -> rx.Component:
    live = _live()
    return cast(
        rx.Component,
        rx.el.div(
            large_number(live.total.to_string()),
            rx.el.div(
                rx.cond(live.total == 1, "conversation", "conversations"),
                " in progress",
                color=var("fg-muted"),
                font_size=var("fs-13"),
            ),
            rx.el.div(
                _share(live.voice, "voice", "solid"),
                _share(live.text, "text", "dashed"),
                aria_hidden="true",
                display="flex",
                margin=f"{var('v-12')} 0 {var('v-8')}",
            ),
            rx.el.div(
                f"{live.voice} voice · {live.text} text",
                margin_bottom=var("v-6"),
                font_size=var("fs-13"),
            ),
            legend((("Voice", "voice"), ("Text", "text"))),
            flex="1 1 150px",
            # The legend normally shares its line with a chart title.
            style={"& > ul": {"max_width": "none"}},
        ),
    )


def _row(row: Any) -> rx.Component:
    voice = row.channel == "voice"
    return cast(
        rx.Component,
        rx.el.li(
            rx.cond(
                voice,
                chip("Voice", variant="voice", icon="i-mic"),
                chip("Text", variant="text", icon="i-chat"),
            ),
            rx.el.div(
                rx.el.strong(row.agent, display="block", font_size=var("fs-13")),
                rx.el.span(row.community, color=var("fg-subtle"), font_size=var("fs-12")),
                flex="1 1 100px",
                line_height="1.4",
                min_width="0",
                overflow_wrap="anywhere",
            ),
            rx.cond(voice, live_wave("Live"), typing_dots("Live")),
            rx.el.span(
                _Elapsed.create(live=_live(), started_at=row.started_at),
                font_family=var("mono"),
                font_variant_numeric="tabular-nums",
            ),
            display="flex",
            flex_wrap="wrap",
            align_items="center",
            gap=f"{var('v-10')} {var('sp-10')}",
            padding=f"{var('v-8')} 12px",
            background=var("surface-2"),
            border_radius=var("r-10"),
            font_size=var("fs-12"),
        ),
    )


def _running() -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            _counts(),
            rx.el.ul(
                rx.foreach(_live().rows, _row),
                aria_label="Longest running",
                display="grid",
                gap=f"{var('v-8')} {var('sp-8')}",
                flex="4 1 330px",
                min_width="0",
                margin="0",
                padding="0",
                list_style="none",
            ),
            display="flex",
            flex_wrap="wrap",
            gap=f"{var('v-16')} {var('sp-16')}",
            style={"@media (max-width: 768px)": {"& > div, & > ul": {"flex_basis": "100%"}}},
        ),
    )


def live_now() -> rx.Component:
    """`live_timer` refreshes it. Nothing here is a live region, so refreshes stay silent."""
    updated_at = _live().updated_at
    asked: rx.Var[int] = rx.Var("Date.now()", _var_type=int)
    return card(
        rx.el.div(
            _phase("loading", "Loading"),
            _phase(
                "unavailable",
                empty_state(
                    "i-warn",
                    "Live data unavailable",
                    "The number of running conversations can't be read.",
                    # Retry disappears when pressed, so focus moves to the result first.
                    action=button(
                        "Retry",
                        on_click=cast(Any, [rx.set_focus(_RESULT), _refresh(asked, again=True)]),
                    ),
                ),
            ),
            _phase(
                "nothing",
                large_number("0"),
                rx.el.p("No conversations right now.", margin="0", color=var("fg-muted")),
            ),
            _phase("running", _running()),
            id=_RESULT,
            role="group",
            aria_label="Live now",
            tab_index=-1,
            min_height="96px",
        ),
        title="Live now",
        subtext=rx.fragment(
            "Refreshes every 5 seconds",
            rx.cond(
                updated_at != "",
                rx.fragment(
                    " · updated ",
                    time_display(updated_at, mode="second"),
                    " ",
                    time_display(updated_at, mode="zone"),
                ),
            ),
        ),
        right=button("Open conversations", href="/conversations", size="sm"),
        span=2,
    )
