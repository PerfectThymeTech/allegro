"""Draws the node tree of `services/formatted_text.py`, for Test Lab and for stored transcripts."""

from typing import Any

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

FORMATTED_CODE = r"""
// Builds the allowlisted tree with createElement and textContent only. Links keep their URL only
// when it is https:, and images arrive as links, so nothing loads by itself. Anything unexpected
// gives null, and the plain text stays. Test Lab's engine brings this script too, and both can be
// in one module. Only a var may be declared twice there.
var allegroFormatted = tree => {
    const tags = new Set(["p", "h1", "h2", "h3", "ul", "ol", "li", "blockquote", "pre",
        "code", "table", "thead", "tbody", "tr", "th", "td", "strong", "em", "br", "hr",
        "a"]);
    const keys = {a: ["type", "href", "children"], br: ["type"], hr: ["type"]};
    // The page's CSS reset removes list markers, heading sizes and table borders.
    const cell = {border: "1px solid", padding: "0.25em 0.5em"};
    const styles = {ul: {listStyleType: "disc", paddingInlineStart: "1.5em"},
        ol: {listStyleType: "decimal", paddingInlineStart: "1.5em"},
        h1: {fontSize: "var(--fs-legacy-markdown-h1)", fontWeight: "var(--fw-700)"},
        h2: {fontSize: "var(--fs-legacy-markdown-h2)", fontWeight: "var(--fw-700)"},
        h3: {fontSize: "var(--fs-legacy-markdown-h3)", fontWeight: "var(--fw-700)"},
        th: {...cell, fontWeight: "var(--fw-700)"}, td: cell};
    let count = 0;
    const https = url => {
        if (typeof url !== "string") throw Error("invalid_format");
        try {
            const parsed = new URL(url);
            return parsed.protocol === "https:" ? parsed.href : null;
        } catch { return null; }
    };
    const text = value => {
        const span = document.createElement("span"); span.textContent = value; return span;
    };
    const build = (node, depth) => {
        if (++count > 2000 || depth > 12) throw Error("format_limit");
        if (typeof node === "string") return text(node);
        if (!node || typeof node !== "object" || Array.isArray(node) ||
            !tags.has(node.type)) throw Error("invalid_format");
        const expected = keys[node.type] || ["type", "children"];
        if (Object.keys(node).length !== expected.length ||
            expected.some(key => !(key in node))) throw Error("invalid_format");
        if (!("children" in node)) return document.createElement(node.type);
        if (!Array.isArray(node.children)) throw Error("invalid_format");
        const children = node.children.map(child => build(child, depth + 1));
        let element;
        if (node.type === "a") {
            const href = https(node.href);
            element = document.createElement(href ? "a" : "span");
            if (href) {
                element.href = href; element.target = "_blank";
                element.rel = "noopener noreferrer"; element.referrerPolicy = "no-referrer";
            }
        } else element = document.createElement(node.type);
        if (styles[node.type]) Object.assign(element.style, styles[node.type]);
        element.append(...children);
        return element;
    };
    try {
        if (!tree || typeof tree !== "object" || Array.isArray(tree) ||
            tree.type !== "root" || Object.keys(tree).length !== 2 ||
            !Array.isArray(tree.children)) return null;
        return tree.children.map(child => build(child, 1));
    } catch { return null; }
};
"""

MESSAGE_CODE = """
function AllegroMessageText({text, tree}) {
    const box = useRef(null);
    // The page reads a running conversation again and again. An equal tree isn't drawn again.
    const nodes = tree ? JSON.stringify(tree) : "";
    useLayoutEffect(() => {
        const children = nodes ? allegroFormatted(JSON.parse(nodes)) : null;
        box.current.style.whiteSpace = children ? "normal" : "pre-wrap";
        box.current.replaceChildren(...(children ?? [text]));
    }, [text, nodes]);
    return createElement("div", {ref: box, style: {overflowWrap: "anywhere", overflowX: "auto"}});
}
"""


class MessageText(rx.Component):
    """The text of a message, formatted when it has a tree."""

    tag = "AllegroMessageText"
    text: rx.Var[str]
    tree: rx.Var[dict[str, Any]]

    def add_imports(self) -> ImportDict:
        hooks = ("createElement", "useLayoutEffect", "useRef")
        return {"react": [ImportVar(tag=name) for name in hooks]}

    def add_custom_code(self) -> list[str]:
        return [FORMATTED_CODE, MESSAGE_CODE]
