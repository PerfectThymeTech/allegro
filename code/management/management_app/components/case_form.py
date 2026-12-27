"""The fields of a test case, for each page whose state has the shared case form."""

from dataclasses import dataclass
from typing import Any, cast

import reflex as rx

from management_app.components.control_fields import field, text_input, textarea


def choices(labels: dict[str, str]) -> list[rx.Component]:
    return [rx.el.option(label, value=key) for key, label in labels.items()]


@dataclass(frozen=True)
class FormFields:
    """Fields of one form. The state class is a `CaseForm`; the prefix starts every element ID."""

    state: Any
    prefix: str

    def _value(self, name: str) -> dict[str, Any]:
        """What a text field shows; the edit ID keeps late answers from replacing newer typing."""
        form, edits = self.state.form, self.state.edits
        return {
            "value": rx.cond(form.contains(name), form[name], "").to(str),
            "edit_id": rx.cond(edits.contains(name), edits[name], 0).to(int),
            "on_change": self.state.fill_in(name),
            "read_only": self.state.unclear,
        }

    def problem(self, name: str) -> rx.Var[str]:
        problems = self.state.problems
        return cast(rx.Var[str], rx.cond(problems.contains(name), problems[name], "").to(str))

    def text(self, name: str, label: str, hint: str = "") -> rx.Component:
        control = text_input(**self._value(name))
        return field(f"{self.prefix}-{name}", label, control, hint=hint, error=self.problem(name))

    def paragraph(self, name: str, label: Any, hint: Any = "") -> rx.Component:
        control = textarea(mode="prose", **self._value(name))
        return field(f"{self.prefix}-{name}", label, control, hint=hint, error=self.problem(name))

    def select(
        self, name: str, label: str, *options: rx.Component, fixed: Any = ""
    ) -> rx.Component:
        """A list of options; `fixed` is the value that something else in the form decides."""
        form, control_id = self.state.form, f"{self.prefix}-{name}"
        return cast(
            rx.Component,
            rx.el.div(
                rx.el.div(
                    rx.el.label(label, html_for=control_id),
                    class_name="allegro-label-row",
                ),
                rx.el.select(
                    *options,
                    id=control_id,
                    value=rx.cond(
                        fixed != "", fixed, rx.cond(form.contains(name), form[name], "").to(str)
                    ),
                    on_change=self.state.fill_in(name),
                    disabled=self.state.unclear | (fixed != ""),
                    aria_invalid=self.problem(name) != "",
                    aria_describedby=f"{control_id}-problem",
                    class_name="allegro-control allegro-select",
                    width="100%",
                ),
                rx.el.span(
                    self.problem(name), id=f"{control_id}-problem", class_name="allegro-error"
                ),
                class_name="allegro-field",
            ),
        )

    def scenario(self) -> rx.Component:
        """A text field that suggests the known scenarios and also accepts a new one."""
        form, problem = self.state.form, self.problem("scenario")
        return cast(
            rx.Component,
            rx.el.div(
                rx.el.div(
                    rx.el.label("Scenario", html_for=f"{self.prefix}-scenario"),
                    class_name="allegro-label-row",
                ),
                # The browser keeps the text, so an answer never replaces newer typing.
                rx.el.input(
                    id=f"{self.prefix}-scenario",
                    list=f"{self.prefix}-scenarios",
                    default_value=rx.cond(form.contains("scenario"), form["scenario"], "").to(str),
                    on_change=self.state.fill_in("scenario"),
                    read_only=self.state.unclear,
                    auto_complete="off",
                    aria_invalid=problem != "",
                    aria_describedby=f"{self.prefix}-scenario-problem",
                    class_name="allegro-control allegro-editor allegro-input",
                ),
                rx.el.datalist(
                    rx.foreach(
                        self.state.scenario_suggestions, lambda name: rx.el.option(value=name)
                    ),
                    id=f"{self.prefix}-scenarios",
                ),
                rx.el.span(
                    problem, id=f"{self.prefix}-scenario-problem", class_name="allegro-error"
                ),
                class_name="allegro-field",
            ),
        )

    def agent(self) -> rx.Component:
        return self.select(
            "agent",
            "Expected agent",
            rx.el.option("Any agent", value=""),
            rx.foreach(self.state.agents, lambda agent: rx.el.option(agent, value=agent)),
        )
