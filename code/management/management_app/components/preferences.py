"""Theme, time zone and density, which people choose in the v2 account menu.

The choices exist only in the browser: nothing here is a Reflex state value or event argument,
because Reflex sends those to the server. A script in the head reads them before the first paint
and sets `data-time-zone` and `data-density` on `<html>`, the only place that other code reads.
A missing attribute stands for the default. Reflex itself keeps and applies the theme.
"""

from typing import cast

import reflex as rx

_HEAD_SCRIPT = r"""
(() => {
  const root = document.documentElement;
  const entries = {theme: "theme", timeZone: "caller-time-zone", density: "caller-density"};
  const valid = {
    theme: value => ["light", "dark", "system"].includes(value),
    timeZone: value => Boolean(new Intl.DateTimeFormat("en-GB", {timeZone: value})),
    density: value => value === "compact"
  };
  // Reflex's theme code stops the whole page when the browser refuses storage, so an object in
  // memory takes its place until the reload, with the entries that can still be read.
  const replaceStorage = () => {
    const kept = new Map();
    try {
      for (const name of Object.keys(localStorage)) kept.set(name, localStorage.getItem(name));
    } catch {}
    Object.defineProperty(window, "localStorage", {configurable: true, value: {
      get length() { return kept.size; },
      key: index => [...kept.keys()][index] ?? null,
      getItem: name => kept.get(String(name)) ?? null,
      setItem: (name, value) => { kept.set(String(name), String(value)); },
      removeItem: name => { kept.delete(String(name)); },
      clear: () => kept.clear()
    }});
  };
  const save = (name, value) => {
    const write = () => value ? localStorage.setItem(name, value) : localStorage.removeItem(name);
    try { write(); } catch { replaceStorage(); write(); }
  };
  const read = name => {
    const value = localStorage.getItem(entries[name]);
    try { if (value && valid[name](value)) return value; } catch {}
    if (value !== null) save(entries[name], "");
    return "";
  };
  const apply = (name, value) => {
    if (value) root.dataset[name] = value; else delete root.dataset[name];
  };

  save("caller-storage-check", "1");
  save("caller-storage-check", "");
  apply("timeZone", read("timeZone"));
  apply("density", read("density"));
  if (["", "system"].includes(read("theme"))) {
    const theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    root.classList.remove("light", "dark");
    root.classList.add(theme);
    root.style.colorScheme = theme;
  }
  window.__callerChoose = (name, value) => {
    save(entries[name], value);
    if (name === "theme") return;
    apply(name, value);
    window.dispatchEvent(new Event("caller-preferences"));
  };
})();
"""

# "" until the page is hydrated, then the choice or "default".
PREFERENCE_CODE = r"""
function callerWatchPreferences(changed) {
  window.addEventListener("caller-preferences", changed);
  return () => window.removeEventListener("caller-preferences", changed);
}
function useCallerPreference(name) {
  return useSyncExternalStore(callerWatchPreferences,
    () => document.documentElement.dataset[name] || "default", () => "");
}
// Browsers still list some places by their former names.
const CALLER_ZONE_NAMES = {
  "America/Buenos_Aires": "America/Argentina/Buenos_Aires", "America/Godthab": "America/Nuuk",
  "Asia/Calcutta": "Asia/Kolkata", "Asia/Katmandu": "Asia/Kathmandu",
  "Asia/Rangoon": "Asia/Yangon", "Asia/Saigon": "Asia/Ho_Chi_Minh",
  "Atlantic/Faeroe": "Atlantic/Faroe", "Europe/Kiev": "Europe/Kyiv"
};
function callerZone(choice) {
  const zone = choice === "default" ? Intl.DateTimeFormat().resolvedOptions().timeZone : choice;
  return CALLER_ZONE_NAMES[zone] ?? zone;
}
function callerZoneName(choice) {
  return callerZone(choice).replaceAll("_", " ");
}
"""

ZONE_LIST_CODE = r"""
function CallerZoneList({chosen, onChoose, children}) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(null);
  const list = useRef(null);
  // Former names stay searchable.
  const [zones] = useState(() => {
    const listed = [...Intl.supportedValuesOf("timeZone"), callerZone("default"), chosen];
    const names = new Map([["UTC", "UTC"]]);
    for (const zone of listed) names.set(callerZone(zone), `${names.get(zone) ?? ""} ${zone}`);
    return [...names].map(([zone, former]) => ({
      zone, name: callerZoneName(zone),
      text: `${zone} ${former}`.replaceAll("_", " ").toLowerCase()
    })).sort((a, b) => (b.zone === "UTC") - (a.zone === "UTC") || a.name.localeCompare(b.name));
  });
  const text = query.trim().replaceAll("_", " ").toLowerCase();
  const found = zones.filter(item => item.text.includes(text));
  const selected = active ?? (text ? 0 : zones.findIndex(item => item.zone === chosen));
  useEffect(() => {
    list.current?.querySelector("[aria-selected=true]")?.scrollIntoView({block: "nearest"});
  }, [selected, text]);
  const keys = event => {
    if (event.nativeEvent.isComposing || !found.length) return;
    const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (step) setActive((selected + step + found.length) % found.length);
    else if (event.key === "Enter") onChoose(found[selected].zone);
    else return;
    event.preventDefault();
  };
  return createElement(Fragment, null,
    createElement("div", {className: "caller-palette-search"}, children,
      createElement("input", {
        type: "text", role: "combobox", value: query, onKeyDown: keys,
        onChange: event => { setQuery(event.target.value); setActive(null); },
        placeholder: "Search a city or region", "aria-label": "Search",
        "aria-expanded": found.length > 0, "aria-autocomplete": "list",
        "aria-controls": "caller-zones",
        "aria-activedescendant": found.length ? `caller-zone-${selected}` : undefined,
        autoComplete: "off", spellCheck: false
      })),
    createElement("p", {
      role: "status", className: "caller-palette-empty", style: {paddingBlock: "var(--v-10)"}
    }, found.length === 0 ? "No matching time zone"
      : `${found.length} time zone${found.length === 1 ? "" : "s"}`),
    createElement("div", {
      ref: list, id: "caller-zones", role: "listbox", tabIndex: -1, "aria-label": "Time zones",
      className: "caller-palette-results"
    }, found.map((item, index) => createElement("div", {
      key: item.zone, id: `caller-zone-${index}`, role: "option",
      "aria-selected": index === selected, className: "caller-palette-result",
      onMouseMove: () => setActive(index),
      // The search field keeps the focus.
      onMouseDown: event => event.preventDefault(),
      onClick: () => onChoose(item.zone)
    }, createElement("span", {className: "caller-palette-name"}, item.name)))));
}
"""


def preference_script() -> rx.Component:
    """The script for the head of the v2 pages; its text never contains a stored value."""
    return cast(rx.Component, rx.el.script(_HEAD_SCRIPT))
