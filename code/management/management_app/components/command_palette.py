"""The v2 top bar's "Search or jump to" button with its "Jump to" dialog, and Help.

The dialog lists the pages of the page registry that the session may open, then the results of
`state/command_palette.py`, and filters them as the user types. The search text, the active result
and whether the dialog is open exist only in this browser component: Reflex sends state values and
event arguments to the server, so none of them may become one. The search field keeps the focus
while the arrow keys move the active result.

Help lists the keyboard shortcuts that work on the current page. Update it with the shortcuts.
"""

from typing import Any, cast

import reflex as rx
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.event import passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.frame import _FrameComponent
from management_app.components.icons import icon
from management_app.page_registry import Registry
from management_app.state import command_palette as server
from management_app.theme import NARROW_BREAKPOINT_PX, var

SHARED_CODE = """
function usePaletteMac() {
    const [mac, setMac] = useState(false);
    useEffect(() => { setMac(/Mac|iPhone|iPad/.test(navigator.platform)); }, []);
    return mac;
}
function paletteKey(label) {
    return createElement("kbd", {className: "caller-palette-key"}, label);
}
function paletteShortcut(mac) {
    return paletteKey(mac ? "\\u2318 K" : "Ctrl K");
}
"""

PALETTE_CODE = """
function CallerCommandPalette({
    pages, found, status, answered, failed, sources, wait, onAsk, children
}) {
    const session = useCallerSession();
    const navigate = usePaletteNavigate();
    const [open, setOpen] = useState(false);
    const [query, setQuery] = useState("");
    const [active, setActive] = useState(0);
    const [announced, setAnnounced] = useState("");
    // The newest request, and whether the wait for its answer is over.
    const [asked, setAsked] = useState({id: "", late: false});
    const mac = usePaletteMac();
    const button = useRef(null);
    const field = useRef(null);
    const list = useRef(null);
    const origin = useRef(null);
    const jumped = useRef(false);

    const text = query.trim().toLowerCase();
    // Only a session that may open the page of a source asks the server for more.
    const allowed = sources.filter(source => session?.pages.includes(source.page));
    const asks = allowed.length > 0;
    // Until the server answers this request, its state still describes an earlier one.
    const waiting = asks &&
        (asked.id !== answered || status === "idle" || status === "loading");
    const loading = waiting && !asked.late;
    const missing = !asks || loading ? [] : waiting ? allowed.map(source => source.name) : failed;
    const problem = missing.length ? missing.join(" and ") + " didn\u2019t load." : "";
    const results = pages.filter(item => session?.pages.includes(item.id))
        .map(item => ({name: item.name, kind: "Page", href: item.href}))
        .concat(asks && !waiting ? found : [])
        .map((item, key) => ({...item, key}))
        .filter(item => item.name.toLowerCase().includes(text));
    const selected = Math.min(active, results.length - 1);
    const count = results.length === 0 ? (loading ? "Loading results" : "No results")
        : results.length + (results.length === 1 ? " result" : " results");
    const summary = problem ? count + ". " + problem : count;

    // Each opening and each Retry has its own id, which stays unique after a reload.
    const ask = () => setAsked({id: crypto.randomUUID(), late: false});
    const show = () => {
        // Help closes when the dialog takes the focus, so the focus goes back to its button.
        origin.current = document.activeElement.closest(".caller-help-panel")
            ? document.querySelector(".caller-help") : document.activeElement;
        jumped.current = false;
        setQuery("");
        setActive(0);
        ask();
        setOpen(true);
    };
    const jump = item => {
        jumped.current = true;
        const target = new URL(item.href, window.location.origin).pathname;
        // The page that opens takes the focus itself; see CallerShellMenu.
        if (target !== window.location.pathname.replace(/(.)\\/$/, "$1"))
            window.__callerFocusContent = true;
        setOpen(false);
        navigate(item.href);
    };

    useEffect(() => { if (open && asks) onAsk(asked.id); }, [open, asks, asked.id]);
    useEffect(() => {
        if (!open || !loading) return;
        // A lost connection brings no answer at all, not even a failure.
        const timer = setTimeout(() => setAsked(last => ({...last, late: true})), wait);
        return () => clearTimeout(timer);
    }, [open, loading, wait]);
    useLayoutEffect(() => {
        // A late answer can take the focused Retry away.
        if (open && !problem && document.activeElement === document.body) field.current?.focus();
    }, [problem]);
    useEffect(() => {
        const press = event => {
            if (event.key.toLowerCase() !== "k" || event.altKey || event.shiftKey ||
                !(mac ? event.metaKey && !event.ctrlKey : event.ctrlKey && !event.metaKey))
                return;
            // Without this the browser would move to its own address bar.
            event.preventDefault();
            if (!document.querySelector(
                "[role=dialog]:not(.caller-help-panel), [role=alertdialog]")) show();
        };
        document.addEventListener("keydown", press);
        return () => document.removeEventListener("keydown", press);
    }, [mac]);
    useEffect(() => {
        if (!open) { setAnnounced(""); return; }
        // A live region must exist before its text changes, and typing should not interrupt it.
        const timer = setTimeout(() => setAnnounced(summary), 200);
        return () => clearTimeout(timer);
    }, [open, summary, text]);
    useEffect(() => {
        if (open) list.current?.querySelector("[aria-selected=true]")
            ?.scrollIntoView({block: "nearest"});
    }, [open, selected, text]);

    const keys = event => {
        if (event.nativeEvent.isComposing) return;
        const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
        if (step && results.length) {
            event.preventDefault();
            setActive((selected + step + results.length) % results.length);
        } else if (event.key === "Enter") {
            event.preventDefault();
            if (results.length) jump(results[selected]);
        }
    };
    const refocus = event => {
        event.preventDefault();
        if (!jumped.current) {
            const back = origin.current;
            (back?.isConnected && back !== document.body ? back : button.current)?.focus();
        } else if (!window.__callerFocusContent) {
            // On the current page the skip link closes the sidebar drawer and focuses the content.
            document.querySelector(".caller-skip")?.click();
        }
    };
    return createElement(Fragment, null,
        createElement("button", {
            ref: button, type: "button", className: "caller-search", onClick: show,
            "aria-label": "Search or jump to", "aria-haspopup": "dialog",
            "aria-keyshortcuts": mac ? "Meta+K" : "Control+K"
        }, children,
            createElement("span", {className: "caller-search-text"}, "Search or jump to"),
            paletteShortcut(mac)),
        createElement(PaletteDialog.Root, {open, onOpenChange: setOpen},
            createElement(PaletteDialog.Content, {
                className: "caller-palette", align: "start", maxWidth: "560px",
                "aria-describedby": undefined, onCloseAutoFocus: refocus
            },
                createElement(PaletteDialog.Title, {className: "allegro-sr-only"}, "Jump to"),
                createElement("div", {className: "caller-palette-search"}, children,
                    createElement("input", {
                        ref: field, type: "text", role: "combobox", value: query, onKeyDown: keys,
                        onChange: event => { setQuery(event.target.value); setActive(0); },
                        placeholder: asks ? "Jump to a page, agent or setting" : "Jump to a page",
                        "aria-label": "Search",
                        "aria-expanded": results.length > 0, "aria-autocomplete": "list",
                        "aria-controls": "caller-palette-results",
                        "aria-activedescendant": results.length
                            ? "caller-palette-result-" + selected : undefined,
                        autoComplete: "off", spellCheck: false
                    })),
                createElement("div", {
                    ref: list, id: "caller-palette-results", role: "listbox",
                    tabIndex: -1, "aria-label": "Results", className: "caller-palette-results"
                }, results.map((item, index) => createElement("div", {
                    key: item.key, id: "caller-palette-result-" + index, role: "option",
                    "aria-selected": index === selected, className: "caller-palette-result",
                    onMouseMove: () => setActive(index),
                    // The search field keeps the focus.
                    onMouseDown: event => event.preventDefault(),
                    onClick: () => jump(item)
                },
                    createElement("span", {className: "caller-palette-name"}, item.name),
                    createElement("span", {className: "caller-palette-kind"}, item.kind)))),
                results.length === 0 && createElement("p", {className: "caller-palette-empty"},
                    loading ? "Loading results"
                        : `No results for \\u201c${query.trim()}\\u201d`),
                problem && createElement("div", {className: "caller-palette-problem"},
                    createElement("span", null, problem),
                    createElement("button", {
                        type: "button", className: "caller-palette-retry",
                        // The button goes away while loading, so the focus moves first.
                        onClick: () => {
                            field.current?.focus();
                            ask();
                        }
                    }, "Retry")),
                createElement("p", {role: "status", className: "allegro-sr-only"}, announced),
                createElement("p", {className: "caller-palette-keys"},
                    paletteKey("\\u2191"), paletteKey("\\u2193"), "move ",
                    paletteKey("Enter"), "open ", paletteKey("Esc"), "close"))));
}
"""

HELP_CODE = """
function CallerKeyboardHelp({page, children}) {
    const session = useCallerSession();
    const mac = usePaletteMac();
    const group = (title, rows) => createElement(Fragment, null,
        createElement("h3", null, title),
        createElement("dl", null, rows.map(([keys, text], index) =>
            createElement("div", {key: index},
                createElement("dt", null, keys.map((label, position) =>
                    createElement(Fragment, {key: position}, position > 0 && " or ",
                        typeof label === "string" ? paletteKey(label) : label))),
                createElement("dd", null, text)))));
    return createElement(HelpPopover.Root, null,
        createElement(HelpPopover.Trigger, null,
            createElement("button", {
                type: "button", className: "caller-help", "aria-label": "Help", title: "Help"
            }, children)),
        createElement(HelpPopover.Content, {
            className: "caller-help-panel", align: "end", width: "320px",
            maxWidth: "calc(100vw - 24px)", "aria-labelledby": "caller-help-title"
        },
            createElement("h2", {id: "caller-help-title"}, "Keyboard shortcuts"),
            group("Anywhere", [[[paletteShortcut(mac)], "Search or jump to"]]),
            group("In the search", [
                [["\\u2191", "\\u2193"], "Move through the results"],
                [["Enter"], "Open the result"],
                [["Esc"], "Close the search"]]),
            page === "studio" && session?.pages.includes(page) && group("In Agent Studio", [
                [["Enter", "Space"], "Open the settings of the focused card"],
                [["Esc"], "Close the settings when they cover the canvas"]])));
}
"""

PALETTE_CSS = f"""
.caller-search {{ display: flex; align-items: center; gap: {var("v-10")} 10px; flex: 0 1 300px;
  min-width: 212px; height: 34px; padding: 0 10px; border: 1px solid {var("control-line")};
  border-radius: {var("r-9")}; background: {var("surface")}; color: {var("fg-subtle")};
  font: inherit; font-size: {var("fs-13")}; text-align: start; cursor: pointer; }}
.caller-search:hover {{ background: {var("surface-2")}; }}
.caller-search svg, .caller-palette-search svg {{ flex: none; }}
.caller-search-text {{ flex: 1; min-width: 0; overflow: hidden; white-space: nowrap;
  text-overflow: ellipsis; }}
.caller-palette-key {{ flex: none; min-width: 20px; padding: 2px 6px; text-align: center;
  border: 1px solid {var("line")}; border-radius: {var("r-5")}; background: {var("surface-2")};
  color: {var("fg-muted")}; font-family: inherit; font-size: {var("fs-11")}; }}
.rt-DialogContent.caller-palette {{ display: flex; flex-direction: column; padding: 0;
  margin-top: 60px; max-height: min(560px, calc(100dvh - 90px)); overflow: hidden;
  border: 1px solid {var("line-strong")}; border-radius: {var("r-14")};
  background: {var("surface")}; color: {var("fg")}; box-shadow: {var("dialog-shadow")}; }}
.caller-palette-search {{ display: flex; align-items: center; gap: {var("v-4")} 4px; flex: none;
  padding: 0 12px 0 16px; border-bottom: 1px solid {var("line")}; color: {var("fg-muted")}; }}
.caller-palette-search input {{ flex: 1; min-width: 0; height: 48px; padding: 0 12px; border: 0;
  background: none; color: {var("fg")}; font: inherit; font-size: {var("fs-15")}; }}
.caller-palette-search input::placeholder {{ color: {var("fg-subtle")}; opacity: 1; }}
.caller-palette-search input:focus-visible {{ outline-offset: -4px; }}
.caller-palette-results {{ flex: 0 1 auto; min-height: 0; overflow-y: auto;
  padding: {var("v-6")} 6px; }}
.caller-palette-results:empty {{ padding: 0; }}
.caller-palette-result {{ position: relative; display: flex; align-items: center;
  gap: {var("v-12")} 12px;
  min-height: 38px; padding: {var("v-6")} 10px; border-radius: {var("r-8")}; cursor: pointer;
  font-size: {var("fs-14")}; }}
.caller-palette-result[aria-selected=true] {{ background: {var("active-bg")}; }}
.caller-palette-result[aria-selected=true]::before {{ content: ""; position: absolute;
  inset: 8px auto 8px 0; width: 3px; background: {var("tempo")}; }}
.caller-palette-name {{ flex: 1; min-width: 0; overflow-wrap: anywhere; }}
.caller-palette-kind {{ flex: none; color: {var("fg-muted")}; font-size: {var("fs-11-5")}; }}
.caller-palette-empty {{ margin: 0; padding: {var("v-18")} 16px; color: {var("fg-muted")};
  font-size: {var("fs-14")}; overflow-wrap: anywhere; }}
.caller-palette-problem {{ display: flex; align-items: center; justify-content: space-between;
  gap: {var("v-12")} 12px; flex: none; padding: {var("v-8")} 16px;
  border-top: 1px solid {var("line")};
  font-size: {var("fs-13")}; }}
.caller-palette-retry {{ flex: none; min-height: 28px; padding: 0 12px; cursor: pointer;
  border: 1px solid {var("control-line")}; border-radius: {var("r-8")};
  background: {var("surface")}; color: {var("fg")}; font: inherit; }}
.caller-palette-retry:hover {{ background: {var("surface-2")}; }}
.caller-palette-keys {{ display: flex; align-items: center; gap: {var("v-8")} 8px; flex: none;
  margin: 0;
  padding: {var("v-10")} 14px; border-top: 1px solid {var("line")}; color: {var("fg-muted")};
  font-size: {var("fs-12")}; }}
.caller-help {{ display: inline-flex; align-items: center; justify-content: center; flex: none;
  width: 34px; height: 34px; padding: 0; border: 0; border-radius: {var("r-9")};
  background: none; color: {var("fg-2")}; cursor: pointer; }}
.caller-help:hover, .caller-help[data-state=open] {{ background: {var("surface-2")}; }}
.rt-PopoverContent.caller-help-panel {{ padding: {var("v-14")} 16px; border-radius: {var("r-14")};
  border: 1px solid {var("line-strong")}; background: {var("surface")}; color: {var("fg")};
  box-shadow: {var("dialog-shadow")}; font-size: {var("fs-13")}; }}
.caller-help-panel h2 {{ margin: 0; font-size: {var("fs-14")}; font-weight: {var("fw-600")}; }}
.caller-help-panel h3 {{ margin: {var("v-12")} 0 {var("v-4")}; color: {var("fg-muted")};
  font-size: {var("fs-12")}; font-weight: {var("fw-600")}; }}
.caller-help-panel dl {{ margin: 0; }}
.caller-help-panel dl > div {{ display: flex; align-items: baseline; gap: {var("v-12")} 12px;
  padding: {var("v-4")} 0; }}
.caller-help-panel dt {{ flex: 0 0 112px; color: {var("fg-muted")}; }}
.caller-help-panel dd {{ flex: 1; min-width: 0; margin: 0; }}
@media (width < {NARROW_BREAKPOINT_PX}px) {{
  .caller-search {{ flex: none; justify-content: center; width: 34px; min-width: 0;
    padding: 0; }}
  .caller-search-text, .caller-search kbd {{ display: none; }}
}}
@media (forced-colors: active) {{
  .caller-palette-result[aria-selected=true] {{ outline: 2px solid Highlight;
    outline-offset: -2px; }}
}}
"""


class CommandPalette(_FrameComponent):
    # A stateful prop must not move the dialog away from the page's callerSessionStore.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)
    tag = "CallerCommandPalette"
    pages: rx.Var[list[dict[str, str]]]
    found: rx.Var[list[dict[str, str]]]
    status: rx.Var[str]
    answered: rx.Var[str]
    failed: rx.Var[list[str]]
    sources: rx.Var[list[dict[str, str]]]
    wait: rx.Var[int]
    on_ask: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag="useLayoutEffect"), ImportVar(tag="useRef")],
            "react-router": [
                ImportVar(tag="useNavigate", alias="usePaletteNavigate", install=False)
            ],
            "@radix-ui/themes": [ImportVar(tag="Dialog", alias="PaletteDialog", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [SHARED_CODE, PALETTE_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_ask": passthrough_event_spec(str)}


class KeyboardHelp(_FrameComponent):
    tag = "CallerKeyboardHelp"
    page: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {"@radix-ui/themes": [ImportVar(tag="Popover", alias="HelpPopover", install=False)]}

    def add_custom_code(self) -> list[str]:
        return [SHARED_CODE, HELP_CODE]


def keyboard_help(page: str) -> rx.Component:
    return cast(rx.Component, KeyboardHelp.create(icon("i-help", size=18), page=page))


def command_palette(registry: Registry) -> rx.Component:
    pages = [{"id": page.id, "name": page.label, "href": page.route} for page in registry.pages]
    state = cast(Any, server.CommandPaletteState)
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.style(PALETTE_CSS),
            CommandPalette.create(
                icon("i-search", size=14),
                pages=pages,
                found=state.results,
                status=state.status,
                answered=state.answered,
                failed=state.failed,
                sources=[{"name": source.name, "page": source.page} for source in server.SOURCES],
                # A little longer than the server's own limit, so that its answer comes first.
                wait=(server.READ_SECONDS + 2) * 1000,
                on_ask=state.load,
            ),
        ),
    )
