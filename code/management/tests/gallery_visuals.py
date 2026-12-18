"""Synthetic chart and activity examples for the fixture host only."""

import reflex as rx

from management_app.components import (
    KpiDelta,
    Share,
    WaterfallStep,
    card,
    card_grid,
    clip_waveform,
    confusion_matrix,
    heatmap,
    kpi_card,
    live_wave,
    percentage_bars,
    percentile_meters,
    sequence_bar,
    sparkline,
    stacked_area,
    typing_dots,
    waterfall,
)
from management_app.theme import var


def visuals_section() -> rx.Component:
    peaks = [((index * 17) % 23) / 22 for index in range(66)]
    voice = [
        9,
        7,
        5,
        4,
        4,
        8,
        15,
        23,
        31,
        45,
        49,
        43,
        36,
        42,
        52,
        57,
        63,
        56,
        44,
        36,
        31,
        26,
        18,
        12,
    ]
    text = [5, 4, 3, 3, 5, 6, 10, 14, 18, 23, 28, 26, 24, 27, 30, 35, 38, 33, 29, 22, 17, 14, 12, 8]
    return rx.el.section(
        rx.heading("Charts and audio visuals", as_="h2", id="visuals-title", size="4"),
        card_grid(
            kpi_card(
                "Conversations today",
                "1,284",
                "i-conv",
                delta=KpiDelta("up", "8%", "better", "vs. yesterday"),
                sparkline=sparkline([18, 26, 22, 40, 31, 57, 63], tone="voice", decorative=True),
            ),
            kpi_card(
                "Resolved by agents",
                "78%",
                "i-check",
                sparkline=sparkline(
                    [78, 78, 78, 78], tone="agent", summary="Resolution held steady at 78%"
                ),
            ),
            columns=2,
        ),
        stacked_area(
            [f"{hour:02}:00" for hour in range(24)],
            [("Voice", "voice", voice), ("Text", "text", text)],
            title="Voice and text",
            subtitle="Conversations per hour, today",
            summary="Hourly conversations by voice and text, peaking at 101 at 16:00",
        ),
        card(
            percentage_bars(
                [
                    Share("Billing", 46, "voice"),
                    Share("Technical support", 32, "agent"),
                    Share("General enquiries", 15, "text"),
                    Share("Advisor handover", 7, "warn", "Above budget"),
                ],
                name="Routing shares",
            ),
            title="Routing",
        ),
        card_grid(
            card(
                percentile_meters(
                    [("p50", 1.2), ("p95", 1.9), ("p99", 2.6)],
                    name="Latency percentiles",
                    target=2.0,
                    unit="s",
                ),
                title="Latency percentiles",
            ),
            card(
                waterfall(
                    [
                        WaterfallStep("Message received", 0, 0, "text"),
                        WaterfallStep("Delegated to agents", 0, 40, "agent"),
                        WaterfallStep("Billing Desk reasons", 40, 560, "agent"),
                        WaterfallStep("get_credit_note", 180, 290, "tool", nested=True),
                        WaterfallStep("Reply streamed", 600, 250, "text"),
                    ],
                    total_label="Message → reply shown",
                    elapsed=850,
                    unit="ms",
                ),
                title="Message trace",
            ),
            columns=2,
        ),
        card(
            sequence_bar(
                [
                    ("End of turn", 0.35, "voice"),
                    ("Agents", 0.84, "agent"),
                    ("Speech starts", 0.41, "voice"),
                ],
                total_label="Caller stops → first audio",
                unit="s",
            ),
            title="Voice trace",
        ),
        card(
            heatmap(
                ["Billing dispute", "Plan change", "Device repair"],
                [
                    ("Synthetic speech", "voice"),
                    ("Recorded calls", "voice"),
                    ("Simulated callers", "agent"),
                    ("Chats", "text"),
                ],
                [[34, 9, 4, 6], [17, 0, 8, 3], [0, 5, 2, 0]],
                name="Cases per scenario and source",
            ),
            title="Dataset coverage",
        ),
        card(
            confusion_matrix(
                ["Judge: pass", "Judge: fail"],
                ["People: pass", "People: fail"],
                [[27, 2], [1, 10]],
                name="Judge and people agreement",
            ),
            title="Judge agreement",
        ),
        card_grid(
            card(
                rx.el.div(
                    clip_waveform(peaks, "1:20"),
                    clip_waveform(peaks[:32], "3.1 s", tone="text", compact=True),
                    display="grid",
                    gap=var("sp-12"),
                ),
                title="Recorded clips",
            ),
            card(
                rx.el.div(
                    live_wave("Agent speaking"),
                    typing_dots("Agent typing"),
                    display="grid",
                    gap=var("sp-12"),
                ),
                title="Live activity",
            ),
            columns=2,
        ),
        aria_labelledby="visuals-title",
        display="grid",
        grid_template_columns="minmax(0, 1fr)",
        gap=var("sp-14"),
        margin_top=var("sp-14"),
    )
