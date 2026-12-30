"""Made-up evaluation items and in-memory containers for the module and the pages that use it."""

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from azure.core.exceptions import ResourceNotFoundError
from azure.cosmos.exceptions import CosmosBatchOperationError, CosmosHttpResponseError

from management_app.adapters.evaluation_run_store import (
    ANSWERS,
    CALLER_RUNS,
    DATASET_RUN,
    DATASET_RUNS,
    DRAFT_RUN,
    EARLIER_REVISION_RUN,
    FINISHED_REVISION_RUN,
    ITEM_MESSAGES,
    LAST_JOB,
    LAST_TRY,
    MESSAGES,
    OPEN_LONG_RUNS,
    OPEN_NUMBERS,
    OPEN_SINGLE_RUN,
    PASS_RATES,
    RECORDED_END,
    RESPONSE_TIMES,
    RESULTS,
    REVISION_RUN,
    RUN_RESULTS,
    RUNS,
    SINGLE_RUN,
    UNJUDGED,
    UNSETTLED,
    UNSETTLED_JOBS,
    UNSETTLED_TRIES,
)
from management_app.adapters.evaluation_store import (
    CLIPS,
    DAMAGED_CASES,
    ITEMS,
    KINDS_IN_USE,
    VERSIONS,
    scenarios_query,
)

JUDGE_ID = f"judge-{1:032x}"
DATASET_ID = f"dataset-{1:032x}"

CALLER: dict[str, Any] = {
    "name": "Made-up lost card",
    "summary": "Wants a lost card replaced",
    "channel": "voice",
    "instructions": "You lost your card. Ask for a new one.",
    "persona": {
        "languageAccent": "English, neutral",
        "background": "Quiet",
        "mood": "Neutral",
        "interruptions": "None",
    },
    "limits": {"minutes": 5, "turns": 20},
    "successCriteria": ["A replacement is ordered"],
    "judges": [JUDGE_ID],
}
DATASET: dict[str, Any] = {
    "name": "Made-up card questions",
    "source": "synthetic",
    "intendedUse": "quality_gate",
    "madeUp": True,
    "cases": [
        {
            "name": "Lost card",
            "scenario": "cards",
            "channel": "text",
            "turns": ["I lost my card.", "Yes, please replace it."],
            "expectedOutcome": "A replacement is ordered",
            "expectedAgent": "Cards",
        }
    ],
}
JUDGE: dict[str, Any] = {
    "type": "model",
    "name": "Task success",
    "scale": "pass_fail",
    "rubric": "Was the goal of the caller met?",
    "model": "made-up-model",
    "reads": ["transcript", "case"],
    "appliesTo": "both",
    "channels": "both",
    "gate": False,
    "gateThreshold": 90,
    "unsureToPeople": True,
}
HANDOVER_JUDGE: dict[str, Any] = {
    "type": "correct_handover",
    "name": "Correct handover",
    "scale": "pass_fail",
    "maxHandovers": 1,
    "reads": ["trace"],
    "appliesTo": "both",
    "channels": "both",
    "gate": False,
    "gateThreshold": 95,
    "unsureToPeople": False,
}
TOOL_USE_JUDGE: dict[str, Any] = {
    "type": "tool_use",
    "name": "Tool use",
    "scale": "pass_fail",
    "reads": ["trace", "case"],
    "appliesTo": "datasets",
    "channels": "text",
    "gate": False,
    "gateThreshold": 95,
    "unsureToPeople": False,
}
SPEECH_JUDGE: dict[str, Any] = {
    "type": "speech_tone",
    "name": "Speech and tone",
    "scale": "one_to_five",
    "rubric": "Is the voice clear and friendly?",
    "appliesTo": "callers",
    "channels": "voice",
    "gate": False,
}
TURN_TAKING_JUDGE: dict[str, Any] = {
    "type": "turn_taking",
    "name": "Turn-taking",
    "scale": "pass_fail",
    "reads": ["transcript"],
    "appliesTo": "callers",
    "channels": "voice",
    "answerMs": 2000,
    "stopMs": 500,
    "overlapMs": 300,
    "restartFails": True,
    "gate": False,
    "gateThreshold": 95,
    "unsureToPeople": False,
}


PRIVATE = "synthetic-private-storage-details"


@dataclass
class _Double:
    documents: dict[Any, dict[str, Any]] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    failing: bool = False
    hanging: bool = False

    async def _call(self, name: str) -> None:
        self.calls.append(name)
        await asyncio.sleep(3600 if self.hanging else 0)
        if self.failing:
            raise CosmosHttpResponseError(status_code=503, message=PRIVATE)


@dataclass
class ControlDouble(_Double):
    """`evaluation-control`: point reads, the five queries, and all-or-nothing batches."""

    sequence: int = 0

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> dict[str, Any]:
        assert partition_key == "default"
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        await self._call(f"read {item}")
        if item not in self.documents:
            raise CosmosHttpResponseError(status_code=404, message=PRIVATE)
        return json.loads(json.dumps(self.documents[item]))

    async def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ):
        assert partition_key == "default"
        await self._call("query")
        values = {str(entry["name"]): entry["value"] for entry in parameters}
        rows = [json.loads(json.dumps(document)) for document in self.documents.values()]
        items = [
            row
            for row in rows
            if row["recordType"] == "evaluation-item-v1" and row["archived"] is False
        ]
        if query == ITEMS:
            found: list[Any] = [row for row in items if row["kind"] == values["@kind"]]
        elif query == KINDS_IN_USE:
            found = [row["kind"] for row in items]
        elif query == CLIPS:
            versions = [row for row in rows if row["recordType"] == "evaluation-version-v1"]
            cases = [case for row in versions for case in row["content"].get("cases", [])]
            found = [case["clip"] for case in cases if "clip" in case]
        elif query == DAMAGED_CASES:
            found = [
                row["id"]
                for row in rows
                if row["recordType"] == "evaluation-version-v1"
                and row["id"].startswith("dataset-")
                and not (
                    type(row.get("cases")) is int
                    and isinstance(row["content"].get("cases"), list)
                    and len(row["content"]["cases"]) == row["cases"]
                )
            ]
        elif query == scenarios_query(len(values)):
            found = [
                {
                    "itemId": row["itemId"],
                    "version": row["version"],
                    "scenarios": [case["scenario"] for case in row["content"]["cases"]],
                }
                for row in rows
                if row["recordType"] == "evaluation-version-v1" and row["id"] in values.values()
            ]
        else:
            assert query == VERSIONS
            fields = ("version", "createdAt", "createdByName", "cases")
            found = [
                {name: row[name] for name in fields}
                for row in rows
                if row["recordType"] == "evaluation-version-v1" and row["itemId"] == values["@item"]
            ]
        for row in found:
            yield row

    async def execute_item_batch(
        self, *, batch_operations: list[Any], partition_key: str, retry_write: int
    ) -> list[dict[str, Any]]:
        assert partition_key == "default" and retry_write == 0
        await self._call("batch")
        candidate = dict(self.documents)
        for index, (action, arguments, *options) in enumerate(batch_operations):
            document = json.loads(json.dumps(arguments[-1]))
            assert document["organizationId"] == "default"
            known = candidate.get(document["id"])
            status = 200
            if action == "create" and known is not None:
                status = 409
            elif action == "replace" and known is None:
                status = 404
            elif action == "replace" and options[0]["if_match_etag"] != known["_etag"]:
                status = 412
            if status != 200:
                raise CosmosBatchOperationError(
                    error_index=index, status_code=status, headers={}, message=PRIVATE
                )
            self.sequence += 1
            candidate[document["id"]] = document | {"_etag": f'"made-up-{self.sequence}"'}
        self.documents = candidate
        return []


@dataclass
class BlobsDouble:
    """The `evaluation` container for clips: each blob is written once."""

    now: datetime = datetime(2026, 12, 24, 12, tzinfo=UTC)
    blobs: dict[str, SimpleNamespace] = field(default_factory=dict)
    failing: bool = False
    # The write succeeds, but its answer never arrives.
    losing: bool = False

    def _call(self, name: str | None = None) -> None:
        if self.failing:
            raise ConnectionError(PRIVATE)
        if name is not None and name not in self.blobs:
            error = ResourceNotFoundError(PRIVATE)
            error.error_code = "BlobNotFound"
            raise error

    def get_blob_client(self, name: str) -> SimpleNamespace:
        async def upload_blob(data, *, overwrite, metadata, content_settings):
            self._call()
            assert overwrite is False and name not in self.blobs
            self.blobs[name] = SimpleNamespace(
                name=name,
                data=data,
                size=len(data),
                metadata=metadata,
                creation_time=self.now,
            )
            if self.losing:
                raise ConnectionError(PRIVATE)

        async def get_blob_properties():
            self._call(name)
            return self.blobs[name]

        async def download_blob(*, offset, length):
            self._call(name)
            part = self.blobs[name].data[offset : offset + length]

            async def readall():
                return part

            return SimpleNamespace(readall=readall)

        async def delete_blob():
            self._call(name)
            del self.blobs[name]

        return SimpleNamespace(
            upload_blob=upload_blob,
            get_blob_properties=get_blob_properties,
            download_blob=download_blob,
            delete_blob=delete_blob,
        )

    async def list_blobs(self, *, name_starts_with: str):
        self._call()
        for name, blob in list(self.blobs.items()):
            if name.startswith(name_starts_with):
                yield blob


def _quality(run: dict[str, Any]) -> bool:
    return "quality" in run or run.get("purpose") == "quality"


def _marked(run: dict[str, Any]) -> bool:
    return "quality" in run or "purpose" in run


@dataclass
class RecordsDouble(_Double):
    """`evaluation-records`: runs share one bucket, and the answers of a run have their own."""

    sequence: int = 0

    def run(self, number: int) -> dict[str, Any]:
        return self.documents["runs", f"run-{number}"]

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> dict[str, Any]:
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        await self._call(f"read {item}")
        key = partition_key, item
        if key not in self.documents:
            raise CosmosHttpResponseError(status_code=404, message=PRIVATE)
        return json.loads(json.dumps(self.documents[key]))

    async def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ):
        await self._call("query")
        values = {str(entry["name"]): entry["value"] for entry in parameters}
        rows = [
            json.loads(json.dumps(document))
            for (bucket, _), document in self.documents.items()
            if bucket == partition_key
        ]
        runs = [row for row in rows if row["recordType"] == "evaluation-run-v1"]
        if query in {RUNS, DATASET_RUNS}:
            runs = [r for r in runs if "draft" not in r or r["startedBy"] == values["@reader"]]
            if query == DATASET_RUNS:
                runs = [row for row in runs if row["datasets"]]
            runs.sort(key=lambda row: row["number"], reverse=True)
            fields = [name.removeprefix("c.") for name in query.split() if name.startswith("c.")]
            fields = [name.rstrip(",") for name in fields[: fields.index("recordType")]]
            found: list[Any] = [
                {name: row[name] for name in fields} for row in runs[: values["@limit"]]
            ]
        elif query == OPEN_NUMBERS:
            found = sorted(row["number"] for row in runs if row["endedAt"] is None)
        elif query == UNSETTLED:
            found = sorted(row["number"] for row in runs if row["settled"] is False)
        elif query == UNJUDGED:
            found = sorted(
                row["number"]
                for row in runs
                if ("judges" in row or "callers" in row) and "judgedAt" not in row
            )
        elif query == CALLER_RUNS:
            own = [row["number"] for row in runs if "callers" in row and not _marked(row)]
            found = sorted(own, reverse=True)[:2]
        elif query == OPEN_LONG_RUNS:
            found = sorted(
                row["number"]
                for row in runs
                if row["endedAt"] is None and ("callers" in row or _quality(row))
            )
        elif query in {DRAFT_RUN, REVISION_RUN, FINISHED_REVISION_RUN}:
            found = sorted(
                row["number"]
                for row in runs
                if _quality(row)
                and (
                    "draft" in row and row["startedBy"] == values["@reader"]
                    if query == DRAFT_RUN
                    else row["revisionId"] == values["@revision"]
                )
                and (
                    query != FINISHED_REVISION_RUN
                    or (row["state"] == "finished" and "draft" not in row)
                )
            )[-1:]
        elif query == EARLIER_REVISION_RUN:
            found = sorted(
                row["number"]
                for row in runs
                if _quality(row)
                and row["state"] == "finished"
                and row["revisionId"] == values["@revision"]
                and "draft" not in row
                and row["number"] < values["@number"]
            )[-1:]
        elif query == DATASET_RUN:
            found = sorted(
                row["number"]
                for row in runs
                if _quality(row)
                and row["state"] == "finished"
                and values["@dataset"] in {dataset["id"] for dataset in row["datasets"]}
                and ("draft" not in row or row["startedBy"] == values["@reader"])
            )[-1:]
        elif query in {PASS_RATES, RESPONSE_TIMES}:
            figure = "passRate" if query == PASS_RATES else "responseMs"
            found = [
                row["figures"][figure]
                for row in sorted(runs, key=lambda row: row["number"], reverse=True)
                if _quality(row)
                and row["state"] == "finished"
                and row["number"] <= values["@number"]
                and ("draft" not in row or row["startedBy"] == values["@reader"])
                and row.get("figures", {}).get(figure) is not None
            ][:8]
        elif query in {SINGLE_RUN, OPEN_SINGLE_RUN}:
            wanted = [values.get(f"@{name}") for name in ("dataset", "version", "case")]
            found = [
                row["number"]
                for row in runs
                if row.get("purpose") == "single"
                and row["startedBy"] == values["@starter"]
                and (
                    row["endedAt"] is None
                    if query == OPEN_SINGLE_RUN
                    else [row["items"][0][name] for name in ("datasetId", "datasetVersion", "case")]
                    == wanted
                )
            ][-1:]
        elif query == LAST_TRY:
            tries = [
                row["number"]
                for row in rows
                if row["recordType"] == "evaluation-try-v1"
                and row["items"][0]["simulatedCaller"]["id"] == values["@caller"]
                and (
                    row["endedAt"] is None
                    or row["items"][0]["messages"] > 0
                    or "recording" in row["items"][0]
                )
            ]
            found = sorted(tries)[-1:]
        elif query == RECORDED_END:
            found = [
                row["endedAt"] for row in rows if row.get("recordings") == values["@recordings"]
            ]
        elif query == UNSETTLED_TRIES:
            found = sorted(
                row["number"]
                for row in rows
                if row["recordType"] == "evaluation-try-v1" and row["settled"] is False
            )
        elif query in {LAST_JOB, UNSETTLED_JOBS}:
            jobs = [row for row in rows if row["recordType"] == "evaluation-speech-v1"]
            if query == LAST_JOB:
                jobs = [row for row in jobs if row["dataset"]["id"] == values["@dataset"]][-1:]
            else:
                jobs = [row for row in jobs if row["settled"] is False]
            found = [row["number"] for row in jobs]
        elif query == MESSAGES:
            found = [
                row
                for row in rows
                if row["recordType"] == "evaluation-message-v1" and row["run"] == values["@run"]
            ]
        else:
            kind = {
                ANSWERS: "evaluation-answer-v1",
                RESULTS: "evaluation-result-v1",
                ITEM_MESSAGES: "evaluation-message-v1",
                RUN_RESULTS: "evaluation-result-v1",
            }[query]
            found = [
                row
                for row in rows
                if row["recordType"] == kind and row["item"] == values.get("@item", row["item"])
            ]
        for row in found:
            yield row

    async def execute_item_batch(
        self, *, batch_operations: list[Any], partition_key: str, retry_write: int
    ) -> list[dict[str, Any]]:
        assert retry_write == 0
        await self._call("batch")
        candidate = dict(self.documents)
        for index, (action, arguments, *options) in enumerate(batch_operations):
            document = json.loads(json.dumps(arguments[-1]))
            assert document["bucket"] == partition_key
            key = partition_key, document["id"]
            known = candidate.get(key)
            status = 200
            if action == "create" and known is not None:
                status = 409
            elif action == "replace" and known is None:
                status = 404
            elif action == "replace" and options[0]["if_match_etag"] != known["_etag"]:
                status = 412
            if status != 200:
                raise CosmosBatchOperationError(
                    error_index=index, status_code=status, headers={}, message=PRIVATE
                )
            self.sequence += 1
            candidate[key] = document | {"_etag": f'"made-up-{self.sequence}"'}
        self.documents = candidate
        return []


class AuditDouble(_Double):
    """`evaluation-audit`: records are only ever created."""

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> dict[str, Any]:
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        await self._call(f"read {item}")
        key = partition_key, item
        if key not in self.documents:
            raise CosmosHttpResponseError(status_code=404, message=PRIVATE)
        return json.loads(json.dumps(self.documents[key]))

    async def create_item(self, *, body: dict[str, Any], retry_write: int) -> dict[str, Any]:
        assert retry_write == 0
        await self._call(f"create {body['id']}")
        key = body["dayBucket"], body["id"]
        if key in self.documents:
            raise CosmosHttpResponseError(status_code=409, message=PRIVATE)
        self.documents[key] = json.loads(json.dumps(body))
        return body
