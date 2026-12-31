"""The one authenticated frame every page renders: session gate, sidebar, top bar and content.

The browser asks `/auth/session?page=<id>` when a page opens; the answer (or a 401) decides what
is shown. Before it arrives only a neutral loading state renders; without a session the login page
renders; a session without either role sees "no access" with sign-out; a page the roles do not
allow shows "role required" and none of its content. The server computes the allowed pages and
enforces the same roles on every data call, so the gate only hides, it never grants. The sidebar
lists the allowed pages in a fixed order, marks the current one with `aria-current="page"` and
collapses behind a menu button below 768 px. Colours are theme tokens (`management_app.theme.var`);
the page background, text colour and font come from the token stylesheet's body rule.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import groupby
from typing import Any, cast, get_args

import reflex as rx
from reflex.event import EventHandler
from reflex.vars.object import ObjectVar
from reflex_base.constants import MemoizationDisposition, MemoizationMode
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.brand import brand_mark
from management_app.components.control_styles import SR_ONLY_CSS, control_styles
from management_app.components.controls import count_badge_classes
from management_app.components.icons import IconName
from management_app.components.icons import icon as design_icon
from management_app.components.live_now import LIVE_CODE, live_timer
from management_app.components.states import error_state, loading_state
from management_app.components.theme_toggle import theme_toggle
from management_app.page_registry import DRAFT_BADGE_PAGE, RELEASE, BadgeVariant, Page, Registry
from management_app.security import PAGE_ROUTES
from management_app.state.live_now import LiveNow, LiveNowState
from management_app.theme import BREAKPOINT_RAIL_PX, NARROW_BREAKPOINT_PX, SIDEBAR_WIDTH, var

SIDEBAR = tuple((page.id, page.label, page.icon) for page in RELEASE.pages)
REDIRECTS = RELEASE.redirects
LOGIN_ROUTE = "/login"

FRAME_CODE = """
const callerSessionStore = {value: undefined, listeners: new Set(), sequence: 0};
function callerPublishSession(value) {
    callerSessionStore.value = value;
    for (const listener of callerSessionStore.listeners) listener(value);
}
function callerValidSession(value) {
    if (!value || typeof value !== "object" || !Array.isArray(value.pages) ||
        typeof value.csrf !== "string") return null;
    return value;
}
function callerLoadSession(page) {
    if (typeof window === "undefined") return Promise.resolve(undefined);
    const sequence = ++callerSessionStore.sequence;
    const query = page ? "?page=" + encodeURIComponent(page) : "";
    return fetch("/auth/session" + query, {
        credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}
    }).then(response => response.ok ? response.json() : null).catch(() => null).then(value => {
        const session = callerValidSession(value);
        if (sequence === callerSessionStore.sequence) callerPublishSession(session);
        return session;
    });
}
function useCallerSession() {
    const [session, setSession] = useState(callerSessionStore.value);
    useEffect(() => {
        callerSessionStore.listeners.add(setSession);
        setSession(callerSessionStore.value);
        return () => { callerSessionStore.listeners.delete(setSession); };
    }, []);
    return session;
}
function callerSessionStatus(session, page) {
    if (session === undefined) return "loading";
    if (session === null) return "anonymous";
    if (!session.pages.length) return "no_access";
    if (page && !session.pages.includes(page)) return "role_required";
    return "allowed";
}
function CallerSessionProbe({page, titleStem}) {
    const session = useCallerSession();
    useEffect(() => { callerLoadSession(page); }, [page]);
    useEffect(() => {
        if (!titleStem) return;
        const code = session?.environmentCode;
        document.title = code ? `${titleStem} · ${code} · Allegro Console` : "Allegro Console";
        return () => { document.title = "Allegro Console"; };
    }, [titleStem, session]);
    return null;
}
function CallerSessionGate({when, page, pages, children}) {
    const session = useCallerSession();
    const status = callerSessionStatus(session, page);
    let shown = status === when;
    if (when === "signed_in") shown = status === "allowed" || status === "role_required";
    if (when === "has_page") shown = !!session && session.pages.includes(page);
    if (when === "has_notifications") shown = !!session?.notifications;
    if (when === "has_group") shown = !!session && pages.some(id => session.pages.includes(id));
    return shown ? createElement(Fragment, null, children) : null;
}
function CallerSessionText({field, separator = ", "}) {
    const session = useCallerSession();
    if (!session) return null;
    const value = session[field];
    return Array.isArray(value) ? value.join(separator) : (typeof value === "string" ? value : "");
}
function CallerSignIn({label, route = "/"}) {
    const href = "/auth/login?returnTo=" + encodeURIComponent(route);
    return createElement("a", {
        href, className: "caller-button caller-button-primary", "data-testid": "sign-in"
    }, label);
}
function CallerLoginNotice({expiredMessage}) {
    const [message, setMessage] = useState("");
    useEffect(() => {
        const query = new URLSearchParams(window.location.search);
        if (query.get("signin") === "failed") {
            setMessage("Sign-in did not complete. Try again.");
        } else if (query.get("expired") === "1") {
            setMessage(expiredMessage || "Your session ended. Unpublished changes were discarded.");
        }
    }, []);
    if (!message) return null;
    return createElement("p", {role: "alert", className: "caller-notice"}, message);
}
function callerSignOut() {
    const session = callerSessionStore.value;
    const done = () => {
        try { window.sessionStorage.clear(); } catch (error) {}
        ++callerSessionStore.sequence;
        callerPublishSession(null);
        window.location.assign("%(login)s");
    };
    if (!session) return done();
    fetch("/auth/logout", {
        method: "POST", credentials: "same-origin",
        headers: {"X-CSRF-Token": session.csrf}
    }).catch(() => null).then(done);
}
function CallerSignOut({label}) {
    return createElement("button", {
        type: "button", onClick: callerSignOut, className: "caller-button",
        "data-testid": "sign-out"
    }, label);
}
function CallerRedirect({to}) {
    useEffect(() => { window.location.replace(to); }, [to]);
    return createElement("p", {role: "status"}, "Redirecting");
}
function CallerMenu({label, children}) {
    const [open, setOpen] = useState(false);
    return createElement(Fragment, null,
        createElement("button", {
            type: "button", className: "caller-menu-button", "aria-expanded": open,
            "aria-controls": "caller-sidebar", "aria-label": label,
            onClick: () => setOpen(!open)
        }, createElement("span", {"aria-hidden": true}, "\\u2630")),
        createElement("nav", {
            id: "caller-sidebar", className: "caller-sidebar", "data-open": open,
            "aria-label": "Main"
        }, children));
}
function CallerLeaveNotice() {
    const [shown, setShown] = useState(false);
    useEffect(() => {
        const check = () => {
            if (window.__callerTestLeft === true) {
                window.__callerTestLeft = false;
                setShown(true);
            }
        };
        check();
        const timer = setInterval(check, 500);
        return () => clearInterval(timer);
    }, []);
    if (!shown) return null;
    return createElement("p", {role: "status", "data-testid": "test-left-notice",
        className: "caller-leave-notice"},
        "The running test was stopped because you left the Test page.");
}
function CallerDelayed({active, delay = 1000, children}) {
    const [late, setLate] = useState(false);
    useEffect(() => {
        if (!active) { setLate(false); return; }
        const timer = setTimeout(() => setLate(true), delay);
        return () => clearTimeout(timer);
    }, [active, delay]);
    return active && late ? createElement(Fragment, null, children) : null;
}
"""

SHELL_MENU_CODE = """
function CallerShellMenu({children, page, narrow}) {
    const [open, setOpen] = useState(false);
    const button = useRef(null);
    const nav = useRef(null);
    const portal = useRef(null);
    const focusContent = () => document.getElementById("caller-content")?.focus();
    useEffect(() => {
        if (open) {
            nav.current.scrollTop = 0;
            nav.current.scrollIntoView({block: "start"});
        }
    }, [open]);
    useEffect(() => {
        // The destination mounts after the old page (including its links) unmounts.
        if (window.__callerFocusContent) {
            delete window.__callerFocusContent;
            focusContent();
        }
    }, [page]);
    useEffect(() => {
        const mobile = window.matchMedia(narrow);
        let last = document.activeElement;
        const remember = event => { last = event.target; };
        const resize = () => {
            if (mobile.matches && last === portal.current) {
                // Keep the account trigger available for the portal's focus return.
                setOpen(true);
                return;
            }
            setOpen(false);
            if (mobile.matches && nav.current.contains(last)) button.current.focus();
            else if (!mobile.matches && last === button.current)
                nav.current.querySelector("a").focus();
        };
        document.addEventListener("focusin", remember);
        mobile.addEventListener("change", resize);
        return () => {
            document.removeEventListener("focusin", remember);
            mobile.removeEventListener("change", resize);
        };
    }, [narrow]);
    const dismiss = event => {
        if (open && event.key === "Escape" && event.currentTarget.contains(event.target)) {
            setOpen(false);
            button.current.focus();
        }
    };
    const select = event => {
        const link = event.target.closest("a");
        if (!open || !link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)
            return;
        setOpen(false);
        if (link.pathname.replace(/\\/$/, "") === location.pathname.replace(/\\/$/, ""))
            focusContent();
        else window.__callerFocusContent = true;
    };
    return createElement(Fragment, null,
        createElement("a", {className: "caller-skip", href: "#caller-content",
            onClick: event => { event.preventDefault(); setOpen(false); focusContent(); }
        }, "Skip to content"),
        createElement("button", {
            ref: button, type: "button", className: "caller-menu-button", "aria-expanded": open,
            "aria-controls": "caller-sidebar", "aria-label": "Menu", onKeyDown: dismiss,
            onClick: () => setOpen(!open)
        }, createElement("span", {"aria-hidden": true}, "\\u2630")),
        createElement("nav", {
            ref: nav, id: "caller-sidebar", className: "caller-sidebar", "data-open": open,
            "aria-label": "Main", onKeyDown: dismiss, onClick: select,
            // React focus events bubble through the menu and dialog portals.
            onFocus: event => {
                portal.current = nav.current.contains(event.target) ? null : event.target;
            }
        }, children));
}
"""

ENVIRONMENT_CODE = """
function CallerEnvironment({card, children}) {
    const session = useCallerSession();
    if (!session?.environmentCode) return null;
    const explanation = `${session.environmentName} · ${session.environmentDescription}`;
    return createElement(ShellTooltip, {content: explanation},
        createElement("span", {
            className: card ? "caller-environment-card" : "caller-environment-pill",
            tabIndex: 0, role: "group",
            "aria-label": `Environment: ${session.environmentCode}, ${explanation}`
        }, children));
}
"""

BADGE_CLASSES = {variant: count_badge_classes(variant) for variant in get_args(BadgeVariant)}
NAV_CODE = (
    f"const callerBadgeClasses = {json.dumps(BADGE_CLASSES)};"
    + """
function CallerNavLink({page, route, label, current, children, draftRevision,
    warningCount, live}) {
    const session = useCallerSession();
    // Other pages refresh every 30 seconds, so there the badge outlives one interval.
    const limit = current ? 30 : 40;
    const running = useCallerLive(live, limit).phase === "running" && live.total + " live";
    if (!session?.pages.includes(page)) return null;
    const badge = draftRevision
        ? {text: draftRevision, variant: "draft", accessibleText: "Draft " + draftRevision}
        : running ? {text: running, variant: "live", accessibleText: running}
        : warningCount
        ? {text: String(warningCount), variant: "warn", accessibleText: warningCount +
            (warningCount === 1 ? " community with warnings" : " communities with warnings")}
        : session.badges?.[page];
    const name = badge ? `${label}, ${badge.accessibleText}` : label;
    return createElement(ShellTooltip, {content: name},
        createElement(ShellLink, {
            to: route, className: "caller-nav-link", "data-testid": "nav-" + page,
            "aria-current": current ? "page" : undefined, "aria-label": name
        }, children, createElement("span", {className: "caller-nav-label"}, label),
        badge && createElement("span", {
            className: callerBadgeClasses[badge.variant], "aria-hidden": true
        }, badge.variant === "live" && createElement("span", {className: "allegro-dot"}),
        badge.text)));
}
"""
)

FRAME_CSS = f"""
.caller-frame {{ display: grid; grid-template-columns: {SIDEBAR_WIDTH} minmax(0, 1fr);
  grid-template-rows: auto 1fr; min-height: 100vh; }}
.caller-topbar {{ grid-column: 1 / -1; }}
.caller-sidebar {{ background: {var("nav-bg")};
  border-right: 1px solid {var("line")}; padding: {var("v-16")} 12px; }}
.caller-sidebar a {{ display: flex; align-items: center; gap: {var("v-10")} 10px;
  padding: {var("v-10")} 12px;
  border-radius: {var("r-6")}; color: {var("fg")}; text-decoration: none; min-height: 40px; }}
.caller-sidebar a[aria-current="page"] {{
  background: {var("tempo")} left / 3px 100% no-repeat, {var("active-bg")};
  color: {var("fg")}; font-weight: {var("fw-600")}; }}
.caller-menu-button {{ display: none; }}
.caller-button {{ display: inline-flex; align-items: center; gap: {var("v-8")} 8px;
  min-height: 40px;
  padding: {var("v-8")} 16px; border-radius: {var("r-6")}; border: 1px solid {var("control-line")};
  background: {var("surface")}; color: {var("fg")}; font: inherit;
  text-decoration: none; cursor: pointer; }}
.caller-button-primary {{ background: {var("btn")}; border: 0; padding: {var("v-9")} 17px;
  color: {var("on-btn")}; box-shadow: {var("btn-shadow")}; font-weight: {var("fw-600")}; }}
.caller-notice {{ color: {var("danger-ink")}; background: {var("danger-soft")};
  padding: {var("v-10")} 12px; border-radius: {var("r-6")}; }}
.caller-leave-notice {{ color: {var("warn-ink")}; background: {var("warn-soft")};
  padding: {var("v-10")} 12px; border-radius: {var("r-6")}; margin: 0 0 {var("v-16")}; }}
.caller-input {{ min-height: 40px; padding: {var("v-8")} 10px; border-radius: {var("r-6")};
  width: 100%;
  max-width: 420px; border: 1px solid {var("control-line")}; background: {var("surface")};
  color: {var("fg")}; font: inherit; }}
@media (max-width: {NARROW_BREAKPOINT_PX - 1}px) {{
  .caller-frame {{ grid-template-columns: minmax(0, 1fr); }}
  .caller-menu-button {{ display: inline-flex; align-items: center; justify-content: center;
    width: 40px; height: 40px; border: 1px solid {var("control-line")}; border-radius: {var("r-6")};
    background: {var("surface")}; color: {var("fg")}; font-size: {var("fs-legacy-20")}; }}
  .caller-sidebar {{ display: none; border-right: none;
    border-bottom: 1px solid {var("line")}; }}
  .caller-sidebar[data-open="true"] {{ display: block; grid-column: 1 / -1; }}
}}
@media (forced-colors: active) {{
  .caller-button-primary {{ border: 1px solid ButtonText; padding: {var("v-8")} 16px; }}
}}
"""

SHELL_CSS = f"""
.caller-shell {{ grid-template-columns: {var("nav-w")} minmax(0, 1fr); }}
.caller-shell::before {{ content: ""; position: fixed; inset: 0 0 auto; height: 2px;
  background: {var("tempo")}; z-index: 10; pointer-events: none; }}
.caller-skip {{ position: fixed; top: 8px; left: 8px; z-index: 11; padding: {var("v-8")} 12px;
  color: {var("fg")}; background: {var("surface")}; transform: translateY(-150%); }}
.caller-skip:focus {{ transform: none; }}
.caller-shell main {{ padding: {var("v-18")} 24px {var("v-20")}; }}
.caller-shell .caller-content-flush {{ padding: 0; }}
.caller-shell main, .caller-shell main :focus {{ scroll-margin-top: calc({var("top-h")} + 8px); }}
.caller-shell main:focus-visible {{ outline-offset: -4px; }}
.caller-shell .caller-sidebar {{ grid-area: 1 / 1 / 3 / 2; position: sticky; top: 0;
  height: 100vh; overflow-y: auto; padding: {var("v-14")} 12px {var("v-12")};
  display: flex; flex-direction: column; }}
.caller-shell .caller-sidebar > * {{ flex-shrink: 0; }}
.caller-account {{ display: flex; align-items: center; gap: {var("v-8")} 8px;
  padding: {var("v-12")} 6px;
  margin-top: auto; border: 0; border-top: 1px solid {var("line")}; cursor: pointer;
  background: none; text-align: start; color: {var("fg")}; font: inherit; }}
.caller-account:hover {{ background: {var("hover")}; }}
.caller-avatar {{ display: grid; place-items: center; flex: none; width: 32px; height: 32px;
  border-radius: {var("r-pill")}; background: {var("avatar")}; color: {var("on-btn")};
  font-size: {var("fs-12")}; font-weight: {var("fw-700")}; }}
#caller-user {{ flex: 1; min-width: 0; }}
.caller-name {{ display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
  font-size: {var("fs-12")}; font-weight: {var("fw-700")}; }}
.caller-roles {{ display: block; font-size: {var("fs-11-5")}; color: {var("fg-subtle")}; }}
.caller-shell .caller-nav-group {{ margin: {var("v-16")} 12px {var("v-6")};
  color: {var("fg-subtle")};
  font-size: {var("fs-10-5")}; font-weight: {var("fw-700")}; }}
.caller-shell .caller-sidebar .caller-nav-link {{ position: relative; min-height: 36px;
  padding: {var("v-6")} 12px; border-radius: {var("r-9")}; color: {var("fg-2")};
  font-size: {var("fs-13-5")}; }}
.caller-shell .caller-sidebar .caller-nav-link:hover {{ background: {var("hover")}; }}
.caller-shell .caller-sidebar .caller-nav-link[aria-current] {{
  color: {var("fg")}; background: {var("active-bg")}; }}
.caller-shell .caller-nav-link[aria-current]::before {{ content: ""; position: absolute;
  inset: 8px auto 8px 0; width: 3px; background: {var("tempo")}; }}
.caller-nav-link .allegro-badge {{ margin-inline-start: auto; }}
.caller-shell .caller-topbar {{ grid-area: 1 / 2 / 2 / -1; display: flex; align-items: center;
  gap: {var("v-12")} 12px; position: sticky; top: 0; z-index: 2; min-height: {var("top-h")};
  padding: 0 20px;
  background: {var("top-bg")}; backdrop-filter: blur(12px);
  border-bottom: 1px solid {var("line")}; }}
.caller-separator {{ width: 1px; height: 22px; background: {var("line")}; }}
.caller-environment-card, .caller-environment-pill, .caller-environment-tag {{
  display: flex; align-items: center; gap: {var("v-8")} 8px; }}
.caller-environment-pill {{ min-height: 24px; }}
.caller-environment-card {{ padding: {var("v-8")} 10px; margin: {var("v-12")} 0;
  overflow-wrap: anywhere;
  border: 1px solid {var("warn-line")}; border-radius: {var("r-10")};
  background: {var("warn-ghost")}; }}
.caller-environment-tag {{ flex: none; gap: {var("v-6")} 6px; min-height: 22px; padding: 0 7px;
  color: {var("warn-ink")}; background: {var("warn-soft")}; border-radius: {var("r-6")};
  font-weight: {var("fw-700")}; font-size: {var("fs-11")}; font-family: {var("mono")}; }}
.caller-environment-pill .caller-environment-tag {{ border-radius: {var("r-pill")}; }}
.caller-environment-tag::before {{ content: ""; width: 6px; height: 6px;
  border-radius: {var("r-pill")}; background: {var("warn")}; }}
.caller-breadcrumb {{ display: flex; align-items: center; gap: {var("v-8")} 8px; min-width: 0;
  font-size: {var("fs-13")}; color: {var("fg-subtle")}; }}
.caller-breadcrumb svg {{ flex: none; }}
.caller-tenant {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.caller-breadcrumb [aria-current] {{ flex: none; font-weight: {var("fw-600")};
  color: {var("fg")}; }}
@media (min-width: {NARROW_BREAKPOINT_PX}px) and (max-width: {BREAKPOINT_RAIL_PX}px) {{
  .caller-shell {{ grid-template-columns: {var("nav-w-rail")} minmax(0, 1fr); }}
  .caller-shell .caller-sidebar {{ padding-inline: 6px; }}
  .caller-shell .caller-sidebar a, .caller-shell .caller-sidebar .caller-nav-link,
  .caller-account, .caller-environment-card {{ justify-content: center; padding-inline: 0; }}
  .caller-environment-card {{ padding-block: {var("v-6")}; }}
  .caller-environment-card .caller-environment-tag {{ padding-inline: 4px; gap: {var("v-4")} 4px; }}
  .caller-brand-text, .caller-environment-details, .caller-nav-label,
  .caller-nav-link .allegro-badge, #caller-user, .caller-account .allegro-icon-button {{
    display: none; }}
  .caller-shell .caller-nav-group {{ visibility: hidden; height: 0; margin: {var("v-10")} 0 0;
    overflow: hidden; }}
}}
@media (width < {NARROW_BREAKPOINT_PX}px) {{
  .caller-shell {{ grid-template-columns: auto minmax(0, 1fr); grid-template-rows: auto auto 1fr; }}
  .caller-breadcrumb > :not([aria-current]) {{ display: none; }}
  .caller-shell .caller-topbar {{ gap: {var("v-8")} 8px; padding: 0 12px; }}
  .caller-shell .caller-menu-button {{ display: inline-flex; position: sticky; top: 8px;
    margin: {var("v-8")} 0 {var("v-8")} 8px; z-index: 2; }}
  .caller-shell .caller-sidebar {{ grid-area: 2 / 1 / 3 / -1; height: auto; position: static;
    scroll-margin-top: {var("top-h")}; max-height: calc(100dvh - {var("top-h")}); }}
  .caller-shell .caller-sidebar[data-open="false"] {{ display: none; }}
  .caller-shell main {{ grid-area: 3 / 1 / 4 / -1; }}
}}
"""


def _frame_code() -> str:
    return FRAME_CODE % {"login": LOGIN_ROUTE}


def saved_changes(page: str, disabled: bool | rx.Var[bool]) -> rx.Component:
    from management_app.state.drafts import DraftState

    def discard(target: str | rx.Var[str], label: str | rx.Var[str]) -> rx.Component:
        return cast(
            rx.Component,
            rx.alert_dialog.root(
                rx.alert_dialog.trigger(rx.button(label, variant="outline", disabled=disabled)),
                rx.alert_dialog.content(
                    rx.alert_dialog.title(label),
                    rx.alert_dialog.description(
                        "Restore the saved selection to its base? Live stays unchanged."
                    ),
                    rx.hstack(
                        rx.alert_dialog.cancel(rx.button("Cancel", variant="soft")),
                        rx.alert_dialog.action(
                            rx.button(
                                "Confirm discard",
                                on_click=cast(EventHandler, DraftState.discard)(page, target),
                            )
                        ),
                        justify="end",
                    ),
                ),
            ),
        )

    def row(change: ObjectVar[dict[str, str]]) -> rx.Component:
        return discard(change["key"], "Discard " + change["label"])

    count = cast(Any, DraftState.markers).length()
    return cast(
        rx.Component,
        rx.vstack(
            rx.cond(DraftState.notice != "", rx.text(DraftState.notice, role="status")),
            rx.cond(
                count > 0,
                rx.vstack(
                    rx.text(
                        count.to(str) + rx.cond(count == 1, " saved change", " saved changes"),
                        role="status",
                    ),
                    rx.foreach(DraftState.markers, row),
                    discard("all", "Discard whole draft"),
                    data_testid="saved-changes",
                    align="start",
                    width="100%",
                ),
            ),
            width="100%",
        ),
    )


class _FrameComponent(rx.Component):
    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=symbol)
                for symbol in ("createElement", "Fragment", "useEffect", "useState")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [_frame_code()]


class SessionProbe(_FrameComponent):
    tag = "CallerSessionProbe"
    page: rx.Var[str]
    title_stem: rx.Var[str]


class _TooltipComponent(_FrameComponent):
    def add_imports(self) -> ImportDict:
        return {"@radix-ui/themes": [ImportVar(tag="Tooltip", alias="ShellTooltip", install=False)]}


class Environment(_TooltipComponent):
    tag = "CallerEnvironment"
    card: rx.Var[bool]

    def add_custom_code(self) -> list[str]:
        return [ENVIRONMENT_CODE]


class NavLink(_TooltipComponent):
    # A stateful badge must not move the link away from the page's callerSessionStore.
    _memoization_mode = MemoizationMode(disposition=MemoizationDisposition.NEVER)
    tag = "CallerNavLink"
    page: rx.Var[str]
    route: rx.Var[str]
    label: rx.Var[str]
    current: rx.Var[bool]
    draft_revision: rx.Var[str]
    live: rx.Var[LiveNow]
    warning_count: rx.Var[int]

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag="useRef")],
            "react-router": [ImportVar(tag="Link", alias="ShellLink", install=False)],
        }

    def add_custom_code(self) -> list[str]:
        return [LIVE_CODE, NAV_CODE]


class SessionGate(_FrameComponent):
    tag = "CallerSessionGate"
    when: rx.Var[str]
    page: rx.Var[str]
    pages: rx.Var[list[str]]


class SessionText(_FrameComponent):
    tag = "CallerSessionText"
    field: rx.Var[str]
    separator: rx.Var[str]


class SignIn(_FrameComponent):
    tag = "CallerSignIn"
    label: rx.Var[str]
    route: rx.Var[str]


class LoginNotice(_FrameComponent):
    tag = "CallerLoginNotice"
    expired_message: rx.Var[str]


class SignOut(_FrameComponent):
    tag = "CallerSignOut"
    label: rx.Var[str]


class Redirect(_FrameComponent):
    tag = "CallerRedirect"
    to: rx.Var[str]


class Menu(_FrameComponent):
    tag = "CallerMenu"
    label: rx.Var[str]


class ShellMenu(_FrameComponent):
    tag = "CallerShellMenu"
    page: rx.Var[str]
    narrow: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag="useRef")]}

    def add_custom_code(self) -> list[str]:
        return [SHELL_MENU_CODE]


class Delayed(_FrameComponent):
    tag = "CallerDelayed"
    active: rx.Var[bool]
    delay: rx.Var[int]


class LeaveNotice(_FrameComponent):
    tag = "CallerLeaveNotice"


def gate(when: str, *children: rx.Component, page: str = "") -> rx.Component:
    return SessionGate.create(*children, when=when, page=page)


def sidebar_entries(current: str) -> list[tuple[str, str, str, bool]]:
    """(page, route, label, current) in sidebar order; the gate hides disallowed entries."""
    return [(page, PAGE_ROUTES[page], label, page == current) for page, label, _icon in SIDEBAR]


def _sidebar(current: str) -> rx.Component:
    links = []
    for page, label, icon in SIDEBAR:
        attributes: dict[str, Any] = {"aria_current": "page"} if page == current else {}
        links.append(
            gate(
                "has_page",
                rx.link(
                    rx.icon(icon, size=18, aria_hidden="true"),
                    label,
                    href=PAGE_ROUTES[page],
                    data_testid="nav-" + page,
                    **attributes,
                ),
                page=page,
            )
        )
    return Menu.create(*links, label="Menu")


def _top_bar(page: str) -> rx.Component:
    from management_app.components.profile import profile_menu

    return cast(
        rx.Component,
        rx.el.header(
            rx.link(
                brand_mark("32px", var("r-8")),
                rx.text("Allegro", weight="bold", size="4", color=var("fg")),
                href="/",
                display="flex",
                align_items="center",
                gap=f"{var('v-10')} 10px",
                text_decoration="none",
                aria_label="Allegro",
            ),
            rx.spacer(),
            gate("allowed", theme_toggle(), page=page),
            profile_menu(),
            class_name="caller-topbar",
            role="banner",
            display="flex",
            align_items="center",
            gap=f"{var('v-12')} 12px",
            padding=f"{var('v-10')} 20px",
            border_bottom=f"1px solid {var('line')}",
            background=var("surface"),
        ),
    )


def _environment(*, card: bool) -> rx.Component:
    return Environment.create(
        rx.el.span(
            SessionText.create(field="environmentCode"), class_name="caller-environment-tag"
        ),
        rx.el.span(
            rx.el.strong(SessionText.create(field="environmentName")),
            rx.el.span(
                SessionText.create(field="environmentDescription"),
                display="block",
                font_size=var("fs-11-5"),
                color=var("fg-subtle"),
            ),
            class_name="caller-environment-details",
        )
        if card
        else None,
        card=card,
    )


def _shell_sidebar(
    registry: Registry, current: str, revision: str | rx.Var[str] | None = None
) -> rx.Component:
    from management_app.components.profile import account_card
    from management_app.components.studio_warnings import StudioCountState, live_count_reader

    home = registry.pages[0]
    links: list[rx.Component] = [gate("has_page", live_count_reader(current), page="studio")]
    for group, entries in groupby(registry.pages, key=lambda page: page.group):
        pages = list(entries)
        if group:
            links.append(
                SessionGate.create(
                    rx.el.div(group, class_name="caller-nav-group"),
                    when="has_group",
                    pages=[page.id for page in pages],
                )
            )
        links.extend(
            NavLink.create(
                design_icon(cast(IconName, page.icon)),
                page=page.id,
                route=page.route,
                label=page.label,
                current=page.id == current,
                draft_revision=revision if page.id == DRAFT_BADGE_PAGE else None,
                live=LiveNowState.live if page.id == "overview" else None,
                warning_count=StudioCountState.affected_count if page.id == "studio" else None,
            )
            for page in pages
        )
    return ShellMenu.create(
        rx.link(
            brand_mark("34px", var("r-10")),
            rx.el.span(
                rx.el.strong("Allegro", font_family=var("font-d"), font_size=var("fs-17")),
                rx.el.span(
                    "Voice and text agents",
                    display="block",
                    font_size=var("fs-11-5"),
                    color=var("fg-subtle"),
                ),
                class_name="caller-brand-text",
            ),
            href=home.route,
            aria_label=f"Allegro — {home.label}",
        ),
        _environment(card=True),
        *links,
        account_card(),
        page=current,
        narrow=f"(width < {NARROW_BREAKPOINT_PX}px)",
    )


@dataclass(frozen=True)
class HeaderSlots:
    search: rx.Component | None = None
    draft: rx.Component | None = None
    publish: rx.Component | None = None
    help: rx.Component | None = None
    notifications: rx.Component | None = None


def _shell_header(page: Page, slots: HeaderSlots) -> rx.Component:
    before = [item for item in (slots.search, slots.draft, slots.publish) if item is not None]
    return cast(
        rx.Component,
        rx.el.header(
            _environment(card=False),
            rx.el.nav(
                rx.el.span(
                    SessionText.create(field="tenantDisplayName"), class_name="caller-tenant"
                ),
                design_icon("i-chev-r", size=14),
                rx.el.span(page.breadcrumb, aria_current="page"),
                aria_label="Breadcrumb",
                class_name="caller-breadcrumb",
            ),
            rx.spacer(),
            *before,
            rx.el.span(class_name="caller-separator", aria_hidden="true") if before else None,
            # The padding and negative margins of a ghost button put it over its neighbours.
            theme_toggle(margin="0", padding="0"),
            slots.help,
            slots.notifications,
            class_name="caller-topbar",
        ),
    )


def message_page(heading: str, text: str, *extra: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.vstack(
            rx.heading(heading, size="6"),
            rx.text(text, color=var("fg-muted")),
            *extra,
            spacing="4",
            align="start",
        ),
    )


def _loading() -> rx.Component:
    return cast(
        rx.Component,
        rx.center(
            rx.spinner(size="3"),
            rx.el.span("Loading", class_name="allegro-sr-only"),
            role="status",
            aria_label="Loading",
            min_height="100vh",
            data_testid="frame-loading",
        ),
    )


def frame(
    page: str,
    content: Callable[[], rx.Component],
    *,
    registry: Registry = RELEASE,
    slots: HeaderSlots = HeaderSlots(),
    flush: bool = False,
    personal: bool = False,
) -> rx.Component:
    """The whole page for `page`: gate, login, no access, role required or the frame."""
    from management_app.components.session_warning import session_warning
    from management_app.pages.login import login_view

    current = next((entry for entry in registry.pages if entry.id == page), None)
    if current is None:
        raise ValueError("unknown_page")
    if registry.v2:
        from management_app.components.command_palette import command_palette, keyboard_help
        from management_app.components.notifications import notification_bell

        slots = replace(
            slots,
            search=command_palette(registry),
            help=keyboard_help(page),
            notifications=gate("has_notifications", notification_bell()),
        )
    review: tuple[rx.Component, ...] = ()
    revision = None
    if personal and registry.v2:
        from management_app.components.draft_review import draft_status, triggers
        from management_app.state.drafts import DraftState

        draft, publish = triggers(page)
        slots = replace(slots, draft=draft, publish=publish)
        review = (draft_status(page),)
        revision = DraftState.revision
    chrome = (
        (_shell_sidebar(registry, page, revision), _shell_header(current, slots))
        if registry.v2
        else (_top_bar(page), _sidebar(page))
    )
    return cast(
        rx.Component,
        rx.box(
            rx.el.style(FRAME_CSS + (SHELL_CSS if registry.v2 else "")),
            control_styles()
            if registry.v2 or page in {"communities", "settings", "status"}
            else rx.el.style(SR_ONLY_CSS),
            SessionProbe.create(page=page, title_stem=current.title if registry.v2 else ""),
            gate("loading", _loading()),
            gate("anonymous", login_view(current.route, personal=personal)),
            gate(
                "no_access",
                rx.center(
                    message_page(
                        "No access",
                        "Your account holds neither the editor nor the tester role. "
                        "Ask an administrator for access.",
                        SignOut.create(label="Sign out"),
                    ),
                    min_height="100vh",
                    padding=f"{var('v-24')} 24px",
                    role="main",
                ),
            ),
            gate(
                "signed_in",
                rx.box(
                    *chrome,
                    rx.el.main(
                        *review,
                        LeaveNotice.create(),
                        gate(
                            "role_required",
                            message_page(
                                "Role required",
                                "Your roles do not include access to this page.",
                            ),
                            page=page,
                        ),
                        gate("allowed", content(), page=page),
                        id="caller-content" if registry.v2 else None,
                        tab_index=-1 if registry.v2 else None,
                        class_name="caller-content-flush" if registry.v2 and flush else None,
                        padding=None if registry.v2 else ["20px 16px", "28px 32px"],
                        min_width="0",
                        role="main",
                    ),
                    session_warning(current.route),
                    live_timer(5 if page == "overview" else 30) if registry.v2 else None,
                    class_name="caller-frame caller-shell" if registry.v2 else "caller-frame",
                ),
                page=page,
            ),
            min_height="100vh",
            letter_spacing="0",
        ),
    )


def page_content(
    *,
    loading: rx.Var[bool],
    error: rx.Var[str],
    on_retry: Any,
    content: rx.Component,
    card_sized: bool = False,
) -> rx.Component:
    """Keep owner content mounted; show delayed progress or the owner's safe error copy."""
    return cast(
        rx.Component,
        rx.box(
            Delayed.create(
                loading_state(card_sized=card_sized),
                active=loading,
                delay=1000,
            ),
            rx.cond(error != "", error_state(error, on_retry=on_retry)),
            content,
            width="100%",
        ),
    )


def redirect_page(target: str) -> Callable[[], rx.Component]:
    def page() -> rx.Component:
        return Redirect.create(to=target)

    return page
