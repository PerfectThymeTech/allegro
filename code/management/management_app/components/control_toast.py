"""Page-level, polite confirmation of a result already shown by its owner."""

from typing import cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from .controls import _require_text

_TOAST_CODE = """
function AllegroConfirmation({resultId, message}) {
    const [current, setCurrent] = useState(null);
    const [hovered, setHovered] = useState(false);

    useEffect(() => {
        setCurrent(message ? {resultId, message} : null);
        if (!message) setHovered(false);
    }, [resultId, message]);

    useLayoutEffect(() => {
        if (!current || hovered) return;
        const timer = setTimeout(() => {
            setCurrent(latest => latest === current ? null : latest);
        }, 3400);
        return () => clearTimeout(timer);
    }, [current, hovered]);

    if (!current) return null;
    // Keep the hover target mounted across replacements, even when the text repeats.
    return createElement("div", {
        className: "allegro-toast",
        onPointerEnter: () => setHovered(true),
        onPointerLeave: () => setHovered(false)
    }, createElement("span", {key: current.resultId}, current.message));
}
"""


class _Confirmation(rx.Component):
    tag = "AllegroConfirmation"
    result_id: rx.Var[int | str]
    message: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in ("createElement", "useState", "useEffect", "useLayoutEffect")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [_TOAST_CODE]


def toast_region(
    result_id: int | str | rx.Var[int] | rx.Var[str] | None = None,
    message: str | rx.Var[str] | None = None,
) -> rx.Component:
    """Mount once. Use a fresh ID per result and an empty reactive message before the first."""
    children = []
    if result_id is not None or message is not None:
        if not isinstance(result_id, (int, str, rx.Var)) or isinstance(result_id, bool):
            raise ValueError("A confirmation requires a result ID")
        if isinstance(result_id, str):
            _require_text(result_id)
        if message is None or (isinstance(message, rx.Var) and message._var_type is not str):
            raise ValueError("A confirmation requires plain text")
        _require_text(message)
        children.append(_Confirmation.create(result_id=result_id, message=message))
    region = rx.el.div(
        *children,
        role="status",
        aria_live="polite",
        aria_atomic="true",
        class_name="allegro-toast-region",
    )
    return cast(rx.Component, region)
