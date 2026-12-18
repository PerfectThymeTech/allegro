"""Independent, in-memory synthetic smoke; never import the application or its stores."""

import hashlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from synthetic_protocol import (
    REF,
    Message,
    PayloadNotSent,
    Record,
    azure_budget,
    decoded,
    encoded,
    identity,
    private_host,
    private_request,
    require,
)

FIXTURE = Path(__file__).with_name("fixture.json")
type Transport = Callable[[str, Record, Callable[[], None]], Record]


def payloads() -> dict[str, Record]:
    fixture = decoded(FIXTURE.read_bytes())
    document = {"id": "1", "text": fixture["text"]}
    return {
        "model": {
            "model": "gpt-6-luna",
            "store": False,
            "stream": False,
            "max_completion_tokens": 64,
            "messages": [{"role": "user", "content": fixture["prompt"]}],
        },
        "detection": {
            "kind": "LanguageDetection",
            "parameters": {"loggingOptOut": True},
            "analysisInput": {"documents": [document]},
        },
        "pii": {
            "kind": "PiiEntityRecognition",
            "parameters": {"loggingOptOut": True},
            "analysisInput": {"documents": [{**document, "language": "en"}]},
        },
    }


def score(data: Record) -> dict[str, bool]:
    require(set(data) == {"model", "detection", "pii"})
    model = data["model"]
    require(model["model"] == "gpt-6-luna-2026-09-22" and len(model["choices"]) == 1)
    choice = model["choices"][0]
    require(choice["finish_reason"] == "stop" and choice["message"]["content"] == "OK")
    for kind in ("detection", "pii"):
        result = data[kind]["results"]
        require(result["errors"] == [] and len(result["documents"]) == 1)
        document = result["documents"][0]
        require(document["id"] == "1")
        if kind == "detection":
            require(document["detectedLanguage"]["iso6391Name"] == "en")
        else:
            entities = document.get("entities")
            require(isinstance(entities, list))
            matched = False
            for entity in entities:
                require(
                    isinstance(entity, dict)
                    and isinstance(entity.get("category"), str)
                    and entity["category"].strip()
                    and isinstance(entity.get("text"), str)
                    and entity["text"].strip()
                )
                if entity["category"] == "Email" and entity["text"] == "fixture@example.invalid":
                    matched = True
            require(matched)
    return {kind: True for kind in data}


@azure_budget()
def send(kind: str, payload: Record, before_send: Callable[[], None]) -> Record:
    require(kind in ("model", "detection", "pii") and payload == payloads()[kind])
    service = "MODEL" if kind == "model" else "LANGUAGE"
    ip = os.environ[service + "_PRIVATE_IP"]
    host = private_host(os.environ[service + "_ENDPOINT"], ip, service.lower())
    path = (
        "/openai/v1/chat/completions"
        if kind == "model"
        else "/language/:analyze-text?api-version=2024-11-01"
    )
    token = identity("https://cognitiveservices.azure.com")
    raw, _ = private_request(
        host,
        ip,
        "POST",
        path,
        {"Authorization": token, "Content-Type": "application/json"},
        encoded(payload),
        before_send,
    )
    return decoded(raw)


def smoke_limit(release: Record, limits: Record, schedule: Record) -> None:
    require(
        os.environ["MODEL_DEPLOYMENT"] == "gpt-6-luna"
        and os.environ["LANGUAGE"] == "en"
        and release["profile"] == "smoke"
        and release["model_version"] == "2026-09-22"
        and release["fixture_hash"] == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        and release["expected_counts"] == {"cases": 1, "checks": 3}
        and release["expected_calls"] == {"model": 1, "detection": 1, "pii": 1}
        and schedule["model_calls"] == 1
        and limits["concurrency"] == 1
    )
    maxima = limits["maxima"]
    bodies = payloads()
    # Conservative byte bound on the single ASCII prompt, including framing allowance.
    input_bound = len(encoded(bodies["model"])) + 64
    require(
        input_bound <= maxima["input_tokens"]
        and 64 <= maxima["output_tokens"]
        and input_bound + 64 <= min(maxima["context_tokens"], limits["k"])
        and all(limits[name] >= 1 for name in ("r", "p", "d"))
        and maxima["documents"] >= 1
        and maxima["document_chars"] >= len(bodies["pii"]["analysisInput"]["documents"][0]["text"])
        and all(len(encoded(payload)) <= maxima["request_bytes"] for payload in bodies.values())
    )


class Client:
    def __init__(
        self,
        message: Message,
        transport: Transport,
        now: Callable[[], float],
        deadline: float,
        *,
        cleanup: Message | None = None,
    ):
        self.message, self.transport, self.now, self.deadline = message, transport, now, deadline
        self.cleanup = cleanup if cleanup is not None else message

    def check(self) -> None:
        require(self.now() < self.deadline)

    def call(self, kind: str, payload: Record) -> Any:
        self.check()
        permission = self.message("reserve", {"kind": kind})
        operation = {"operation_id": permission["operation_id"]}
        require(
            REF.fullmatch(operation["operation_id"])
            and (kind != "model" or 1 <= permission["ordinal"] <= 500)
        )

        # The transport cannot write the payload until this callback returns.
        # From then until a complete reply, delivery is unknown.
        outcome: str | None = "unsent"

        def before_send() -> None:
            nonlocal outcome
            require(outcome == "unsent")
            self.check()
            require(self.message("check", operation) == {"ok": True})
            self.check()
            outcome = None

        settle = self.cleanup
        try:
            response = self.transport(kind, payload, before_send)
            require(outcome is None)
            outcome = "completed"
            self.check()
            settle = self.message
        except PayloadNotSent:
            outcome = "unsent"
            raise
        finally:
            if outcome is not None:
                require(settle("settle", {**operation, "outcome": outcome}) == {"ok": True})
        self.check()
        return response
