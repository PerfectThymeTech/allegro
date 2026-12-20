"""Sidebar account menu and legacy top-bar profile controls.

The profile shows the display name, sign-in account and management roles from `/auth/session`,
read-only. User Settings has no controls in this release.
"""

from typing import cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.frame import SessionText, SignOut
from management_app.components.icons import icon
from management_app.theme import var

ACCOUNT_CODE = r"""
function CallerAccount({children}) {
    const session = useCallerSession();
    const trigger = useRef(null);
    const [profile, setProfile] = useState(false);
    if (!session) return null;
    const words = session.displayName.trim().split(/\s+/);
    const initials = (words.length > 1 ? [words[0], words.at(-1)] : words)
        .map(word => Array.from(word)[0]).join("").toUpperCase();
    const [more, fields] = children;
    return createElement(AccountDialog.Root, {open: profile, onOpenChange: setProfile},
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
                onCloseAutoFocus: event => { if (profile) event.preventDefault(); }
            },
                createElement(AccountMenu.Item, {onSelect: () => setProfile(true)}, "Profile"),
                createElement(AccountMenu.Item, {onSelect: callerSignOut}, "Sign out"))),
        createElement(AccountDialog.Content, {
            maxWidth: "420px", "aria-describedby": undefined,
            onCloseAutoFocus: event => {
                event.preventDefault();
                trigger.current?.focus();
            }
        }, fields));
}
"""


class _Account(rx.Component):
    tag = "CallerAccount"

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag="useRef")],
            "@radix-ui/themes": [
                ImportVar(tag="DropdownMenu", alias="AccountMenu", install=False),
                ImportVar(tag="Dialog", alias="AccountDialog", install=False),
            ],
        }

    def add_custom_code(self) -> list[str]:
        return [ACCOUNT_CODE]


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
                gap="12px",
            ),
            rx.flex(
                rx.dialog.close(rx.button("Close", variant="soft")),
                justify="end",
                margin_top="16px",
            ),
        ),
    )


def account_card() -> rx.Component:
    return _Account.create(icon("i-more", size=14), _profile("Profile", " · "))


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
                        margin_top="16px",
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
