"""Absolute times in the browser's or the chosen time zone, shared by Console views."""

from typing import Literal

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.preferences import PREFERENCE_CODE

TimeMode = Literal["minute", "second", "date", "recent", "zone", "stamp"]

_TIME_CODE = r"""
let callerFormat;
let callerFormatZone;
function callerTimeFormatter(choice) {
  if (callerFormatZone === choice) return callerFormat;
  const timeZone = callerZone(choice);
  callerFormatZone = choice;
  callerFormat = new Intl.DateTimeFormat("en-GB", {
    timeZone, calendar: "gregory", hourCycle: "h23",
    year: "numeric", month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit", second: "2-digit", timeZoneName: "short"
  });
  return callerFormat;
}

function callerInstant(value) {
  const match = /^(\d{4}-\d{2}-\d{2})T(.+)$/.exec(value);
  const clock = /^(?:[01]\d|2[0-3]):\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)$/;
  if (!match || !clock.test(match[2])) return null;
  const date = new Date(value);
  // Date normalizes e.g. 31 April into May. Check the source day before applying its offset.
  if (isNaN(date.getTime()) || new Date(match[1]).getUTCDate() !== Number(match[1].slice(-2))) {
    return null;
  }
  return date;
}

function callerFormatTime(date, mode, choice) {
  const format = callerTimeFormatter(choice);
  const parts = Object.fromEntries(format.formatToParts(date).map(p => [p.type, p.value]));
  const minute = `${parts.hour}:${parts.minute}`;
  if (mode === "minute") return minute;
  const second = `${minute}:${parts.second}`;
  if (mode === "second") return second;

  const zone = parts.timeZoneName ||
    new Intl.DateTimeFormat("en-GB", {
      timeZone: format.resolvedOptions().timeZone, timeZoneName: "shortOffset"
    })
      .formatToParts(date).find(p => p.type === "timeZoneName")?.value;
  const label = zone?.replace(/^GMT(?=[+-])/, "UTC") ?? "–";
  if (mode === "zone") return label;
  const today = Object.fromEntries(format.formatToParts(new Date()).map(p => [p.type, p.value]));
  if (mode === "recent" && ["year", "month", "day"].every(key => parts[key] === today[key])) {
    return minute;
  }
  const day = `${parts.day} ${parts.month}` + (parts.year === today.year ? "" : ` ${parts.year}`);
  return mode === "date" || mode === "recent" ? day : `${day}, ${second} ${label}`;
}

function CallerTime({instant, mode}) {
  const choice = useCallerPreference("timeZone");
  const date = choice && callerInstant(instant);
  if (!date) return "–";
  return createElement("time", {dateTime: instant}, callerFormatTime(date, mode, choice));
}
"""


class _Time(rx.Component):
    tag = "CallerTime"
    instant: rx.Var[str]
    mode: rx.Var[str]

    def add_imports(self) -> ImportDict:
        return {
            "react": [ImportVar(tag=name) for name in ("createElement", "useSyncExternalStore")]
        }

    def add_custom_code(self) -> list[str]:
        return [PREFERENCE_CODE, _TIME_CODE]


def time_display(
    instant: str | rx.Var[str] | None, *, mode: TimeMode | rx.Var[str] = "minute"
) -> rx.Component:
    """Render an offset-bearing ISO instant, or an en dash until a valid time is available."""
    return _Time.create(instant="" if instant is None else instant, mode=mode)
