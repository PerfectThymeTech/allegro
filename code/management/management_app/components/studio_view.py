"""How an editor looks at the Agent Studio canvas of the v2 console.

The Structure, Voice and Text view fades the agents without that addition. The toolbar and the keys
change the zoom and open the outline, and the minimap moves the canvas. Everything here runs in the
browser: no view setting reaches the server, a draft or a log. `studio.py` holds the canvas and
`pages/studio.py` places the view control in the studio bar.
"""

from typing import Any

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
// `known` is the last view that was restored or announced; only an editor's change differs from it.
function StudioLensAnnouncer({lens, nodes, actor, known}) {
    const [text, setText] = useState("");
    useEffect(() => {
        if (known.current === lens) return;
        known.current = lens;
        setText(studioLensText(lens, nodes || []));
        studioSaveView(actor, {lens});
    }, [lens]);
    return createElement("span", {
        className: "allegro-sr-only", "aria-live": "polite", "data-testid": "studio-view-announcer"
    }, text);
}
const studioLevel = zoom => Math.round(zoom * 100);
const studioZoom = (level, step) => Math.min(200, Math.max(20, level + step));
const studioKeys = {"+": "in", "-": "out", "0": "full", f: "fit", F: "fit"};
const studioKey = event => {
    if (event.defaultPrevented || event.nativeEvent?.isComposing ||
        event.ctrlKey || event.altKey || event.metaKey ||
        event.target.closest("input, textarea, select, [contenteditable]")) return null;
    return studioKeys[event.key] || null;
};
const studioTools = {
    outline: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
    out: "M5 12h14", in: "M12 5v14M5 12h14",
    fit: "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"
};
function StudioToolbar({onAct, outlineOpen, onOutline, outlineButton}) {
    const level = useStore(state => studioLevel(state.transform[2]));
    const tool = (name, label, props) => createElement("button", {
        type: "button", "aria-label": label, title: label, onClick: () => onAct(name), ...props
    }, createElement("svg", {
        viewBox: "0 0 24 24", width: 16, height: 16, "aria-hidden": true, fill: "none",
        stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round"
    }, createElement("path", {d: studioTools[name]})));
    // A button at its limit keeps the focus, so it is marked and not removed from use.
    const zoom = (name, label, key, limit) => tool(name, label, {
        "aria-disabled": level === limit, "aria-keyshortcuts": key,
        "aria-describedby": "studio-zoom-level"
    });
    return createElement("div", {
        role: "group", "aria-label": "Canvas", className: "studio-toolbar"
    },
        tool("outline", "Show outline", {
            ref: outlineButton, "aria-expanded": !!outlineOpen,
            onClick: () => onOutline(!outlineOpen)
        }),
        zoom("out", "Zoom out", "-", 20),
        createElement("span", {
            id: "studio-zoom-level", "data-testid": "studio-zoom-level"
        }, level + "%"),
        zoom("in", "Zoom in", "+", 200),
        tool("fit", "Fit to screen", {"aria-keyshortcuts": "F"}));
}
function useStudioOutline(open, onOutline) {
    const button = useRef(null);
    useEffect(() => {
        if (!open) return;
        const close = event => {
            if (event.key !== "Escape" || event.defaultPrevented ||
                !event.target.closest(".studio-outline")) return;
            button.current?.focus();
            onOutline(false);
        };
        document.addEventListener("keydown", close);
        return () => document.removeEventListener("keydown", close);
    }, [open]);
    return button;
}
const studioViewKey = actor => "caller-studio-view:" + window.location.origin + ":" + actor;
const studioReadView = actor => {
    let value = null;
    try {
        if (actor) value = JSON.parse(window.localStorage.getItem(studioViewKey(actor)));
    } catch (error) {}
    const {lens, x, y, zoom} = value || {};
    const kept = {lens: ["voice", "text"].includes(lens) ? lens : "structure"};
    const usable = [x, y, zoom].every(Number.isFinite) && zoom >= 0.2 && zoom <= 2;
    return usable ? {...kept, x, y, zoom} : kept;
};
const studioSaveView = (actor, change) => {
    if (!actor) return;
    try {
        window.localStorage.setItem(
            studioViewKey(actor), JSON.stringify({...studioReadView(actor), ...change}));
    } catch (error) {}
};
// `saved` holds the card positions and collapsed communities of `callerReadView`.
const studioShows = ({x, y, zoom}, width, height, nodes, saved) => {
    const own = node => {
        const card = saved[node.id] || {};
        return Number.isFinite(card.x) && Number.isFinite(card.y) ? card : node.position;
    };
    const byId = new Map(nodes.map(node => [node.id, node]));
    return nodes.some(node => {
        const parent = byId.get(node.parentId);
        if (parent && saved[parent.id]?.collapsed) return false;
        const from = parent ? own(parent) : {x: 0, y: 0};
        const left = (own(node).x + from.x) * zoom + x, top = (own(node).y + from.y) * zoom + y;
        const tall = saved[node.id]?.collapsed ? 96 : node.style.height;
        return left < width && top < height &&
            left + node.style.width * zoom > 0 && top + tall * zoom > 0;
    });
};
// Restores the view of this user once the items are known. Without a usable position, everything
// fits, and fits again after a change of the size until the editor zooms or moves.
function useStudioMemory({actor, nodes, area, flow, onLens}) {
    const known = useRef("structure"), moved = useRef(false);
    const ready = !!(area && flow && nodes?.length);
    useEffect(() => {
        if (!ready) return;
        const {lens, ...place} = studioReadView(actor);
        known.current = lens;
        onLens(lens);
        moved.current = "zoom" in place && studioShows(
            place, area.clientWidth, area.clientHeight, nodes, callerReadView(actor));
        if (moved.current) flow.setViewport(place);
        const observer = new ResizeObserver(() => {
            if (!moved.current) studioFit(area, flow);
        });
        observer.observe(area);
        return () => observer.disconnect();
    }, [ready, area, flow, actor]);
    return [known, moved];
}
const studioMapSize = {width: 180, height: 120};
const studioMapClass = node => {
    if (node.data.kind !== "community") return "studio-map-agent";
    const {states} = node.data.card;
    return states.includes("invalid") ? "studio-map-invalid"
        : states.includes("unreachable") ? "studio-map-unreachable" : "";
};
// The outline and the cards are the accessible way, so the minimap is hidden from screen readers.
function StudioMinimap({flow, nodes, onMoved}) {
    // A selected agent marks its community, because the minimap shows no agents.
    const around = nodes.find(node => node.selected && node.parentId)?.parentId;
    return createElement("div", {
        className: "studio-minimap", "aria-hidden": true, onPointerDownCapture: onMoved
    }, createElement(MiniMap, {
        pannable: true, style: studioMapSize,
        nodeClassName: node => studioMapClass(node) + (node.id === around ? " selected" : ""),
        onClick: (_event, {x, y}) => flow?.setCenter(x, y, {zoom: flow.getZoom()})
    }));
}
// Where the canvas and the parts in front of it are on the page; a hidden minimap takes no space.
const studioParts = canvas => {
    const box = part => canvas.querySelector(part).getBoundingClientRect();
    const map = box(".studio-minimap .react-flow__minimap");
    return {
        area: canvas.getBoundingClientRect(), toolbar: box(".studio-toolbar"),
        legend: box(".studio-legend"), map: map.width ? map : null
    };
};
// Fits everything above the toolbar and either above or left of the minimap, whichever shows it
// larger. If neither place reaches 20 percent, both get the space for the legend before the choice.
// If that isn't enough either, an item with the keyboard focus comes first.
const studioFit = async (canvas, flow) => {
    const {area, toolbar, map} = studioParts(canvas);
    const gap = 18, bottom = area.bottom - toolbar.top + gap;
    const padding = {top: 144, right: 24, bottom, left: 24};
    const places = !map ? [padding] : [
        {...padding, bottom: Math.max(bottom, area.bottom - map.top + gap)},
        {...padding, right: area.right - map.left + gap}
    ];
    // The declared sizes, because the first fit runs before React Flow has measured the cards.
    const boxes = flow.getNodes().filter(node => !node.hidden).map(({id, style}) => {
        const {x, y} = flow.getInternalNode(id).internals.positionAbsolute;
        return {x, y, right: x + style.width, bottom: y + style.height};
    });
    const span = (from, to) => Math.max(...boxes.map(box => box[to])) -
        Math.min(...boxes.map(box => box[from]));
    const wide = span("x", "right"), tall = span("y", "bottom");
    const zoom = ({top, right, bottom, left}) => Math.min(
        (area.width - left - right) / wide, (area.height - top - bottom) / tall);
    const usable = places.some(place => zoom(place) >= 0.2)
        ? places : places.map(place => ({...place, top: gap}));
    const best = usable.reduce((one, other) => zoom(other) > zoom(one) ? other : one);
    await flow.fitView({
        padding: Object.fromEntries(
            Object.entries(best).map(([side, space]) => [side, Math.ceil(space) + "px"])),
        maxZoom: 1
    });
    requestAnimationFrame(() => studioUncover(document.activeElement, flow));
};
// The keyboard can reach a card or a button that is off the canvas or behind something. A card
// that shows nothing of itself and a button that isn't fully visible then move to the middle.
const studioUncover = (item, flow) => {
    const card = item.matches(".react-flow__node:focus-visible");
    if (!flow || !(card || item.matches(".react-flow__node button:focus-visible"))) return;
    studioPlace(item, flow, card);
};
// With `part`, an item that shows a part of itself stays. `onMove` runs before the canvas moves.
const studioPlace = (item, flow, part, onMove) => {
    const canvas = item.closest(".studio-canvas");
    // The browser scrolls to an item off the canvas; React Flow undoes that, but only later.
    canvas.querySelector(".react-flow").scrollTo(0, 0);
    const {area, toolbar, legend, map} = studioParts(canvas);
    const box = item.getBoundingClientRect();
    const within = (one, other) => one.left >= other.left && one.right <= other.right &&
        one.top >= other.top && one.bottom <= other.bottom;
    const meets = (one, other) => one.left < other.right && one.right > other.left &&
        one.top < other.bottom && one.bottom > other.top;
    const shown = {
        left: Math.max(box.left, area.left), right: Math.min(box.right, area.right),
        top: Math.max(box.top, area.top), bottom: Math.min(box.bottom, area.bottom)
    };
    const covers = [toolbar, legend, map].filter(Boolean);
    if (part ? meets(box, area) && !covers.some(cover => within(shown, cover))
        : within(box, area) && !covers.some(cover => meets(box, cover))) return;
    // The middle between the legend and the toolbar. Without enough room there, the legend closes,
    // and an item that is still too large shows its start.
    const room = () => toolbar.top - studioParts(canvas).legend.bottom;
    if (room() < box.height) canvas.querySelector(".studio-legend").open = false;
    const top = room() < box.height ? area.top : studioParts(canvas).legend.bottom;
    const {x, y, zoom} = flow.getViewport();
    onMove?.();
    flow.setViewport({
        x: x + area.left - box.left + Math.max(0, (area.width - box.width) / 2),
        y: y + top - box.top + Math.max(0, (toolbar.top - top - box.height) / 2), zoom
    });
};
// The ways without dragging: the Move buttons of the inspector and a choice in the outline.
// Returns the item of the outline that still waits for its selection.
function useStudioWays({nodes, localNodes, changed, area, flow, moved}) {
    const chosen = useRef(null);
    // An agent of a collapsed community shows its community.
    const place = (id, part) => {
        const parent = nodes.find(node => node.id === id)?.parentId;
        const [item] = [id, parent].map(key =>
            area.querySelector('.react-flow__node[data-id="' + key + '"]')).filter(Boolean);
        if (item) studioPlace(item, flow, part, () => { moved.current = true; });
    };
    const show = id => requestAnimationFrame(async () => {
        if (!moved.current) await studioFit(area, flow);
        place(id, false);
    });
    useEffect(() => {
        if (!area || !flow) return;
        const move = ({detail}) => {
            const node = localNodes.find(({id}) => id === detail.id);
            if (!node) return;
            const room = nodes.find(({id}) => id === node.parentId)?.style;
            const within = (at, most) => Math.min(Math.max(at, room ? 0 : -100000), most);
            const most = room ? {x: room.width - node.style.width,
                y: room.height - node.style.height} : {x: 100000, y: 100000};
            const [from, to] = [[0, 0], detail.step].map(([x, y]) => ({
                x: within(within(node.position.x, most.x) + x, most.x),
                y: within(within(node.position.y, most.y) + y, most.y)
            }));
            detail.moved = from.x !== to.x || from.y !== to.y;
            if (!detail.moved) return;
            changed([{type: "position", id: node.id, position: to, dragging: false}]);
            requestAnimationFrame(() => place(node.id, true));
        };
        const choose = event => {
            const id = event.target.closest?.(".studio-outline [data-node]")?.dataset.node;
            if (!id) return;
            chosen.current = id;
            show(id);
        };
        window.addEventListener("studio-move", move);
        document.addEventListener("click", choose);
        return () => {
            window.removeEventListener("studio-move", move);
            document.removeEventListener("click", choose);
        };
    });
    // The inspector opens with the selection and can make the canvas narrower.
    useEffect(() => {
        const id = chosen.current;
        if (!id || !nodes.some(node => node.id === id && node.selected)) return;
        chosen.current = null;
        show(id);
    }, [nodes]);
    return chosen;
}
"""


def _faded(part: str = "") -> str:
    return ", ".join(
        f'.studio-canvas[data-lens="{lens}"] .studio-card[data-{lens}="false"]{part}'
        for lens in LENSES
    )


VIEW_CSS = f"""
{_faded()} {{ background: none; box-shadow: none; border-color: {var("line-strong")}; }}
{_faded(" strong")} {{ color: {var("fg-muted")}; font-weight: {var("fw-400")}; }}
{_faded(" .studio-chip:not([data-tone='warn'], [data-tone='danger'])")} {{
  background: none; color: {var("fg-muted")}; border-color: {var("line-strong")}; }}
.studio-canvas[data-lens] .studio-card[data-selected="true"] {{
  border-color: {var("voice")}; box-shadow: 0 0 0 2px {var("voice")}; }}
.studio-toolbar {{ position: absolute; bottom: 12px; left: 12px; z-index: 5; display: flex;
  flex-wrap: wrap; align-items: center; max-width: calc(100% - 24px); box-sizing: border-box;
  padding: {var("v-4")} 4px; border: 1px solid {var("line-strong")}; border-radius: {var("r-10")};
  background: {var("surface")}; color: {var("fg-2")}; font-size: {var("fs-12-5")}; }}
.studio-toolbar button, .studio-move button {{ display: grid; place-items: center; width: 32px;
  height: 32px; padding: 0; border: 0; border-radius: {var("r-6")}; background: none;
  color: inherit; cursor: pointer; }}
.studio-toolbar button:hover, .studio-move button:hover {{ background: {var("hover")}; }}
.studio-toolbar button[aria-expanded="true"] {{ background: {var("voice-soft")};
  color: {var("voice-ink")}; }}
.studio-toolbar button[aria-disabled="true"] {{ color: {var("fg-muted")}; opacity: .5;
  background: none; cursor: default; }}
.studio-toolbar span {{ min-width: 44px; text-align: center; font-variant-numeric: tabular-nums; }}
.studio-canvas {{ container: studio-canvas / size; }}
.studio-minimap {{ display: none; }}
.studio-minimap .react-flow__minimap {{ margin-bottom: 22px; overflow: hidden;
  border: 1px solid {var("line-strong")}; border-radius: {var("r-10")};
  background: {var("surface")};
  --xy-minimap-mask-background-color: color-mix(in srgb, {var("fg-muted")} 25%, transparent); }}
.studio-minimap svg {{ display: block; cursor: pointer; }}
.studio-minimap .react-flow__minimap-node {{ vector-effect: non-scaling-stroke; stroke-width: 1px;
  fill: {var("grp-bg")}; stroke: {var("fg-muted")}; }}
.studio-minimap .studio-map-agent {{ display: none; }}
.studio-minimap .studio-map-unreachable {{ stroke: {var("warn")}; stroke-dasharray: 7px 4px; }}
.studio-minimap .studio-map-invalid {{ stroke: {var("danger")}; stroke-dasharray: 2px 3px; }}
.studio-minimap .react-flow__minimap-node.selected {{ stroke: {var("voice")}; stroke-width: 3px; }}
/* The legend scrolls in the height that the toolbar and the minimap leave. */
.studio-canvas > .studio-legend {{ box-sizing: border-box; max-height: calc(100% - 78px); }}
@container studio-canvas (max-width: 230px) {{
  .studio-canvas > .studio-legend {{ max-height: calc(100% - 142px); }}
}}
@container studio-canvas (min-width: 600px) and (min-height: 420px) {{
  .studio-minimap {{ display: block; }}
  .studio-canvas > .studio-legend {{ max-height: calc(100% - 171px); }}
}}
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
    return group
