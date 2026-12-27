"""Named Console tables for bounded, owner-supplied data."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, cast

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.display import Text
from management_app.theme import var

_GRID_CODE = """
function CallerTableGrid({children, ...props}) {
  const host = useRef(null);
  const announcement = useRef(null);
  const chosen = useRef(null);
  const rows = () => Array.from(host.current.querySelectorAll(
    ':scope > table > tbody > tr[aria-selected]'
  ));
  function entry(focused) {
    const items = rows();
    const target = items.includes(focused) ? focused :
      items.find(row => row.getAttribute('aria-selected') === 'true') ?? items[0];
    for (const row of items) row.tabIndex = row === target ? 0 : -1;
  }
  useEffect(() => {
    // Reflex can update the rows independently of this wrapper.
    const refresh = (changes = []) => {
      entry(document.activeElement);
      const marked = changes.filter(change => change.attributeName === 'aria-selected')
        .map(change => change.target);
      if (!marked.length) return;
      // Some readers announce aria-selected on Space but not Enter or click.
      const row = chosen.current;
      if (marked.includes(row) && row.getAttribute('aria-selected') === 'true') {
        announcement.current.textContent = `Row ${row.sectionRowIndex + 1} selected`;
        chosen.current = null;
      } else {
        announcement.current.textContent = '';
      }
    };
    const observer = new MutationObserver(refresh);
    observer.observe(host.current, {
      childList: true, subtree: true, attributeFilter: ['aria-selected']
    });
    refresh();
    return () => observer.disconnect();
  }, []);
  function choose(event) {
    const row = event.target.closest('tr[aria-selected]');
    if (!row) return;
    // Only the person's own choice is announced, even if the focus has moved on by then.
    if (chosen.current || row.getAttribute('aria-selected') !== 'true') {
      chosen.current = row;
      announcement.current.textContent = '';
    }
    row.focus();
  }
  function navigate(event) {
    const items = rows();
    const index = items.indexOf(event.target);
    if (index < 0 || event.altKey || event.ctrlKey || event.metaKey) return;
    let next;
    switch (event.key) {
      case 'ArrowUp': next = index - 1; break;
      case 'ArrowDown': next = index + 1; break;
      case 'Home': next = 0; break;
      case 'End': next = items.length - 1; break;
      case 'Enter':
      case ' ':
        event.preventDefault();
        if (!event.repeat) event.target.click();
        return;
      default: return;
    }
    event.preventDefault();
    items[next]?.focus();
  }
  return createElement('div', {
    ...props, ref: host,
    onKeyDown: navigate,
    onFocus: event => entry(event.target),
    onBlur: event => {
      announcement.current.textContent = '';
      entry(event.relatedTarget);
    },
    onClickCapture: choose
  }, children, createElement('span', {
    ref: announcement, 'aria-live': 'polite', 'aria-atomic': true,
    style: {position: 'absolute', clipPath: 'inset(50%)', width: 1, height: 1, overflow: 'hidden'}
  }));
}
"""


class _Grid(rx.Component):
    """Keep roving focus local; only the row's click handler contacts the owner."""

    tag = "CallerTableGrid"

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag=name) for name in ("createElement", "useEffect", "useRef")]}

    def add_custom_code(self) -> list[str]:
        return [_GRID_CODE]


_GRID_STYLE = {
    "& > tbody > tr[aria-selected]": {
        "cursor": "pointer",
        "&:hover": {"background": var("hover")},
        "&:focus-visible": {"outline_offset": "-2px"},
    },
    '& > tbody > tr[aria-selected="true"]': {
        "background": var("sel-bg"),
        "&:hover": {"background": var("sel-bg")},
        "& > td:first-child": {
            "position": "relative",
            "&::before": {
                "content": '""',
                "position": "absolute",
                "inset_block": "0",
                "inset_inline_start": "0",
                "width": "3px",
                "background": var("voice"),
                "@media (forced-colors: active)": {"border_inline_start": "3px solid Highlight"},
            },
        },
    },
}


@dataclass(frozen=True)
class TableColumn:
    """A column heading and the alignment shared by its cells."""

    heading: Text | rx.Component
    numeric: bool = False

    @property
    def alignment(self) -> dict[str, str]:
        if self.numeric:
            return {"text_align": "end", "font_variant_numeric": "tabular-nums"}
        return {"text_align": "start"}


@dataclass(frozen=True)
class TableRow:
    """A stable identity and one display value per column, in header order."""

    key: Text
    cells: Sequence[Text | int | float | rx.Var[int] | rx.Var[float] | rx.Component]


def _header(columns: Sequence[TableColumn]) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.thead(
            rx.el.tr(
                *(
                    rx.el.th(
                        column.heading,
                        scope="col",
                        style=column.alignment,
                        padding=f"{var('v-10')} 12px",
                        white_space="nowrap",
                        text_transform="uppercase",
                        font_size=var("fs-10-5"),
                        font_weight=var("fw-700"),
                        color=var("fg-subtle"),
                        border_bottom=f"1px solid {var('line')}",
                    )
                    for column in columns
                )
            )
        ),
    )


def _row(
    columns: Sequence[TableColumn],
    row: TableRow,
    selected: Text | None,
    on_select: Callable[[Text], Any] | None,
) -> rx.Component:
    if len(row.cells) != len(columns):
        raise ValueError("Expected one cell per table column")
    props: dict[str, Any] = {}
    if on_select is not None:
        props = {
            "role": "row",
            "aria_selected": selected is not None and row.key == selected,
            "tab_index": -1,
            "on_click": on_select(row.key),
        }
    return cast(
        rx.Component,
        rx.el.tr(
            *(
                rx.el.td(
                    cell,
                    style=column.alignment,
                    role="gridcell" if on_select is not None else None,
                )
                for column, cell in zip(columns, row.cells, strict=True)
            ),
            key=row.key,
            **props,
        ),
    )


def data_table[T](
    name: Text,
    columns: Sequence[TableColumn],
    rows: Sequence[TableRow] | rx.Var[list[T]],
    *,
    empty: Text,
    wrap: bool = False,
    render_row: Callable[[rx.Var[T]], TableRow] | None = None,
    selected: Text | None = None,
    on_select: Callable[[Text], Any] | None = None,
) -> rx.Component:
    """Render static rows or map a reactive list with render_row.

    Supply on_select for a grid. Owners provide unique keys, reflect the chosen
    key in selected and keep grid cells free of nested interactive controls.
    """
    if not columns:
        raise ValueError("A table needs at least one column")
    selectable = on_select is not None
    message = rx.el.tr(rx.el.td(empty, col_span=len(columns), white_space="nowrap"))
    if isinstance(rows, rx.Var):
        if render_row is None:
            raise ValueError("Reactive table rows require render_row")
        rendered = rx.foreach(
            rows, lambda item: _row(columns, render_row(item), selected, on_select)
        )
        body = rx.el.tbody(rx.cond(rows, rendered, message))
    else:
        keys = [row.key for row in rows if isinstance(row.key, str)]
        if len(set(keys)) != len(keys):
            raise ValueError("Table row keys must be unique")
        items = [_row(columns, row, selected, on_select) for row in rows]
        body = rx.el.tbody(*(items or [message]))
    table = rx.el.table(
        _header(columns),
        body,
        aria_label=name,
        role="grid" if selectable else None,
        width="100%",
        border_spacing="0",
        border_collapse="separate",
        background=var("surface"),
        color=var("fg"),
        white_space="normal" if wrap else "nowrap",
        overflow_wrap="normal",
        style={
            **(_GRID_STYLE if selectable else {}),
            "& > tbody > tr > td": {"padding": f"{var('v-9')} 12px"},
            "& > tbody > tr:not(:last-child) > td": {
                "border_bottom": f"1px solid {var('line-soft')}"
            },
        },
    )
    container = _Grid.create if selectable else rx.el.div
    return cast(
        rx.Component,
        container(
            table,
            min_width="0",
            overflow_x="auto",
            custom_attrs={"tabIndex": 0, "role": "region", "aria-label": f"{name} data"},
        ),
    )
