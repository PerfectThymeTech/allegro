"""Page-level, polite confirmation of a result already shown by its owner."""

from typing import cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from .controls import _require_text

# Moves the focused control out from under a fixed `cover`. `region` has the final top and bottom.
PROTECT_FOCUS_CODE = """
function allegroProtectFocus(cover, region = cover) {
    const padding = new Map();
    function reveal() {
        const target = document.activeElement;
        if (!target?.matches(":focus-visible") || cover.contains(target)) return;
        const box = target.getBoundingClientRect();
        const style = getComputedStyle(target);
        const ring = parseFloat(style.outlineWidth) + parseFloat(style.outlineOffset);
        const {left, right} = cover.getBoundingClientRect();
        const {top, bottom} = region.getBoundingClientRect();
        if (box.right + ring <= left || box.left - ring >= right ||
            box.bottom + ring <= top || box.top - ring >= bottom) return;

        const distance = Math.ceil(box.bottom + ring - top);
        const ringTop = box.top - ring - distance;
        let port = null;
        for (let p = target.parentElement; p && p !== document.scrollingElement;
             p = p.parentElement) {
            const overflow = getComputedStyle(p).overflowY;
            if (overflow === "visible") continue;
            // Move the whole panel if scrolling inside it would clip the ring at its top.
            if (p.getBoundingClientRect().top + p.clientTop > ringTop) {
                port = null;
            } else if (!port && ["auto", "scroll"].includes(overflow) &&
                       p.scrollHeight > p.clientHeight) {
                port = p;
            }
        }
        port ??= document.scrollingElement;
        if (!port) return;
        const missing = distance - (port.scrollHeight - port.clientHeight - port.scrollTop);
        // At the last Tab stop there may not be enough content left to scroll.
        if (missing > 0) {
            if (!padding.has(port)) padding.set(port, port.style.paddingBottom);
            port.style.paddingBottom = parseFloat(getComputedStyle(port).paddingBottom)
                + missing + "px";
        }
        port.scrollBy({top: distance, behavior: "instant"});
    }
    reveal();
    const observer = new ResizeObserver(reveal);
    observer.observe(cover);
    document.addEventListener("focusin", reveal);
    window.addEventListener("resize", reveal);
    return () => {
        observer.disconnect();
        document.removeEventListener("focusin", reveal);
        window.removeEventListener("resize", reveal);
        for (const [port, original] of padding) port.style.paddingBottom = original;
    };
}
"""

_TOAST_CODE = """
function AllegroConfirmation({resultId, message}) {
    const [current, setCurrent] = useState(null);
    const [hovered, setHovered] = useState(false);
    const toast = useRef(null);

    useEffect(() => {
        setCurrent(message ? {resultId, message} : null);
        if (!message) setHovered(false);
    }, [resultId, message]);

    useLayoutEffect(() => {
        // The fixed region already has the final position during the slide-in.
        if (current) return allegroProtectFocus(toast.current, toast.current.parentElement);
    }, [current]);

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
        ref: toast, className: "allegro-toast",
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
                for name in ("createElement", "useState", "useRef", "useEffect", "useLayoutEffect")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [PROTECT_FOCUS_CODE, _TOAST_CODE]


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
