"""Shared Console display primitives for page and component authors."""

from management_app.components.display import (
    KpiDelta,
    MeterSegment,
    card,
    card_grid,
    kpi_card,
    large_number,
    meter,
    page_container,
    page_header,
    section_label,
    separator,
)
from management_app.components.icons import IconName, fallback_icon, icon, icon_tile
from management_app.components.table import TableColumn, TableRow, data_table

__all__ = [
    "IconName",
    "KpiDelta",
    "MeterSegment",
    "TableColumn",
    "TableRow",
    "card",
    "card_grid",
    "data_table",
    "fallback_icon",
    "icon",
    "icon_tile",
    "kpi_card",
    "large_number",
    "meter",
    "page_container",
    "page_header",
    "section_label",
    "separator",
]
