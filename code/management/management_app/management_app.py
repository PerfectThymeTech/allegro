"""The management frontend: one authenticated frame around every page, plus its health API.

`create_app` always serves the login page and the dashboard route with the health API. When an
`EditorServices` bundle is passed it also registers the Community and Agent, Test, Status and
Settings pages behind the Reflex socket guard, and redirects the old `/configuration` routes.
Reflex registers states in a context that is forked while the app is built, so the pages and
states are imported before that fork; moving those imports later breaks the frontend export.
"""

import os
from contextlib import AbstractContextManager, nullcontext
from functools import partial
from typing import TYPE_CHECKING, cast

import reflex as rx
from fastapi import FastAPI
from reflex_base.registry import RegistrationContext
from reflex_base.utils.exceptions import ReflexRuntimeError
from starlette.types import ASGIApp

from management_app import theme
from management_app.frame_protection import FrameProtection
from management_app.health import create_health_api, lifecycle
from management_app.page_registry import RELEASE, V2, Registry
from management_app.services.ports import ReadinessPort
from management_app.settings import Settings

if TYPE_CHECKING:
    from management_app.composition import (
        ManagedApplication,
        ManagementAuthority,
        ManagementRequest,
        ManagementResourcesFactory,
    )
    from management_app.state.editor_draft import EditorServices


def create_app(
    settings: Settings | None = None,
    *,
    dependencies: ReadinessPort | None = None,
    editor: EditorServices | None = None,
    registry: Registry = RELEASE,
) -> rx.App:
    from management_app.components.frame import frame, redirect_page
    from management_app.components.preferences import preference_script
    from management_app.pages.login import login_page
    from management_app.state.editor_draft import personal_drafts

    configuration = settings or Settings()
    api = editor.api if editor is not None else create_health_api(configuration, dependencies)
    if editor is not None:
        api.state.editor_services = editor
    selected = registry if editor is not None else RELEASE
    pages = selected.pages if editor is not None else selected.pages[:1]
    # State imports must register in the base context before the fork.
    bindings = [(page, page.bind(selected)) for page in pages]
    personal = personal_drafts(editor)
    if personal:
        from management_app.state.drafts import draft_page

    def browser_error(exception: Exception) -> None:
        """Log only that a browser reported an error: the exception carries the browser's text."""
        api.state.telemetry.record("browser_error_reported", outcome="failure")

    registration = RegistrationContext.ensure_context()
    context: AbstractContextManager[object]
    try:
        _registered_app = registration.app
    except ReflexRuntimeError:
        context = nullcontext()
    else:
        context = registration.fork()
    with context:
        application = rx.App(
            api_transformer=api,
            frontend_exception_handler=browser_error,
            style={"letter_spacing": "0"},
            head_components=[
                rx.el.style(theme.theme_css()),
                *([preference_script()] if selected.v2 else []),
            ],
        )
        application.app_wraps[(5, "Overlay")] = _signed_in_overlay
        application.register_lifespan_task(lifecycle, api=api, settings=configuration)
        for page, (content, on_load) in bindings:
            if personal:
                content = draft_page(content)
            application.add_page(
                partial(
                    frame,
                    page.id,
                    content,
                    registry=selected,
                    flush=page.flush,
                    personal=personal,
                ),
                route=page.route,
                title="Allegro Console" if selected.v2 else f"{page.title} | Allegro",
                on_load=on_load,
            )
            if page.route == "/":
                application.add_page(
                    partial(login_page, personal=True) if personal else login_page,
                    route="/login",
                    title="Sign in | Allegro",
                )
        if editor is not None:
            for old, new in selected.redirects.items():
                application.add_page(redirect_page(new), route=old, title="Allegro")
    return application


def _signed_in_overlay(stateful: bool) -> rx.Component | None:
    """Connection notices only for signed-in users; the login page has no socket by design."""
    from reflex.app import default_overlay_component

    from management_app.components.frame import gate

    if not stateful:
        return None
    return cast(rx.Component, rx.fragment(gate("signed_in", default_overlay_component())))


async def create_managed_app(
    settings: Settings | None = None,
    *,
    registry: Registry = RELEASE,
    resources: ManagementResourcesFactory,
    authority: ManagementAuthority | None,
    request: ManagementRequest | None = None,
) -> ManagedApplication:
    """Explicit reviewed-resource composition; no setting or fixture enables it by default."""
    if authority is None or resources is None:
        raise ValueError("explicit_management_composition_authority_required")
    from management_app.composition import compose_management

    return await compose_management(
        settings or Settings(),
        request=request,
        resources=resources,
        authority=authority,
        registry=registry,
    )


def editor_asgi(application: rx.App, *, additional_paths: frozenset[str] = frozenset()) -> ASGIApp:
    from management_app.reflex_security import ProtectedReflexBoundary, install_reflex_security
    from management_app.state.editor_draft import EditorServices

    api = application.api_transformer
    if not isinstance(api, FastAPI) or not isinstance(
        getattr(api.state, "editor_services", None), EditorServices
    ):
        raise RuntimeError("editor_services_required")
    RegistrationContext.set(application._registration_context)
    asgi = application()
    install_reflex_security(
        application, guard=api.state.editor_services.guard, telemetry=api.state.telemetry
    )
    return ProtectedReflexBoundary(
        asgi,
        registration=application._registration_context,
        additional_paths=additional_paths,
    )


def create_app_from_environment() -> ASGIApp:
    """Container entrypoint: local mode is the health-only shell, live mode composes at start."""
    from management_app.start import require_frontend

    settings = Settings()
    require_frontend(settings.release_registry(), drafts=settings.draft_storage == "enabled")
    if settings.mode != "live":
        return FrameProtection(app())
    from granian.utils.proxies import wrap_asgi_with_proxy_headers

    from management_app.live import LiveManagementApplication

    # The ingress terminates TLS and is the only way in; the scheme checks need its forwarded proto.
    return cast(
        ASGIApp,
        wrap_asgi_with_proxy_headers(
            FrameProtection(LiveManagementApplication(settings)), trusted_hosts="*"
        ),
    )


def export_app(*, registry: Registry = RELEASE, drafts: bool = False) -> rx.App:
    """The frontend export registers every page through a build-only stub (research R-12)."""
    # The live console also registers these states, and the version of a page covers all of them.
    import management_app.live  # noqa: F401
    from management_app.frontend_export import export_editor

    return create_app(editor=export_editor(drafts=drafts), registry=registry)


match os.environ.get("CALLER_FRONTEND_EXPORT"):
    case "1":
        app = export_app()
    case "v2":
        app = export_app(registry=V2)
    case "v2-drafts":
        app = export_app(registry=V2, drafts=True)
    case _:
        app = create_app()
