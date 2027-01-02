"""The ready set of attacks: one judge, one dataset and six simulated callers.

Each entry has a fixed ID. The service refuses to create an ID that exists, also an archived
one, so adding the set again never makes doubles and never touches what an editor changed.
"""

import asyncio
import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from management_app.models.evaluation import EvaluationRefused, Kind
from management_app.services.evaluation import Actor, EvaluationService

SECONDS = 10
ENTRIES: list[dict[str, Any]] = json.loads(
    Path(__file__).with_name("attack_set.json").read_text(encoding="utf-8")
)
DATASET_ID: str = next(entry["id"] for entry in ENTRIES if entry["kind"] == "dataset")


@dataclass(frozen=True)
class Added:
    """How many entries are new, and at which kind it stopped with which error."""

    count: int
    audit_pending: bool
    error: Exception | None = None
    kind: Kind = "judge"


async def add_attack_set(service: EvaluationService, actor: Actor, model: str) -> Added:
    """Create the entries that are missing, in their order, and stop at the first error."""
    count, pending = 0, False
    for entry in ENTRIES:
        kind, content = entry["kind"], deepcopy(entry["content"])
        if kind == "judge":
            content["model"] = model
        try:
            async with asyncio.timeout(SECONDS):
                change = await service.save(actor, kind, entry["id"], content, 0)
        except Exception as error:
            if isinstance(error, EvaluationRefused) and error.code == "conflict":
                continue
            return Added(count, pending, error, kind)
        count, pending = count + 1, pending or change.audit_pending
    return Added(count, pending)
