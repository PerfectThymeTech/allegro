"""Sidebar account menu and legacy top-bar profile controls.

The profile shows the display name, sign-in account and management roles from `/auth/session`,
read-only. The v2 menu also changes the choices of `preferences.py`; the legacy User Settings has
no controls.
"""

from typing import cast

import reflex as rx
from reflex_base.constants import Dirs
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.frame import SessionText, SignOut
from management_app.components.icons import icon
from management_app.components.preferences import PREFERENCE_CODE, ZONE_LIST_CODE
from management_app.theme import var

ACCOUNT_CODE = r"""
function CallerAccount({children}) {
    const session = useCallerSession();
    const trigger = useRef(null);
    const [profile, setProfile] = useState(false);
    const [zones, setZones] = useState(false);
    const {rawColorMode, setColorMode} = useContext(ColorModeContext);
    const zone = useCallerPreference("timeZone");
    const density = useCallerPreference("density");
    if (!session) return null;
    const words = session.displayName.trim().split(/\s+/);
    const initials = (words.length > 1 ? [words[0], words.at(-1)] : words)
        .map(word => Array.from(word)[0]).join("").toUpperCase();
    const [more, fields, search] = children;
    const refocus = event => {
        event.preventDefault();
        trigger.current?.focus();
    };
    const listed = !["default", "UTC"].includes(zone);
    const group = (name, value, choices) => createElement(AccountMenu.RadioGroup, {
        value, "aria-label": name
    },
        createElement(AccountMenu.Label, {
            "aria-hidden": true, style: {color: "var(--fg-muted)"}
        }, name),
        choices.map(([value, label, choose]) => createElement(AccountMenu.RadioItem, {
            key: value, value,
            style: {height: "auto", minHeight: "var(--space-6)", overflowWrap: "anywhere"},
            // Without a choice of its own, the entry closes the menu and opens the list.
            onSelect: choose ? event => { event.preventDefault(); choose(); }
                : () => setZones(true)
        }, label)));
    const choose = (name, value) => () => window.__callerChoose(name, value);
    const theme = value => () => {
        window.__callerChoose("theme", value);
        setColorMode(value);
    };
    return createElement(Fragment, null,
      createElement(AccountDialog.Root, {open: profile, onOpenChange: setProfile},
        createElement(AccountMenu.Root, null,
            createElement(AccountMenu.Trigger, null,
                createElement("button", {
                    ref: trigger, type: "button", className: "caller-account",
                    "aria-label": "Account menu", "aria-describedby": "caller-user"
                },
                    createElement("span", {className: "caller-avatar", "aria-hidden": true},
                        initials),
                    createElement("span", {id: "caller-user"},
                        createElement("span", {className: "caller-name"}, session.displayName),
                        createElement("span", {className: "caller-roles"},
                            session.roles.join(" · "))),
                    createElement("span", {
                        className: "allegro-control allegro-button allegro-button-ghost " +
                            "allegro-size-sm allegro-icon-button", "aria-hidden": true
                    }, more))),
            createElement(AccountMenu.Content, {align: "end", loop: true,
                maxWidth: "min(320px, calc(100vw - 24px))",
                onCloseAutoFocus: event => { if (profile || zones) event.preventDefault(); }
            },
                group("Theme", rawColorMode, [
                    ["light", "Light", theme("light")],
                    ["dark", "Dark", theme("dark")],
                    ["system", "Match system", theme("system")]]),
                createElement(AccountMenu.Separator),
                group("Time zone", zone, [
                    ["default", `Browser (${callerZoneName("default")})`, choose("timeZone", "")],
                    ["UTC", "UTC", choose("timeZone", "UTC")],
                    [listed ? zone : "list",
                        "Choose from list" + (listed ? ` (${callerZoneName(zone)})` : "")]]),
                createElement(AccountMenu.Separator),
                group("Density", density, [
                    ["default", "Comfortable", choose("density", "")],
                    ["compact", "Compact", choose("density", "compact")]]),
                createElement(AccountMenu.Separator),
                createElement(AccountMenu.Item, {onSelect: () => setProfile(true)}, "Profile"),
                createElement(AccountMenu.Item, {onSelect: callerSignOut}, "Sign out"))),
        createElement(AccountDialog.Content, {
            maxWidth: "420px", "aria-describedby": undefined,
            onCloseAutoFocus: refocus
        }, fields)),
      createElement(AccountDialog.Root, {open: zones, onOpenChange: setZones},
        createElement(AccountDialog.Content, {
            className: "caller-palette", align: "start", maxWidth: "420px",
            "aria-describedby": undefined, onCloseAutoFocus: refocus
        },
            createElement(AccountDialog.Title, {
                size: "3", mb: "0", style: {padding: "var(--v-14) 16px 0"}
            }, "Time zone"),
            createElement(CallerZoneList, {
                chosen: callerZone(zone), onChoose: value => {
                    choose("timeZone", value)();
                    setZones(false);
                }
            }, search))));
}
"""


class _Account(rx.Component):
    tag = "CallerAccount"

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in (
                    "Fragment",
                    "useContext",
                    "useEffect",
                    "useRef",
                    "useState",
                    "useSyncExternalStore",
                )
            ],
            f"$/{Dirs.CONTEXTS_PATH}": [ImportVar(tag="ColorModeContext")],
            "@radix-ui/themes": [
                ImportVar(tag="DropdownMenu", alias="AccountMenu", install=False),
                ImportVar(tag="Dialog", alias="AccountDialog", install=False),
            ],
        }

    def add_custom_code(self) -> list[str]:
        return [PREFERENCE_CODE, ZONE_LIST_CODE, ACCOUNT_CODE]


def _row(label: str, field: str, test_id: str, separator: str = ", ") -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.dt(label, color=var("fg-muted"), font_size=var("fs-13")),
            rx.el.dd(
                SessionText.create(field=field, separator=separator),
                margin="2px 0 0",
                overflow_wrap="anywhere",
                data_testid=test_id,
            ),
        ),
    )


def _profile(title: str, separator: str) -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.dialog.title(title),
            rx.el.dl(
                _row("Name", "displayName", "profile-name"),
                _row("Account", "account", "profile-account"),
                _row("Roles", "roles", "profile-roles", separator),
                display="grid",
                gap=f"{var('v-12')} 12px",
            ),
            rx.flex(
                rx.dialog.close(rx.button("Close", variant="soft")),
                justify="end",
                margin_top=var("v-16"),
            ),
        ),
    )


def account_card() -> rx.Component:
    return _Account.create(
        icon("i-more", size=14), _profile("Profile", " · "), icon("i-search", size=14)
    )


def profile_menu() -> rx.Component:
    return cast(
        rx.Component,
        rx.hstack(
            rx.dialog.root(
                rx.dialog.trigger(
                    rx.button(
                        rx.icon("circle-user", size=16, aria_hidden="true"),
                        "User Profile",
                        variant="outline",
                        color_scheme="gray",
                        data_testid="open-profile",
                    )
                ),
                rx.dialog.content(_profile("User Profile", ", "), max_width="420px"),
            ),
            rx.dialog.root(
                rx.dialog.trigger(
                    rx.button(
                        rx.icon("sliders-horizontal", size=16, aria_hidden="true"),
                        "User Settings",
                        variant="outline",
                        color_scheme="gray",
                        data_testid="open-user-settings",
                    )
                ),
                rx.dialog.content(
                    rx.dialog.title("User Settings"),
                    rx.dialog.description(
                        "Coming soon. Personal preferences will be added in a later release."
                    ),
                    rx.flex(
                        rx.dialog.close(rx.button("Close", variant="soft")),
                        justify="end",
                        margin_top=var("v-16"),
                    ),
                    max_width="420px",
                ),
            ),
            SignOut.create(label="Sign out"),
            spacing="2",
            wrap="wrap",
            justify="end",
        ),
    )
