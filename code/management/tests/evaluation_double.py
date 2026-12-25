"""Made-up evaluation items for tests of the module and of the pages that use it."""

from typing import Any

JUDGE_ID = f"judge-{1:032x}"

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
    "gate": True,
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
