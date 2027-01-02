"""Button and dialog of the Datasets page to import text cases from a file.

The browser sends a chosen file in pieces with its number, never its name. It catches its own
errors, so that no report of a browser error can hold a piece.
"""

from typing import Any, cast
from urllib.parse import quote

import reflex as rx
from reflex_base.event import passthrough_event_spec
from reflex_base.utils.imports import ImportDict, ImportVar

from management_app.components.controls import button
from management_app.components.states import inline_notice
from management_app.services.evaluation_import import MAX_BYTES, TEMPLATE
from management_app.state.datasets import DatasetsState
from management_app.state.datasets_import import PIECE_BYTES
from management_app.theme import var

_FILE_CODE = """
let callerImportNumber = 0;
function callerBase64(part) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.slice(reader.result.indexOf(",") + 1));
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(part);
    });
}
function CallerImportFile({controlId, accept, autoFocus, limit, pieceSize, disabled, ...on}) {
    const {onChosen, onPiece, onRefused} = on;
    const current = useRef(0);
    useEffect(() => () => { current.current = 0; }, []);
    async function send(file) {
        const number = current.current = ++callerImportNumber;
        if (file.size > limit) return onRefused(true);
        try {
            let position = 0, sent = 0;
            do {
                const part = file.slice(sent, sent + pieceSize);
                const piece = part.size ? await callerBase64(part) : "";
                // Another file was chosen, or the dialog is closed.
                if (current.current !== number) return;
                sent += pieceSize;
                onPiece(number, position++, sent >= file.size, piece);
            } while (sent < file.size);
        } catch (error) {
            if (current.current === number) onRefused(false);
        }
    }
    return createElement("input", {
        id: controlId, type: "file", accept, autoFocus, disabled,
        className: "allegro-control allegro-editor allegro-input",
        // Without a value, the same file counts as changed when it is chosen again.
        onClick(event) { event.currentTarget.value = ""; },
        onChange(event) {
            const file = event.currentTarget.files[0];
            if (!file) return;
            onChosen();
            send(file);
        }
    });
}
"""


class _ImportFile(rx.Component):
    tag = "CallerImportFile"
    control_id: rx.Var[str]
    accept: rx.Var[str]
    auto_focus: rx.Var[bool]
    limit: rx.Var[int]
    piece_size: rx.Var[int]
    disabled: rx.Var[bool]
    on_chosen: rx.Var[Any]
    on_piece: rx.EventHandler
    on_refused: rx.EventHandler

    @classmethod
    def get_event_triggers(cls) -> dict[str, Any]:
        return super().get_event_triggers() | {
            "on_piece": passthrough_event_spec(int, int, bool, str),
            "on_refused": passthrough_event_spec(bool),
        }

    def add_imports(self) -> ImportDict:
        return {"react": [ImportVar(tag=name) for name in ("createElement", "useEffect", "useRef")]}

    def add_custom_code(self) -> list[str]:
        return [_FILE_CODE]


def import_button() -> rx.Component:
    return cast(
        rx.Component,
        rx.cond(
            cast(Any, DatasetsState.can_create) & (DatasetsState.count > 0),
            button(
                "Import",
                on_click=cast(Any, DatasetsState.open_import),
                element_id="import-cases",
            ),
        ),
    )


def _labelled(label: str, control_id: str, control: rx.Component) -> rx.Component:
    return cast(
        rx.Component,
        rx.el.div(
            rx.el.div(rx.el.label(label, html_for=control_id), class_name="allegro-label-row"),
            control,
            class_name="allegro-field",
        ),
    )


def _findings(heading_id: str, heading: str, items: Any, render: Any) -> rx.Component:
    """A list with a heading that scrolls inside the dialog."""
    return cast(
        rx.Component,
        rx.cond(
            items.length() > 0,
            rx.el.div(
                rx.el.h3(
                    heading,
                    id=heading_id,
                    font_size=var("fs-13"),
                    font_weight=var("fw-700"),
                    margin="0",
                ),
                rx.el.div(
                    rx.el.ul(
                        rx.foreach(items, render),
                        margin="0",
                        padding_left="18px",
                        overflow_wrap="anywhere",
                    ),
                    role="region",
                    aria_labelledby=heading_id,
                    tab_index=0,
                    max_height="180px",
                    overflow_y="auto",
                ),
                display="grid",
                gap=f"{var('v-6')} {var('sp-6')}",
                font_size=var("fs-13"),
            ),
        ),
    )


def _result() -> rx.Component:
    return cast(
        rx.Component,
        rx.fragment(
            rx.el.div(
                rx.cond(
                    DatasetsState.import_checking,
                    "Checking the file…",
                    DatasetsState.import_status,
                ),
                role="status",
            ),
            rx.cond(
                DatasetsState.import_error != "",
                rx.el.div(
                    inline_notice("danger", cast(rx.Var[str], DatasetsState.import_error)),
                    rx.cond(
                        DatasetsState.import_retry,
                        rx.el.div(
                            button(
                                "Check again",
                                on_click=cast(Any, DatasetsState.check_import_again),
                            ),
                            margin_top=var("v-10"),
                        ),
                    ),
                    role="alert",
                ),
            ),
            _findings(
                "import-problems",
                "Problems",
                cast(Any, DatasetsState.import_problems),
                lambda problem: rx.el.li(rx.el.strong(problem["line"]), ": ", problem["text"]),
            ),
            _findings(
                "import-warnings",
                "Warnings",
                cast(Any, DatasetsState.import_warnings),
                rx.el.li,
            ),
        ),
    )


def import_dialog(notice: rx.Component, return_focus: Any) -> rx.Component:
    fixed = cast(Any, DatasetsState.saving) | DatasetsState.unclear
    result = cast(Any, DatasetsState.import_result)
    # The result on the screen when a file was chosen. The file's first piece ends that result.
    replaced = rx.client_state(-1)
    return cast(
        rx.Component,
        rx.dialog.root(
            rx.dialog.content(
                rx.dialog.title("Import cases"),
                rx.dialog.description(
                    "Use made-up text only, never data of real people. "
                    "Nothing is saved until you confirm."
                ),
                rx.el.div(
                    _labelled(
                        "Dataset",
                        "import-dataset",
                        rx.el.select(
                            rx.foreach(
                                DatasetsState.import_choices,
                                lambda row: rx.el.option(row["name"], value=row["id"]),
                            ),
                            id="import-dataset",
                            value=DatasetsState.import_dataset,
                            on_change=cast(Any, DatasetsState.choose_import_dataset),
                            disabled=fixed,
                            class_name="allegro-control allegro-select",
                            width="100%",
                        ),
                    ),
                    _labelled(
                        "File (JSON Lines, at most 200 cases and 1 MB)",
                        "import-file",
                        _ImportFile.create(
                            control_id="import-file",
                            accept=".jsonl",
                            limit=MAX_BYTES,
                            piece_size=PIECE_BYTES,
                            disabled=fixed,
                            on_chosen=replaced.set(result),
                            on_piece=DatasetsState.receive_import,
                            on_refused=DatasetsState.refuse_import_file,
                        ),
                    ),
                    rx.el.a(
                        "Download a template",
                        href="data:application/jsonl;charset=utf-8," + quote(TEMPLATE),
                        download="text-cases.jsonl",
                        justify_self="start",
                        color=var("fg"),
                        text_decoration="underline",
                        font_size=var("fs-13"),
                    ),
                    _result(),
                    notice,
                    rx.el.div(
                        button("Cancel", on_click=cast(Any, DatasetsState.close_dialog)),
                        button(
                            cast(Any, DatasetsState.import_label),
                            on_click=cast(Any, DatasetsState.save)(result),
                            variant="primary",
                            busy=cast(rx.Var[bool], DatasetsState.saving),
                            # After an unclear save, the server ignores a file that was just chosen.
                            disabled=(cast(Any, DatasetsState.import_ready) == 0)
                            | ((replaced.value == result) & ~cast(Any, DatasetsState.unclear)),
                        ),
                        display="flex",
                        justify_content="flex-end",
                        gap=f"{var('v-10')} {var('sp-10')}",
                    ),
                    display="grid",
                    grid_template_columns="minmax(0, 1fr)",
                    gap=f"{var('v-14')} {var('sp-14')}",
                    margin_top=var("v-14"),
                ),
                max_width="520px",
                # A stray click must not discard the checked file.
                on_interact_outside=rx.prevent_default,
                on_close_auto_focus=return_focus,
            ),
            open=DatasetsState.dialog == "import",
            on_open_change=DatasetsState.close_dialog,
        ),
    )
