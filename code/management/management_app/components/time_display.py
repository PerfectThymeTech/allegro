"""Absolute times in the browser's or the chosen time zone, shared by Console views."""

from typing import Any, Literal

import reflex as rx
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.preferences import PREFERENCE_CODE

TimeMode = Literal["minute", "second", "datetime", "date", "recent", "zone", "stamp"]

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
  if (mode === "datetime") return `${day}, ${minute}`;
  return mode === "date" || mode === "recent" ? day : `${day}, ${second} ${label}`;
}

function CallerTime({instant, mode}) {
  const choice = useCallerPreference("timeZone");
  const date = choice && callerInstant(instant);
  if (!date) return "–";
  return createElement("time", {dateTime: instant}, callerFormatTime(date, mode, choice));
}

function CallerMoment({instant, text}) {
  const at = instant ? text.indexOf("{time}") : -1;
  if (at < 0) return text;
  const time = createElement(CallerTime, {instant, mode: "minute"});
  return createElement(Fragment, null, text.slice(0, at), time, text.slice(at + 6));
}

function CallerZoneName() {
  const choice = useCallerPreference("timeZone");
  return choice ? callerZoneName(choice) : "–";
}
"""


class _Shared(rx.Component):
    def add_imports(self) -> ImportDict:
        return {
            "react": [
                ImportVar(tag=name)
                for name in ("createElement", "Fragment", "useSyncExternalStore")
            ]
        }

    def add_custom_code(self) -> list[str]:
        return [PREFERENCE_CODE, _TIME_CODE]


class _Time(_Shared):
    tag = "CallerTime"
    instant: rx.Var[str]
    mode: rx.Var[str]


class _Moment(_Shared):
    tag = "CallerMoment"
    instant: rx.Var[str]
    text: rx.Var[str]


class _ZoneName(_Shared):
    tag = "CallerZoneName"


def time_display(
    instant: str | rx.Var[str] | None, *, mode: TimeMode | rx.Var[str] = "minute"
) -> rx.Component:
    """Render an offset-bearing ISO instant, or an en dash until a valid time is available."""
    return _Time.create(instant="" if instant is None else instant, mode=mode)


def moment_text(moment: Any) -> rx.Component:
    """Render an `area_points.Moment`, whose text can have a clock time inside."""
    shown: Any = moment.to(dict) if isinstance(moment, rx.Var) else moment
    return _Moment.create(instant=shown["instant"], text=shown["text"])


def zone_name() -> rx.Component:
    """The place that names the zone of several times, such as Europe/Stockholm."""
    return _ZoneName.create()
