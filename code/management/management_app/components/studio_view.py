"""How an editor looks at the Agent Studio canvas of the v2 console.

The Structure, Voice and Text view fades the agents without that addition. Everything here runs in
the browser: the chosen view never reaches the server, a draft or a log. `studio.py` holds the
canvas and `pages/studio.py` places the control in the studio bar.
"""

from typing import Any, cast

import reflex as rx

from management_app.components.control_selection import Choice, segmented
from management_app.theme import var

LENSES = {"voice": "Voice", "text": "Text"}

VIEW_CODE = """
const studioLensText = (lens, nodes) => {
    if (lens !== "voice" && lens !== "text") return "Structure view";
    const agents = nodes.filter(node => node.data.kind === "agent");
    const count = agents.filter(node => node.data.card[lens]).length;
    return (lens === "voice" ? "Voice" : "Text") + " view: " + count + " of " +
        studioCount(agents.length, "agent", "agents") + (count === 1 ? " has" : " have") +
        " a " + lens + " addition.";
};
function StudioLensAnnouncer({lens, nodes}) {
    const [text, setText] = useState("");
    const known = useRef(lens);
    useEffect(() => {
        if (known.current === lens) return;
        known.current = lens;
        setText(studioLensText(lens, nodes || []));
    }, [lens]);
    return createElement("span", {
        className: "allegro-sr-only", "aria-live": "polite", "data-testid": "studio-view-announcer"
    }, text);
}
"""


def _faded(part: str = "") -> str:
    return ", ".join(
        f'.studio-canvas[data-lens="{lens}"] .studio-card[data-{lens}="false"]{part}'
        for lens in LENSES
    )


VIEW_CSS = f"""
{_faded()} {{ background: none; box-shadow: none; border-color: {var("line-strong")}; }}
{_faded(" strong")} {{ color: {var("fg-muted")}; font-weight: 400; }}
{_faded(" .studio-chip:not([data-tone='warn'], [data-tone='danger'])")} {{
  background: none; color: {var("fg-muted")}; border-color: {var("line-strong")}; }}
.studio-canvas[data-lens] .studio-card[data-selected="true"] {{
  border-color: {var("voice")}; box-shadow: 0 0 0 2px {var("voice")}; }}
@media (forced-colors: active) {{ {_faded(" strong")} {{ color: GrayText; }} }}
"""


def view_control(lens: Any) -> rx.Component:
    """The view switch of the studio bar; `lens` is the client state it shares with the canvas."""
    group = segmented(
        "View",
        [Choice("structure", "Structure"), *(Choice(key, name) for key, name in LENSES.items())],
        lens.value,
        on_change=lens.set,
    )
    group.children = [
        group.children[0],
        *(
            rx.tooltip(button, content=f"Highlights agents with a {key} addition")
            for key, button in zip(LENSES, group.children[1:], strict=True)
        ),
    ]
    return cast(rx.Component, group)
