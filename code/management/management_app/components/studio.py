"""The Agent Studio canvas and inspector of the v2 console.

`StudioCanvas` draws the nodes and paths that `ConfigurationEditorState` derives. It shares the
saved positions and collapse state with the legacy canvas (`configuration_graph.py`). Like there,
the browser only reports a pick or a drawn link; the server owns selection and every rule. State
shows as text, icon or line style, and each item's accessible name repeats it.

`StudioInspector` is the panel beside the canvas. Below 960 px it is a drawer that opens for a
selection or on request, takes the focus and gives it back when it closes.
"""

from typing import Any, cast

import reflex as rx
from reflex.utils.imports import ImportDict, ImportVar

from management_app.components.configuration_graph import ConfigurationGraph
from management_app.components.studio_view import VIEW_CODE, VIEW_CSS
from management_app.theme import var

STUDIO_CODE = """
const studioShapes = {
    lock: "M5 11h14v9H5zM8 11V8a4 4 0 0 1 8 0v3",
    warn: "M12 3.8l9 15.7H3zM12 10v4.2M12 17h.01",
    invalid: "M6.5 6.5l11 11M17.5 6.5l-11 11",
    disabled: "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 0 0 0-17zM6 6l12 12",
    flag: "M6 21V4M6 4.5h11l-2 4 2 4H6",
    bolt: "M13 3L5.5 13.5h6L10.5 21 18 10.5h-6z",
    handover: "M4 8h13.5M14 4.5L17.5 8 14 11.5M20 16H6.5M10 12.5L6.5 16l3.5 3.5",
    open: "M6 9.5l6 6 6-6",
    closed: "M9.5 6l6 6-6 6",
    left: "M19 12H5M11 6l-6 6 6 6", up: "M12 19V5M6 11l6-6 6 6",
    down: "M12 5v14M6 13l6 6 6-6", right: "M5 12h14M13 6l6 6-6 6"
};
const studioIcon = name => createElement("svg", {
    viewBox: "0 0 24 24", width: 13, height: 13, "aria-hidden": true, fill: "none",
    stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round"
}, createElement("path", {d: studioShapes[name]}));
const studioChip = (tone, icon, text, title) => createElement("span", {
    key: title || text, className: "studio-chip", "data-tone": tone, title
}, icon ? studioIcon(icon) : null, text === "" ? null : createElement("span", null, text));
const studioStates = {
    default: ["plain", "lock", "Default"], unreachable: ["warn", "warn", "Unreachable"],
    invalid: ["danger", "invalid", "Invalid"], disabled: ["plain", "disabled", "Disabled"]
};
const studioCount = (count, one, many) => count + " " + (count === 1 ? one : many);
const studioLines = {
    fixed: {name: "Always", color: "var(--edge-soft)", width: 2, dash: "7 5", label: "always"},
    routing: {name: "Routing", color: "var(--edge)", width: 1.5, dash: ""},
    connection: {name: "Connection", color: "var(--edge)", width: 3, dash: "", label: "connection"},
    handover: {name: "Handover", color: "var(--agent)", width: 2, dash: "10 3 2 3"},
    goodbye: {name: "To Goodbye", color: "var(--edge-soft)", width: 2, dash: "1 5"}
};
const studioName = node => {
    const {kind, label, count, variant, card} = node.data;
    const parts = [label, variant === "default" ? "default " + kind : kind];
    parts.push(...card.states.filter(state => state !== "default"));
    if (kind === "community") parts.push(studioCount(count, "agent", "agents"));
    if (card.routes !== undefined) {
        parts.push("routes to " + studioCount(card.routes, "community", "communities"));
    }
    if (card.entry) parts.push("entry agent");
    if (card.voice) parts.push("voice addition");
    if (card.text) parts.push("text addition");
    if (kind === "agent") parts.push(studioCount(card.tools, "tool", "tools"));
    if (node.selected) parts.push("selected");
    return parts.join(", ");
};
const studioAnchor = (type, position, id) => createElement(Handle, {
    key: type + id, type, position, id, isConnectable: false, className: "studio-anchor"
});
function StudioNode({id, data, selected}) {
    const {card, label} = data;
    const community = data.kind === "community";
    const chips = card.states.filter(state => community || state !== "default").map(state =>
        studioChip(studioStates[state][0], studioStates[state][1],
            community ? studioStates[state][2] : "", studioStates[state][2]));
    if (community) {
        if (card.routes !== undefined) chips.push(studioChip("agent", "handover",
            studioCount(card.routes, "community", "communities"), "Routing can choose"));
        if (data.collapsed) chips.push(studioChip("plain", null,
            studioCount(data.count, "agent", "agents")));
    } else {
        if (card.entry) chips.unshift(studioChip("agent", "flag", "", "Entry agent"));
        chips.push(
            studioChip(card.voice ? "voice" : "none", null, "V",
                card.voice ? "Voice addition" : "No voice addition"),
            studioChip(card.text ? "text" : "none", null, "T",
                card.text ? "Text addition" : "No text addition"));
        chips.push(studioChip(card.tools ? "tool" : "none", "bolt", String(card.tools),
            studioCount(card.tools, "tool", "tools")));
    }
    return createElement("div", {
        className: community ? "studio-group" : "studio-card",
        "data-variant": data.variant, "data-selected": !!selected, "data-dim": card.dim,
        "data-voice": community ? undefined : !!card.voice,
        "data-text": community ? undefined : !!card.text,
        "data-alert": card.states.includes("invalid") ? "invalid"
            : card.states.includes("unreachable") ? "unreachable" : undefined
    },
        createElement(Handle, {type: "target", position: Position.Top}),
        createElement("div", {className: "studio-title"},
            createElement("strong", {title: label}, label),
            community ? createElement("button", {
                type: "button", className: "studio-toggle nodrag",
                onClick: event => { event.stopPropagation(); data.onToggle(id); },
                "aria-label": (data.collapsed ? "Expand " : "Collapse ") + label,
                "aria-expanded": !data.collapsed
            }, studioIcon(data.collapsed ? "closed" : "open")) : null),
        createElement("div", {className: "studio-chips"}, ...chips),
        createElement(Handle, {type: "source", position: Position.Bottom}),
        studioAnchor("target", Position.Left, "left"),
        studioAnchor("target", Position.Bottom, "bottom"),
        studioAnchor("source", Position.Right, "right"),
        studioAnchor("source", Position.Top, "top"));
}
const studioNodeTypes = {studio: StudioNode};
const studioEdge = (edge, nodes) => {
    const line = studioLines[edge.data.kind];
    const source = nodes.get(edge.source), target = nodes.get(edge.target);
    const below = source && target ? target.position.y - source.position.y : 0;
    const right = source && target ? target.position.x - source.position.x : 0;
    const neighbour = edge.data.kind !== "handover" && right > 0 && right < 480;
    // Lines in one row pass below the cards between their ends.
    let handles = {};
    if (Math.abs(below) < 40) {
        handles = neighbour ? {sourceHandle: "right", targetHandle: "left"}
            : {targetHandle: "bottom"};
    } else if (edge.data.kind === "goodbye" && below < 0) {
        handles = {sourceHandle: "top", targetHandle: "bottom"};
    }
    return {
        ...edge, ...handles, label: line.label,
        ariaLabel: line.name + ": " + (source ? source.data.label : "") + " to " +
            (target ? target.data.label : ""),
        markerEnd: {type: "arrowclosed", color: line.color},
        style: {stroke: line.color, strokeWidth: line.width, strokeDasharray: line.dash,
            strokeLinecap: edge.data.kind === "goodbye" ? "round" : "butt"},
        labelStyle: {fill: "var(--fg-2)"}, labelBgStyle: {fill: "var(--canvas-bg)"}
    };
};
function StudioLegend() {
    const [open, setOpen] = useState(true);
    useEffect(() => {
        if (window.matchMedia("(max-width: 959px)").matches) setOpen(false);
    }, []);
    const row = (key, sample, text) => createElement("li", {key},
        createElement("span", {className: "studio-sample"}, sample), text);
    return createElement("details", {
        className: "studio-legend", open, onToggle: event => setOpen(event.currentTarget.open)
    },
        createElement("summary", null, "Legend"),
        createElement("ul", null,
            row("entry", studioChip("agent", "flag", ""), "Entry agent"),
            row("voice", studioChip("voice", null, "V"), "Voice addition"),
            row("text", studioChip("text", null, "T"), "Text addition"),
            row("tool", studioChip("tool", "bolt", "2"), "Tools"),
            row("default", studioChip("plain", "lock", ""), "Default, dashed line"),
            row("custom", createElement("span", {className: "studio-frame"}), "Custom, solid line"),
            row("unreachable", studioChip("warn", "warn", ""), "Unreachable"),
            row("invalid", studioChip("danger", "invalid", ""), "Invalid"),
            row("disabled", studioChip("plain", "disabled", ""), "Disabled"),
            ...Object.entries(studioLines).map(([key, line]) => row(key,
                createElement("svg", {width: 34, height: 8, "aria-hidden": true},
                    createElement("line", {x1: 2, x2: 32, y1: 4, y2: 4, stroke: line.color,
                        strokeWidth: line.width, strokeDasharray: line.dash,
                        strokeLinecap: key === "goodbye" ? "round" : "butt"})),
                line.name))));
}
function StudioView({
    nodes, edges, actor, lens, onLens, outlineOpen, onOutline, onLink, onPick
}) {
    const {resolvedColorMode} = useContext(ColorModeContext);
    const [localNodes, shownEdges, changed] = useCallerGraphView(nodes, edges, actor, "studio");
    // A change of the view draws no node or line again.
    const named = useMemo(() =>
        localNodes.map(node => ({...node, ariaLabel: studioName(node)})), [localNodes]);
    const lines = useMemo(() => {
        const byId = new Map(named.map(node => [node.id, node]));
        return shownEdges.map(edge => studioEdge(edge, byId));
    }, [named, shownEdges]);
    const [area, setArea] = useState(null);
    const [flow, setFlow] = useState(null);
    const outlineButton = useStudioOutline(outlineOpen, onOutline);
    const [known, moved] = useStudioMemory({actor, nodes, area, flow, onLens});
    const chosen = useStudioWays({nodes, localNodes, changed, area, flow, moved});
    const act = name => {
        if (!flow) return;
        chosen.current = null;
        const zoom = flow.getZoom(), level = studioLevel(zoom);
        const next = name === "full" ? 100 : studioZoom(level, name === "in" ? 10 : -10);
        // The label rounds, so only the exact zoom tells whether a reset changes anything.
        if (name === "full" ? zoom === 1 : name !== "fit" && next === level) return;
        moved.current = true;
        if (name === "fit") studioFit(area, flow);
        else flow.zoomTo(next / 100);
    };
    const pick = id => { if (onPick && callerNodeId.test(id || "")) onPick(id); };
    return createElement("div", {
        role: "region", "aria-label": "Community and agent canvas", className: "studio-canvas",
        "data-testid": "studio-canvas", "data-lens": lens, tabIndex: -1, ref: setArea,
        onFocus: event => studioUncover(event.target, flow),
        onKeyDown: event => {
            const action = studioKey(event);
            if (action) {
                event.preventDefault();
                act(action);
                return;
            }
            if (!["Enter", " "].includes(event.key) ||
                !event.target.classList.contains("react-flow__node")) return;
            event.preventDefault();
            pick(event.target.dataset.id);
        }
    }, createElement(StudioToolbar, {onAct: act, outlineOpen, onOutline, outlineButton}),
    createElement(ReactFlow, {
        nodes: named, edges: lines,
        onNodesChange: changed, nodeTypes: studioNodeTypes,
        onInit: setFlow, minZoom: 0.2, maxZoom: 2,
        // Only the editor's own moves come with an event.
        onMove: event => { if (event) { moved.current = true; chosen.current = null; } },
        onMoveEnd: (_event, {x, y, zoom}) => {
            if (moved.current) studioSaveView(actor, {x, y, zoom});
        },
        colorMode: resolvedColorMode === "dark" ? "dark" : "light",
        deleteKeyCode: null, multiSelectionKeyCode: null,
        elementsSelectable: false, edgesFocusable: false,
        // `studioUncover` does it, also for buttons and for the agents inside a community.
        autoPanOnNodeFocus: false,
        ariaLabelConfig: {
            "node.a11yDescription.default": "Press Enter or Space to open the settings.",
            "node.a11yDescription.keyboardDisabled": "Press Enter or Space to open the settings."
        },
        onNodeClick: (_event, node) => pick(node.id),
        onConnect: ({source, target}) => {
            if (onLink && callerNodeId.test(source) && callerNodeId.test(target) &&
                source !== target) onLink(source, target);
        }
    }, createElement(Background, {gap: 24, size: 1, color: "var(--grid-dot)"}),
       createElement(StudioMinimap, {
           flow, nodes: named, onMoved: () => { moved.current = true; }
       })),
       createElement(StudioLegend),
       createElement(StudioLensAnnouncer, {lens, nodes, actor, known}));
}
function CallerStudioCanvas(props) {
    return createElement(ReactFlowProvider, null, createElement(StudioView, props));
}
"""

MOVE_CODE = """
const studioSteps = {left: [-24, 0], up: [0, -24], down: [0, 24], right: [24, 0]};
function CallerStudioMove({item}) {
    const [said, setSaid] = useState({});
    const move = way => {
        const detail = {id: item, step: studioSteps[way]};
        window.dispatchEvent(new CustomEvent("studio-move", {detail}));
        // The space makes the same words a change, so a screen reader reads them again.
        setSaid(({text}) => {
            const next = detail.moved ? "Moved " + way + "." : "It is at the edge.";
            return {item, text: text === next ? next + "\\u00a0" : next};
        });
    };
    return createElement("div", {role: "group", "aria-label": "Move", className: "studio-move"},
        ...Object.keys(studioSteps).map(way => createElement("button", {
            key: way, type: "button", "aria-label": "Move " + way, title: "Move " + way,
            onClick: () => move(way)
        }, studioIcon(way))),
        createElement("span", {role: "status"}, said.item === item ? said.text : ""));
}
"""

INSPECTOR_CODE = """
const studioDrawerQuery = "(max-width: 959px)";
function CallerStudioInspector({open, selection, onClose, children}) {
    const panel = useRef(null), opener = useRef(null), before = useRef(false);
    const shown = !!open;
    useEffect(() => {
        const inspector = panel.current;
        const background = inspector.parentElement.querySelector(".studio-background");
        const drawer = window.matchMedia(studioDrawerQuery);
        const syncDrawer = () => {
            if (shown && drawer.matches) inspector.focus();
            background.inert = shown && drawer.matches;
        };
        const active = document.activeElement;
        const outside = active !== document.body && !inspector.contains(active);
        if (shown && outside) opener.current = active;
        syncDrawer();
        if (!shown && before.current && !outside) {
            const back = opener.current?.isConnected ? opener.current
                : background.querySelector(".studio-canvas");
            if (back) back.focus();
        }
        before.current = shown;
        drawer.addEventListener("change", syncDrawer);
        return () => {
            drawer.removeEventListener("change", syncDrawer);
            background.inert = false;
        };
    }, [shown, selection]);
    useEffect(() => {
        if (!shown) return;
        const close = event => {
            if (event.key !== "Escape" || event.defaultPrevented ||
                !window.matchMedia(studioDrawerQuery).matches ||
                event.target.closest("[role=dialog], [role=alertdialog]")) return;
            // Leaving a field sends its pending text before the panel closes.
            panel.current.focus();
            onClose();
        };
        document.addEventListener("keydown", close);
        return () => document.removeEventListener("keydown", close);
    }, [shown, onClose]);
    return createElement("aside", {
        ref: panel, tabIndex: -1, "aria-label": "Inspector", className: "studio-inspector",
        "data-open": shown
    }, children);
}
"""


def _tone(name: str, family: str) -> str:
    return (
        f".studio-chip[data-tone='{name}'] {{ background: {var(family + '-soft')};"
        f" color: {var(family + '-ink')}; border-color: {var(family + '-soft')}; }}\n"
    )


CANVAS_CSS = (
    f"""
.studio-canvas {{ position: relative; min-width: 0; min-height: 0; overflow: hidden;
  background: {var("canvas-bg")}; }}
.studio-group, .studio-card {{ box-sizing: border-box; width: 100%; height: 100%;
  overflow: hidden; color: {var("fg")}; border: 1px solid {var("node-line")}; }}
.studio-group {{ padding: {var("v-8")} 10px; border-radius: {var("r-14")};
  background: {var("grp-bg")}; }}
.studio-card {{ padding: 5px 8px; border-radius: {var("r-10")}; background: {var("node-bg")};
  box-shadow: {var("node-shadow")}; display: flex; flex-direction: column;
  justify-content: space-between; }}
.studio-group[data-variant="default"], .studio-card[data-variant="default"] {{
  background: {var("grp-def")}; border-style: dashed; box-shadow: none; }}
.studio-group[data-alert="unreachable"] {{ border: 2px dashed {var("warn")}; }}
.studio-group[data-alert="invalid"] {{ border: 2px dotted {var("danger")}; }}
.studio-card[data-dim="true"] {{ background: none; box-shadow: none; }}
.studio-group[data-dim="true"] {{ background: none; }}
[data-dim="true"] > .studio-chips > .studio-chip:not([data-tone="warn"], [data-tone="danger"]) {{
  background: none; color: {var("fg-muted")}; border-color: {var("node-line")}; }}
.studio-group[data-selected="true"], .studio-card[data-selected="true"] {{
  border-color: {var("voice")}; box-shadow: 0 0 0 2px {var("voice")}; }}
.studio-title {{ display: flex; align-items: center; gap: {var("v-6")} 6px; min-width: 0; }}
.studio-title strong {{ flex: 1; min-width: 0; overflow: hidden; line-height: 1.2;
  overflow-wrap: anywhere; font-size: {var("fs-12-5")}; font-weight: {var("fw-600")}; }}
.studio-card strong {{ display: -webkit-box; -webkit-box-orient: vertical;
  -webkit-line-clamp: 2; }}
.studio-group > .studio-title strong {{ white-space: nowrap; text-overflow: ellipsis;
  font-size: {var("fs-14")}; }}
.studio-toggle {{ display: grid; place-items: center; width: 24px; height: 24px; flex: none;
  padding: 0; border: 0; border-radius: {var("r-6")};
  background: none; color: {var("fg-2")}; cursor: pointer; }}
.studio-toggle:hover {{ background: {var("hover")}; }}
.studio-chips {{ display: flex; flex-wrap: wrap; align-items: center; gap: {var("v-4")} 4px; }}
.studio-group > .studio-chips {{ margin-top: {var("v-3")}; }}
.studio-chip {{ display: inline-flex; align-items: center; justify-content: center;
  gap: {var("v-3")} 3px;
  box-sizing: border-box; min-width: 18px; height: 18px; padding: 0 4px;
  border: 1px solid {var("node-line")}; border-radius: {var("r-5")}; color: {var("fg-2")};
  font-size: {var("fs-11")}; font-weight: {var("fw-600")}; line-height: 1; white-space: nowrap; }}
.studio-chip svg {{ flex: none; }}
.studio-chip[data-tone="none"] {{ border-style: dashed; color: {var("fg-muted")}; }}
.studio-canvas .react-flow__handle {{ width: 10px; height: 10px; opacity: 0; }}
.studio-canvas .react-flow__node:hover > .studio-group > .react-flow__handle:not(.studio-anchor),
.studio-canvas .react-flow__node:hover > .studio-card > .react-flow__handle:not(.studio-anchor),
.studio-canvas .react-flow__node:focus-visible .react-flow__handle:not(.studio-anchor),
.studio-canvas:has(.connectingfrom) .react-flow__handle:not(.studio-anchor) {{ opacity: 1; }}
.studio-canvas .studio-anchor {{ pointer-events: none; }}
.studio-canvas .react-flow__edge-text {{ font-size: {var("fs-11")}; }}
.studio-move {{ flex: none; display: flex; flex-wrap: wrap; align-items: center;
  gap: {var("v-4")} 4px; color: {var("fg-2")}; font-size: {var("fs-12-5")}; }}
.studio-legend {{ position: absolute; top: 12px; right: 12px; z-index: 5;
  max-width: min(480px, calc(100% - 24px)); overflow: auto;
  padding: {var("v-4")} 12px;
  border: 1px solid {var("line-strong")}; border-radius: {var("r-10")};
  background: {var("surface")}; color: {var("fg-2")}; font-size: {var("fs-11-5")}; }}
.studio-legend summary {{ cursor: pointer; min-height: 24px; line-height: 24px;
  font-weight: {var("fw-600")}; }}
.studio-legend ul {{ list-style: none; margin: 0 0 {var("v-4")}; padding: 0; display: flex;
  flex-wrap: wrap;
  gap: {var("v-4")} 14px; }}
.studio-legend li {{ display: flex; align-items: center; gap: {var("v-6")} 6px; }}
.studio-sample {{ display: inline-flex; flex: none; }}
.studio-frame {{ width: 22px; height: 14px; border: 1px solid {var("node-line")};
  border-radius: {var("r-5")}; }}
@media (forced-colors: active) {{
  .studio-group, .studio-card, .studio-chip {{ border-color: CanvasText; }}
  .studio-group[data-selected="true"], .studio-card[data-selected="true"] {{
    outline: 2px solid Highlight; }}
}}
"""
    + _tone("agent", "agent")
    + _tone("voice", "voice")
    + _tone("text", "text")
    + _tone("tool", "tool")
    + _tone("warn", "warn")
    + _tone("danger", "danger")
    + VIEW_CSS
)


class StudioCanvas(ConfigurationGraph):
    """The v2 canvas; it takes the paths of `studio_paths` instead of styled edges."""

    tag = "CallerStudioCanvas"
    lens: rx.Var[str]
    on_lens: rx.Var[Any]
    outline_open: rx.Var[bool]
    on_outline: rx.Var[Any]

    def add_imports(self) -> ImportDict:
        imports = super().add_imports()
        flow = next(name for name in imports if name.startswith("@xyflow/react@"))
        return imports | {
            flow: [
                *cast(list[ImportVar], imports[flow]),
                *(ImportVar(tag=tag) for tag in ("MiniMap", "ReactFlowProvider", "useStore")),
            ],
            "react": [*cast(list[ImportVar], imports["react"]), ImportVar(tag="useRef")],
        }

    def add_custom_code(self) -> list[str]:
        return [STUDIO_CODE + VIEW_CODE]


class StudioMove(rx.Component):
    """Moves the card of `item` on the canvas, for people who can't drag it."""

    tag = "CallerStudioMove"
    item: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag=symbol) for symbol in ("createElement", "useState")]}

    def add_custom_code(self) -> list[str]:
        return [MOVE_CODE]


class StudioInspector(rx.Component):
    """The settings panel; `on_close` runs for Esc in the drawer."""

    tag = "CallerStudioInspector"
    open: rx.Var[bool]
    selection: rx.Var[str]
    on_close: rx.EventHandler

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag=symbol) for symbol in ("createElement", "useEffect", "useRef")]
        }

    def add_custom_code(self) -> list[str]:
        return [INSPECTOR_CODE]

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {"on_close": lambda: []}
