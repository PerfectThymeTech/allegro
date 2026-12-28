"""What needs attention on the Overview: an ordered list of small functions, and their time limit.

Each function gets what its check has read and returns an item, or None when there is nothing to do.
One that raises counts as a failed check and never hides the others. To add an item, write its
function and add a `Rule` to `RULES`; a person sees it only if they may open its page.
"""

import asyncio
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any, Final, NamedTuple

LIMIT_SECONDS: Final = 2
IDLE_DAYS: Final = 3
NAMES_SHOWN: Final = 3
UNAVAILABLE: Final = "Checks unavailable"
LATE: Final = "late"
FAILED: Final = "failed"

Item = dict[str, str]


class Unreachable(NamedTuple):
    names: tuple[str, ...]
    where: str


def unreachable_communities(found: Unreachable) -> Item | None:
    count = len(found.names)
    if not count:
        return None
    names = ", ".join(found.names[:NAMES_SHOWN])
    if count > NAMES_SHOWN:
        names += f" and {count - NAMES_SHOWN} more"
    return {
        "title": f"{count} {'community' if count == 1 else 'communities'} can't be reached",
        "detail": f"{names} · {found.where}",
        "instant": "",
    }


def no_voice_call(status: Mapping[str, Any]) -> Item | None:
    """Count up to the time of the check, as Service health does; a failed call is a call."""
    if status["runtime"]["reachable"] is not True:
        raise ValueError("status_unavailable")
    called = status["status"]["voice"]["lastCallAt"]
    if not called:
        return {"title": "No voice call yet", "detail": "", "instant": ""}
    now = datetime.fromisoformat(status["runtime"]["checkedAt"])
    days = (now - datetime.fromisoformat(called)).days
    if days < IDLE_DAYS:
        return None
    return {"title": f"No voice call for {days} days", "detail": "Last call", "instant": called}


class FailedQuality(NamedTuple):
    """The number of the version and of the person's draft that fail the gate, or empty."""

    live: str = ""
    draft: str = ""


def failed_quality(found: FailedQuality) -> Item | None:
    """One line for both. What failed is decided by the Quality page's own reader."""
    if not found.live and not found.draft:
        return None
    if found.live and found.draft:
        title = "The live version and your draft fail the gate"
    else:
        title = f"{'The live version' if found.live else 'Your draft'} fails the gate"
    names = [found.live, found.draft and f"Draft {found.draft}"]
    return {"title": title, "detail": " · ".join(filter(None, names)), "instant": ""}


class Rule(NamedTuple):
    page: str  # The page that the button opens, and that the person must be allowed to open.
    title: str
    href: str
    action: str
    find: Callable[[Any], Item | None]


REACHABILITY: Final = "reachability"
VOICE: Final = "voice"
QUALITY: Final = "quality"
RULES: Final[dict[str, Rule]] = {
    REACHABILITY: Rule("studio", "Agent Studio", "/studio", "Fix", unreachable_communities),
    QUALITY: Rule("quality", "Quality", "/quality", "Open", failed_quality),
    VOICE: Rule("test", "Test Lab", "/test", "Test", no_voice_call),
}


class Check(NamedTuple):
    """Waiting until it has answered or has a problem. A late one keeps its earlier answer."""

    answered: bool = False
    item: Item | None = None
    problem: str = ""


# This host doesn't have what the rule is about, so it doesn't count at all.
OFF: Final = Check(problem="off")


class Card(NamedTuple):
    items: list[Item]
    loading: bool = False
    error: str = ""
    incomplete: bool = False


def checked(key: str, found: Any) -> Check:
    """The result of a check; None is a failed read. Nothing of an error is logged."""
    if found is None:
        return Check(problem=FAILED)
    try:
        item = RULES[key].find(found)
    except Exception:
        return Check(problem=FAILED)
    return Check(True, item and {"key": key, **item})


def card(pages: Iterable[str], checks: Mapping[str, Check]) -> Card:
    """What a person who may open these pages sees; the other checks don't count at all."""
    allowed = set(pages)
    mine = [checks.get(key, Check()) for key, rule in RULES.items() if rule.page in allowed]
    mine = [check for check in mine if check != OFF]
    if any(not check.answered and not check.problem for check in mine):
        return Card([], loading=True)
    if mine and not any(check.answered for check in mine):
        return Card([], error=UNAVAILABLE)
    return Card(
        [check.item for check in mine if check.item],
        incomplete=any(check.problem for check in mine),
    )


async def limit() -> None:
    """The time that a check has from its first request."""
    await asyncio.sleep(LIMIT_SECONDS)
