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


STORAGE = """
const kept = {};
const window = {location: {origin: "https://console.example"}, localStorage: {
    getItem: key => kept[key] ?? null, setItem: (key, value) => { kept[key] = value; }
}};
"""


def read_after(value: str) -> object:
    return evaluate(
        "studioReadView('one')",
        f"{STORAGE}kept['caller-studio-view:' + window.location.origin"
        f" + ':one'] = {json.dumps(value)};",
    )


def test_only_complete_values_in_range_are_restored():
    place = {"x": -40.5, "y": 12, "zoom": 0.7}
    first = {"lens": "structure"}
    assert read_after(json.dumps({"lens": "voice", **place})) == {"lens": "voice", **place}
    for limit in (0.2, 2):
        assert read_after(json.dumps({"lens": "text", **place, "zoom": limit}))["zoom"] == limit
    for damaged in ("", "{", "null", "7", '"voice"', "[]", '{"lens": "loud"}'):
        assert read_after(damaged) == first, damaged
    for wrong in ({"zoom": 0.19}, {"zoom": 2.01}, {"zoom": "1"}, {"x": None}, {"y": "3"}):
        value = json.dumps({"lens": "voice", **place, **wrong})
        assert read_after(value) == {"lens": "voice"}, wrong


def test_each_user_has_an_own_record_and_a_change_keeps_the_rest():
    result = evaluate(
        "(studioSaveView('one', {lens: 'voice'}), studioSaveView('one', {x: 1, y: 2, zoom: 1}),"
        " studioSaveView('', {lens: 'text'}),"
        " [studioReadView('one'), studioReadView('two'), studioReadView(''), Object.keys(kept)])",
        STORAGE,
    )
    assert result == [
        {"lens": "voice", "x": 1, "y": 2, "zoom": 1},
        {"lens": "structure"},
        {"lens": "structure"},
        ["caller-studio-view:https://console.example:one"],
    ]


def test_refused_storage_behaves_like_a_first_visit():
    refused = (
        "const refuse = () => { throw new Error('refused'); };"
        "const window = {location: {origin: 'x'},"
        " localStorage: {getItem: refuse, setItem: refuse}};"
    )
    assert evaluate("(studioSaveView('one', {lens: 'voice'}), studioReadView('one'))", refused) == {
        "lens": "structure"
    }


def test_a_position_counts_only_while_it_shows_an_item():
    items = [
        {"id": "c-one", "position": {"x": 0, "y": 0}, "style": {"width": 200, "height": 300}},
        {
            "id": "a-one",
            "parentId": "c-one",
            "position": {"x": 20, "y": 250},
            "style": {"width": 160, "height": 40},
        },
    ]
    moved = {"c-one": {"x": 5000, "y": 0}}
    folded = {"c-one": {"collapsed": True}}
    cases = [
        ({"x": 0, "y": 0, "zoom": 1}, {}, True),
        ({"x": -250, "y": 0, "zoom": 1}, {}, False),
        ({"x": -250, "y": 0, "zoom": 2}, {}, True),
        ({"x": 0, "y": 0, "zoom": 1}, moved, False),
        ({"x": -4900, "y": 0, "zoom": 1}, moved, True),
        ({"x": 0, "y": -200, "zoom": 1}, {}, True),
        ({"x": 0, "y": -200, "zoom": 1}, folded, False),
    ]
    call = (
        f"{json.dumps(cases)}.map(([place, saved]) =>"
        f" studioShows(place, 800, 600, {json.dumps(items)}, saved))"
    )
    assert evaluate(call) == [shown for *_case, shown in cases]
