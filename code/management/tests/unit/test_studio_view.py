"""The rules of the canvas toolbar, run in Node as the browser runs them."""

import json
import shutil
import subprocess

from management_app.components.studio_view import VIEW_CODE


def evaluate(expression: str, setup: str = "") -> object:
    node = shutil.which("node")
    assert node is not None, "prepared_node_required"
    result = subprocess.run(
        [node, "--input-type=module"],
        input=f"{setup}\n{VIEW_CODE}\nconsole.log(JSON.stringify({expression}));",
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_each_step_is_ten_points_and_stops_at_the_limits():
    steps = [(100, 10), (100, -10), (47, 10), (47, -10), (195, 10), (200, 10), (23, -10), (20, -10)]
    assert evaluate(f"{json.dumps(steps)}.map(([level, step]) => studioZoom(level, step))") == [
        *(110, 90, 57, 37),
        *(200, 200, 20, 20),
    ]


def test_only_the_plain_keys_outside_text_fields_do_something():
    def press(key: str, **more: object) -> dict:
        return {"key": key, **more}

    events = {
        "in": press("+", shiftKey=True),
        "out": press("-"),
        "full": press("0"),
        "fit": press("f"),
    }
    modifiers = ("ctrlKey", "altKey", "metaKey")
    ignored = [
        *(press(key) for key in ("=", "a", "Enter", "ArrowUp")),
        *(press(key, **{held: True}) for key in "+-0f" for held in modifiers),
        press("f", defaultPrevented=True),
        press("f", nativeEvent={"isComposing": True}),
        press("f", field=True),
    ]
    pressed = [*events.values(), press("F", shiftKey=True), *ignored]
    result = evaluate(
        f"{json.dumps(pressed)}.map(event => studioKey("
        "{...event, target: {closest: () => event.field ? {} : null}}))"
    )
    assert result == [*events, "fit", *[None] * len(ignored)]
