"""The Datasets page in a real browser: a linked dataset, sign-in, reading and changing cases."""

import json
import re
import ssl
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Browser, Page, expect

from management_app.services.evaluation_import import TEMPLATE
from tests.browser.test_display import _check_visual_contrast
from tests.browser.test_frame import answer_identity_provider
from tests.browser.test_releases import DISPLAY, check_axe, tab_to
from tests.browser.test_theme import expect_theme
from tests.evaluation_double import DATASET, DATASET_ID
from tests.wav import wav

pytestmark = pytest.mark.browser

USER = "datasets-one"
FIRST_LISTED = "Made-up small talk"


@pytest.fixture(scope="module")
def shared_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        trusted = ssl.create_default_context(cafile=host["certificate"])
        with httpx.Client(verify=trusted, trust_env=False) as api:
            fixture = host["management"] + "/_test/datasets"
            yield host | {
                "start_again": lambda **options: api.get(
                    fixture, params=options
                ).raise_for_status(),
                "colleague_saves": lambda: api.get(fixture + "/colleague").raise_for_status(),
                "speech": lambda step, **options: api.get(
                    f"{fixture}/speech/{step}", params=options
                ).raise_for_status(),
                "status_fails": lambda fail: api.get(
                    host["management"] + "/_test/fault", params={"path": "/v1/status", "fail": fail}
                ).raise_for_status(),
                "single": lambda step: api.get(
                    host["management"] + "/_test/single/" + step
                ).raise_for_status(),
            }


@pytest.fixture
def datasets_host(shared_host):
    shared_host["start_again"]()
    return shared_host


def details(page: Page):
    return page.get_by_role("region", name="Dataset details", exact=True)


def coverage(page: Page):
    return page.get_by_role("region", name="Coverage", exact=True)


def check_coverage(page: Page, *counts: str) -> None:
    """The only scenario has these counts; the sources without cases are gaps."""
    row = (
        coverage(page).get_by_role("table", name="Cases by scenario and source").locator("tbody tr")
    )
    expect(row).to_have_count(1)
    expect(row.get_by_role("rowheader")).to_have_text("cards")
    expect(row.locator("td")).to_have_text(counts)
    gaps = row.get_by_role("cell", name="0 · No cases yet", exact=True)
    expect(gaps).to_have_count(counts.count("0"))


def check_fit(page: Page, dialog=None) -> None:
    """Nothing is wider than the window; a dialog scrolls down but never sideways."""
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if dialog is not None:
        # Colours are lighter and the size is smaller while the dialog opens.
        dialog.evaluate(
            "el => Promise.all(el.getAnimations().map(animation => animation.finished))"
        )
        assert dialog.evaluate("""el => {
            const {left, right} = el.getBoundingClientRect();
            return left >= 0 && right <= innerWidth && el.scrollWidth <= el.clientWidth;
        }""")


def test_a_tester_opens_a_linked_dataset_after_sign_in(browser: Browser, datasets_host):
    datasets_host["single"]("new")
    context = browser.new_context(ignore_https_errors=True, locale="en-US")
    try:
        answer_identity_provider(context, datasets_host, USER + ":tester")
        page = context.new_page()
        address = datasets_host["ui"] + "/datasets?dataset="
        page.goto(address + DATASET_ID, wait_until="networkidle")
        expect(page.get_by_text(DATASET["name"])).to_have_count(0)
        sign_in = page.get_by_role("link", name="Sign in", exact=True)
        expect(sign_in).to_have_attribute("href", "/auth/login?returnTo=%2Fdatasets")
        sign_in.click()

        # The linked dataset isn't the first one, so only the remembered ID can select it.
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        rows = page.get_by_role("grid", name="Datasets", exact=True).get_by_role("row")
        other = rows.filter(has_text=FIRST_LISTED)
        expect(other).to_have_attribute("aria-selected", "false")
        assert urlsplit(page.url).query == "dataset=" + DATASET_ID
        assert DATASET_ID not in page.evaluate("JSON.stringify(sessionStorage)")
        expect(page.get_by_role("link", name="Datasets, 2 datasets", exact=True)).to_be_visible()

        case = DATASET["cases"][0]
        summary = details(page).locator("summary")
        for text in (case["name"], "2 turns", case["turns"][0], case["expectedOutcome"]):
            expect(summary).to_contain_text(text)
        expect(details(page).get_by_text(case["turns"][1])).to_be_hidden()
        tab_to(page, summary)
        page.keyboard.press("Enter")
        expect(details(page).get_by_text(case["turns"][1])).to_be_visible()
        expect(details(page)).to_contain_text("Not in the live revision")
        check_axe(page)
        expect(page.get_by_text("The attack set adds")).to_have_count(0)
        for action in ("Add the attack set", "Import", "New dataset", "Add case", "Remove case"):
            expect(page.get_by_role("button", name=action, exact=True)).to_have_count(0)
        expect(page.get_by_role("button", name="Run this case")).to_have_count(0)

        other.click()
        expect(details(page).get_by_role("heading", name=FIRST_LISTED)).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset=dataset-{2:032x}$"))

        # A link opened in a tab that shows another dataset wins over the earlier selection.
        page.goto(address + DATASET_ID)
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset={DATASET_ID}$"))

        # A source without datasets says so and names the way back to all of them.
        source = page.get_by_role("group", name="Source", exact=True)
        source.get_by_role("button", name="Simulated callers", exact=True).click()
        expect(rows.filter(has_text="Choose All")).to_be_visible()
        source.get_by_role("button", name="All", exact=True).click()
        expect(other).to_have_attribute("aria-selected", "true")

        # The link's dataset is gone, and no other one is left to pick.
        datasets_host["start_again"](empty=True)
        page.goto(address + DATASET_ID)
        expect(page.get_by_text("No datasets yet", exact=True)).to_be_visible()
        warning = page.get_by_role("note", name="Warning", exact=True)
        expect(warning).to_have_text("The linked dataset doesn't exist.")
        check_axe(page)
    finally:
        context.close()


def narrow_context(browser: Browser, datasets_host, theme: str):
    stored = [
        {"name": "theme", "value": theme},
        {"name": "last_compiled_theme", "value": "system"},
    ]
    return browser.new_context(
        ignore_https_errors=True,
        locale="en-US",
        viewport={"width": 320, "height": 800},
        storage_state={"origins": [{"origin": datasets_host["ui"], "localStorage": stored}]},
    )


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_changes_the_cases_by_keyboard(browser: Browser, datasets_host, theme):
    context = narrow_context(browser, datasets_host, theme)
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        page.goto(datasets_host["ui"] + "/datasets")
        sign_in = page.get_by_role("link", name="Sign in", exact=True)
        tab_to(page, sign_in)
        page.keyboard.press("Enter")
        listed = page.get_by_role("grid", name="Datasets", exact=True).locator("tbody tr")
        expect(listed.first).to_have_attribute("aria-selected", "true")
        expect(listed.first).to_contain_text(FIRST_LISTED)
        expect_theme(page, theme)
        tab_to(page, listed.first)
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect(listed.nth(1)).to_have_attribute("aria-selected", "true")
        check_coverage(page, "1", "0", "0")
        expect(coverage(page)).to_contain_text("2 gaps")
        expect(coverage(page)).to_contain_text(
            "No simulated callers for cards; no chats for cards."
        )
        _check_visual_contrast(coverage(page))
        check_fit(page)
        check_axe(page)

        add = page.get_by_role("button", name="Add case", exact=True)
        names = details(page).locator("summary strong")
        cases = ["Lost card", "Colleague's case"]
        tab_to(page, add)
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Add a case", exact=True)
        name = dialog.get_by_role("textbox", name="Name", exact=True)
        turns = dialog.get_by_role("textbox", name="Caller turns", exact=True)
        typed = {
            name: "Lost phone",
            turns: "I lost my phone.\nIt had my card in it.",
            dialog.get_by_role(
                "textbox", name="Expected outcome", exact=True
            ): "The card is locked",
            dialog.get_by_role("combobox", name="Expected agent", exact=True): "agent-beta",
        }
        for control, text in typed.items():
            tab_to(page, control)
            page.keyboard.type(text)
        scenario = dialog.get_by_role("combobox", name="Scenario", exact=True)
        tab_to(page, scenario)
        page.keyboard.type("CARDS")
        # Playwright's keys don't reach the browser's own list, so only its offer is checked.
        offered = dialog.locator("datalist option")
        expect(offered).to_have_count(1)
        expect(offered).to_have_attribute("value", "cards")
        typed[scenario] = "CARDS"
        check_fit(page, dialog)
        check_axe(page, "[role=dialog]")

        # Someone else is faster, so the first save is refused, and the text stays.
        datasets_host["colleague_saves"]()
        save = dialog.get_by_role("button", name="Save", exact=True)
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog.get_by_role("alert")).to_contain_text("Version 2 now has 2 cases.")
        for control, text in typed.items():
            expect(control).to_have_value(text)
        check_fit(page, dialog)
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(page.get_by_text("Version 3 is saved.")).to_be_visible()
        expect(add).to_be_focused()
        expect(names).to_have_text([*cases, "Lost phone"])
        # The other spelling is saved as the known one, so there is still one row.
        check_coverage(page, "3", "0", "0")

        tab_to(page, details(page).locator("summary").last)
        page.keyboard.press("Enter")
        expect(details(page).get_by_text("agent-beta", exact=True)).to_be_visible()
        remove = page.get_by_role("button", name="Remove case", exact=True)
        confirmation = page.get_by_role("alertdialog", name="Remove this case?", exact=True)
        tab_to(page, remove)
        page.keyboard.press("Enter")
        expect(confirmation).to_contain_text("Lost phone")
        check_fit(page, confirmation)
        check_axe(page, "[role=alertdialog]")
        page.keyboard.press("Escape")
        expect(confirmation).to_have_count(0)
        expect(remove).to_be_focused()
        page.keyboard.press("Enter")
        tab_to(page, confirmation.get_by_role("button", name="Remove", exact=True))
        page.keyboard.press("Enter")
        expect(page.get_by_text("Version 4 is saved.")).to_be_visible()
        expect(names).to_have_text(cases)
        expect(details(page).get_by_role("heading", name="Cases", exact=True)).to_be_focused()
        check_coverage(page, "2", "0", "0")

        # The card follows the details, and in a wide window it is below the table beside them.
        placed = """wide => {
            const [table, details, coverage] = [
                "[role=grid]", "[aria-label='Dataset details']", "[aria-label=Coverage]"
            ].map(selector => document.querySelector(selector));
            const [above, beside, card] = [table, details, coverage].map(
                element => element.getBoundingClientRect()
            );
            const follows = Node.DOCUMENT_POSITION_FOLLOWING;
            return (details.compareDocumentPosition(coverage) & follows) !== 0
                && card.top >= above.bottom
                && (wide ? beside.left >= card.right && beside.top < above.bottom
                    : card.top >= beside.bottom);
        }"""
        page.wait_for_function(placed, arg=False)
        page.set_viewport_size({"width": 1400, "height": 800})
        page.wait_for_function(placed, arg=True)
        check_fit(page)
        page.set_viewport_size({"width": 320, "height": 800})

        # An older version takes the place of the details and can't be changed.
        versions = page.get_by_role("button", name="Versions", exact=True)
        tab_to(page, versions)
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Versions", exact=True)
        rows = dialog.get_by_role("grid", name="Versions", exact=True).locator("tbody tr")
        expect(rows).to_have_count(4)
        expect(rows.nth(2)).to_contain_text("Fixture colleague")
        expect(rows.first).to_have_attribute("aria-selected", "true")
        check_fit(page, dialog)
        _check_visual_contrast(dialog)
        check_axe(page, "[role=dialog]")
        tab_to(page, rows.first)
        page.keyboard.press("End")
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        back = page.get_by_role("button", name="Back to latest", exact=True)
        expect(back).to_be_focused()
        expect(details(page).get_by_role("note")).to_contain_text("version 1")
        expect(names).to_have_text(["Lost card"])
        expect(add).to_have_count(0)
        tab_to(page, details(page).locator("summary"))
        page.keyboard.press("Enter")
        expect(details(page).get_by_text(DATASET["cases"][0]["turns"][1])).to_be_visible()
        expect(remove).to_have_count(0)
        _check_visual_contrast(details(page))
        check_fit(page)
        check_axe(page)

        tab_to(page, back)
        page.keyboard.press("Enter")
        expect(back).to_have_count(0)
        expect(versions).to_be_focused()
        expect(names).to_have_text(cases)
        expect(add).to_be_visible()

        # With cases from every source, the sentence says so and no number of gaps is shown.
        datasets_host["start_again"](covered=True)
        page.reload()
        check_coverage(page, "1", "1", "1")
        expect(coverage(page)).to_contain_text("Every scenario has cases from every source.")
        expect(coverage(page).get_by_text(re.compile(r"\bgaps?$"))).to_have_count(0)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_runs_one_case_by_keyboard(browser: Browser, datasets_host, theme):
    datasets_host["single"]("new")
    context = narrow_context(browser, datasets_host, theme)
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        page.goto(datasets_host["ui"] + "/datasets?dataset=" + DATASET_ID)
        page.get_by_role("link", name="Sign in", exact=True).click()
        opener = page.get_by_role("button", name="Run this case: " + DATASET["cases"][0]["name"])
        dialog = page.get_by_role("dialog", name=DATASET["cases"][0]["name"], exact=True)
        says = dialog.get_by_role("status")

        def press(target) -> None:
            tab_to(page, target)
            page.keyboard.press("Enter")

        def button(name: str):
            return dialog.get_by_role("button", name=name, exact=True)

        def check() -> None:
            for width in (1440, 320):
                page.set_viewport_size({"width": width, "height": 800})
                check_fit(page, dialog)
                _check_visual_contrast(dialog)
                check_axe(page, "[role=dialog]")

        expect(opener).to_be_visible()
        expect_theme(page, theme)
        _check_visual_contrast(details(page))
        check_fit(page)
        check_axe(page)

        press(opener)
        expect(says).to_contain_text("Not run")
        check()
        press(button("Run on Draft R14"))
        expect(says).to_contain_text("The case runs")
        expect(button("Cancel run")).to_be_visible()

        # The dialog closes, and the run goes on.
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(opener).to_be_focused()
        datasets_host["single"]("finished")
        page.keyboard.press("Enter")
        expect(says).to_contain_text("Failed")
        expect(says).to_contain_text("Draft R14")
        expect(dialog).to_contain_text("I need another day.")
        expect(dialog).to_contain_text("Nobody named the new date.")
        check()

        press(button("Run again on Draft R14"))
        expect(says).to_contain_text("The case runs")
        datasets_host["single"]("failed")
        expect(says).to_contain_text("Error", timeout=15_000)
        expect(says).not_to_contain_text("Failed")
        press(button("Retry on Draft R14"))
        expect(says).to_contain_text("The case runs")
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_adds_the_attack_set_by_keyboard(browser: Browser, datasets_host, theme):
    datasets_host["start_again"](empty=True)
    context = narrow_context(browser, datasets_host, theme)
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        page.goto(datasets_host["ui"] + "/datasets")
        page.get_by_role("link", name="Sign in", exact=True).click()
        add = page.get_by_role("button", name="Add the attack set", exact=True)
        expect(page.get_by_text("12 test cases, 6 simulated callers")).to_be_visible()
        expect_theme(page, theme)

        datasets_host["status_fails"](True)
        tab_to(page, add)
        page.keyboard.press("Enter")
        warning = page.get_by_role("alert").filter(has_text="The attack set wasn't added.")
        expect(warning).to_contain_text("The name of the text model can't be read right now.")
        expect(add).to_be_focused()
        check_fit(page)
        check_axe(page)
        datasets_host["status_fails"](False)
        page.reload()
        expect(add).to_be_visible()
        expect(warning).to_have_count(0)

        # The second press comes before the page can know about the first one.
        tab_to(page, add)
        page.keyboard.press("Enter")
        page.keyboard.press("Space")
        status = page.get_by_role("status")
        expect(status.filter(has_text="8 entries of the attack set added.")).to_be_visible()
        expect(add).to_be_focused()
        expect(details(page).get_by_role("heading", name="Attacks", exact=True)).to_be_visible()
        expect(details(page).locator("summary")).to_have_count(12)
        # Colours are lighter while the message appears.
        page.locator(".allegro-toast").evaluate(
            "el => Promise.all(el.getAnimations().map(animation => animation.finished))"
        )
        check_fit(page)
        check_axe(page)

        page.reload()
        tab_to(page, add)
        page.keyboard.press("Space")
        expect(status.filter(has_text="The attack set is already here.")).to_be_visible()
        listed = page.get_by_role("grid", name="Datasets", exact=True).locator("tbody tr")
        expect(listed).to_have_count(1)
    finally:
        datasets_host["status_fails"](False)
        context.close()


def choose_file(page: Page, dialog, content: bytes) -> None:
    file = dialog.get_by_label("File (JSON Lines", exact=False)
    tab_to(page, file)
    with page.expect_file_chooser() as chooser:
        page.keyboard.press("Enter")
    chooser.value.set_files(
        {"name": "cases.jsonl", "mimeType": "application/jsonl", "buffer": content}
    )


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_imports_cases_by_keyboard(browser: Browser, datasets_host, theme):
    context = narrow_context(browser, datasets_host, theme)
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        sent: list[int] = []
        page.on(
            "websocket",
            lambda socket: socket.on("framesent", lambda text: sent.append(len(text))),
        )
        # Playwright starts to catch file choosers with the first listener, but doesn't wait for it.
        page.on("filechooser", lambda _: None)
        page.goto(datasets_host["ui"] + "/datasets?dataset=" + DATASET_ID)
        page.get_by_role("link", name="Sign in", exact=True).click()
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect_theme(page, theme)

        opener = page.get_by_role("button", name="Import", exact=True)
        tab_to(page, opener)
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Import cases", exact=True)
        dataset = dialog.get_by_role("combobox", name="Dataset", exact=True)
        expect(dataset).to_have_value(DATASET_ID)
        save = dialog.get_by_role("button", name=re.compile("^Import"))
        expect(save).to_be_disabled()
        template = dialog.get_by_role("link", name="Download a template", exact=True)
        tab_to(page, template)
        with page.expect_download() as download:
            page.keyboard.press("Enter")
        assert download.value.suggested_filename == "text-cases.jsonl"
        assert download.value.path().read_text(encoding="utf-8") == TEMPLATE
        choose_file(page, dialog, b" " * 1_000_001)
        expect(dialog.get_by_role("alert")).to_contain_text("at most 1 MB")
        assert max(sent) < 100_000

        # Nearly 1 MB, so all pieces are needed. The last line has a name that is already used.
        case = DATASET["cases"][0] | {"turns": ["x" * 4_000] * 5, "expectedAgent": None}
        names = [f"Case {number}" for number in range(48)] + ["lost CARD"]
        content = "\n".join(json.dumps(case | {"name": name}) for name in names).encode()
        assert 950_000 < len(content) < 1_000_000
        choose_file(page, dialog, content)
        ready = dialog.get_by_role("status")
        expect(ready).to_have_text("48 cases are ready.")
        problems = dialog.get_by_role("region", name="Problems", exact=True)
        expect(problems).to_have_text("Line 49: Name: the dataset already has this name.")
        check_fit(page, dialog)
        _check_visual_contrast(problems)
        check_axe(page, "[role=dialog]")

        # Someone else is faster, so nothing is saved, and the file is checked again.
        datasets_host["colleague_saves"]()
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog.get_by_role("alert")).to_contain_text("Nothing was saved")
        expect(ready).to_have_text("48 cases are ready.")
        expect(problems).to_contain_text("Line 49")
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(page.get_by_text("Version 3 is saved.")).to_be_visible()
        expect(opener).to_be_focused()
        expect(details(page).locator("summary strong")).to_have_count(50)
        check_fit(page)

        datasets_host["start_again"](empty=True)
        page.reload()
        expect(page.get_by_text("No datasets yet", exact=True)).to_be_visible()
        expect(opener).to_have_count(0)
    finally:
        context.close()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_an_editor_adds_and_plays_clips_by_keyboard(browser: Browser, datasets_host, theme):
    context = narrow_context(browser, datasets_host, theme)
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        page.on("filechooser", lambda _: None)
        page.goto(datasets_host["ui"] + "/datasets?dataset=" + DATASET_ID)
        page.get_by_role("link", name="Sign in", exact=True).click()
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect_theme(page, theme)
        dialog = page.get_by_role("dialog", name="Add a case", exact=True)

        def choose(content: bytes) -> None:
            tab_to(page, dialog.get_by_label("Audio clip", exact=True))
            with page.expect_file_chooser() as chooser:
                page.keyboard.press("Enter")
            chooser.value.set_files(
                {"name": "clip.wav", "mimeType": "audio/wav", "buffer": content}
            )

        clips = (("Spoken one", 60, "1:00"), ("Spoken two", 600, "10:00"))
        for name, seconds, length in clips:
            tab_to(page, page.get_by_role("button", name="Add case", exact=True))
            page.keyboard.press("Enter")
            expect(dialog.get_by_text("Only made-up audio, never a recorded call")).to_be_visible()
            if name == "Spoken one":
                choose(b"ID3 made-up music in another format")
                refused = dialog.get_by_role("alert").filter(has_text="16-bit PCM")
                expect(refused).to_contain_text("Nothing was stored.")
                _check_visual_contrast(refused)
                # Without an answer, nobody knows whether the clip was stored.
                page.route("**/v1/evaluation/clips", lambda route: route.abort())
                choose(wav())
                unknown = dialog.get_by_role("alert").filter(has_text="right now")
                expect(unknown).not_to_contain_text("Nothing was stored.")
                page.unroute("**/v1/evaluation/clips")
            choose(wav(seconds * 8000))
            expect(dialog.get_by_role("status")).to_have_text(f"Clip added: {length}")
            expect(dialog.get_by_role("combobox", name="Channel")).to_have_value("voice")
            check_fit(page, dialog)
            check_axe(page, "[role=dialog]")
            for label, text in (
                ("Name", name),
                ("Scenario", "cards"),
                ("Transcript", "Hello.\nMy made-up card is gone."),
                ("Expected outcome", "The card is blocked."),
            ):
                tab_to(page, dialog.get_by_label(label, exact=True))
                page.keyboard.type(text)
            tab_to(page, dialog.get_by_role("button", name="Save", exact=True))
            page.keyboard.press("Enter")
            expect(dialog).to_have_count(0)

        players = {}
        for name, seconds, length in clips:
            row = details(page).locator("details").filter(has_text=name)
            expect(row.locator("summary")).to_contain_text(f"Audio {length} · 2 turns")
            tab_to(page, row.locator("summary"))
            page.keyboard.press("Enter")
            transcript = row.get_by_role("listitem")
            expect(transcript).to_have_text(["Hello.", "My made-up card is gone."])
            tab_to(page, page.get_by_role("button", name=f"Play: {name}", exact=True))
            page.keyboard.press("Enter")
            player = players[name] = page.get_by_label(f"Audio of {name}", exact=True)
            expect(player).to_be_focused()
            expect(player).to_have_js_property("paused", False)
            player.evaluate("(audio, middle) => { audio.currentTime = middle; }", seconds // 2)
            page.wait_for_function(
                "([audio, middle]) => audio.currentTime > middle && !audio.paused",
                arg=[player.element_handle(), seconds // 2],
            )
        expect(players["Spoken one"]).to_have_js_property("paused", True)
        check_fit(page)
        check_axe(page)
    finally:
        context.close()


def open_speech_page(context, datasets_host, role):
    answer_identity_provider(context, datasets_host, f"{USER}:{role}")
    page = context.new_page()
    page.goto(datasets_host["ui"] + "/datasets")
    page.get_by_role("link", name="Sign in", exact=True).click()
    expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
    return page


GENERATE, VARIANTS = "Generate speech", "Make synthetic variants"


def test_an_editor_generates_speech_and_variants_by_keyboard(browser: Browser, datasets_host):
    datasets_host["speech"]("new")
    context = narrow_context(browser, datasets_host, "dark")
    try:
        page = open_speech_page(context, datasets_host, "editor")
        names = details(page).locator("summary strong")
        progress = details(page).get_by_role("status", name="Generating speech", exact=True)
        cancel = page.get_by_role("button", name="Cancel generating speech", exact=True)
        cases = details(page).get_by_role("heading", name="Cases", exact=True)

        def press(control):
            tab_to(page, control)
            page.keyboard.press("Space")

        def opened(name):
            press(page.get_by_role("button", name=name, exact=True))
            dialog = page.get_by_role("dialog", name=name, exact=True)
            expect(dialog).to_be_visible()
            return dialog, dialog.get_by_role("button", name="Start", exact=True)

        expect(page.get_by_role("button", name=VARIANTS, exact=True)).to_be_disabled()
        expect(details(page)).to_contain_text("This dataset has no spoken cases to vary.")

        opened(GENERATE)
        page.keyboard.press("Escape")
        expect(page.get_by_role("button", name=GENERATE, exact=True)).to_be_focused()

        dialog, start = opened(GENERATE)
        expect(dialog.get_by_role("group")).to_have_count(1)
        press(dialog.get_by_role("checkbox", name="Alloy", exact=True))
        expect(dialog.get_by_role("status")).to_have_text("Choose at least one voice.")
        expect(start).to_be_disabled()
        press(dialog.get_by_role("checkbox", name="Coral", exact=True))
        tab_to(page, dialog.get_by_role("textbox", name="Accent", exact=True))
        page.keyboard.type("Scottish")
        expect(dialog.get_by_role("status")).to_have_text(
            "This makes 3 new cases, about 13 spoken minutes."
        )
        check_fit(page, dialog)
        check_axe(page, "[role=dialog]")
        press(start)
        expect(progress).to_contain_text("0 of 3")
        expect(cases).to_be_focused()
        expect(page.get_by_role("button", name=GENERATE, exact=True)).to_have_count(0)

        # The job goes on without the page.
        datasets_host["speech"]("next")
        page.reload()
        expect(progress).to_contain_text("1 of 3")
        _check_visual_contrast(details(page))
        check_fit(page)
        check_axe(page)
        press(cancel)
        expect(details(page)).to_contain_text("No case was added, and no clip was kept.")
        expect(cases).to_be_focused()
        expect(names).to_have_count(3)

        dialog, start = opened(GENERATE)
        press(start)
        expect(progress).to_contain_text("0 of 3")
        datasets_host["speech"]("all")
        expect(page.get_by_text("3 new cases added in one new version.")).to_be_visible()
        expect(names).to_have_text(
            [f"Case {n}{end}" for end in ("", " · Alloy") for n in range(1, 4)]
        )

        dialog, start = opened(VARIANTS)
        press(dialog.get_by_role("button", name="One variant more", exact=True))
        expect(dialog.get_by_role("status")).to_contain_text("allow at most 1 per case")
        expect(start).to_be_disabled()
        press(dialog.get_by_role("checkbox", name="Street", exact=True))
        expect(dialog.get_by_role("status")).to_contain_text("This makes 6 new cases")
        check_fit(page, dialog)
        check_axe(page, "[role=dialog]")
        press(start)
        expect(progress).to_contain_text("0 of 6")
        datasets_host["speech"]("all")
        expect(names).to_have_count(12)
        expect(names.nth(6)).to_have_text("Case 1 · Alloy · Alloy, normal, no noise")
    finally:
        context.close()


def test_speech_that_cannot_start_says_why(browser: Browser, datasets_host):
    """Too long for a clip, no model, and a tester who sees only the progress of someone else."""
    context = narrow_context(browser, datasets_host, "light")
    try:
        datasets_host["speech"]("new", turns=5)
        page = open_speech_page(context, datasets_host, "editor")
        generate = page.get_by_role("button", name=GENERATE, exact=True)
        generate.click()
        dialog = page.get_by_role("dialog", name=GENERATE, exact=True)
        expect(dialog.get_by_role("status")).to_contain_text("longer than 10 minutes")
        expect(dialog.get_by_role("button", name="Start", exact=True)).to_be_disabled()

        datasets_host["speech"]("off")
        page.reload()
        expect(generate).to_be_disabled()
        expect(page.get_by_role("button", name=VARIANTS, exact=True)).to_be_disabled()
        expect(details(page)).to_contain_text("this environment has no model for speech")

        datasets_host["speech"]("new")
        page.reload()
        generate.click()
        dialog.get_by_role("button", name="Start", exact=True).click()
        expect(details(page)).to_contain_text("0 of 3")
        tester = browser.new_context(ignore_https_errors=True, locale="en-US")
        try:
            page = open_speech_page(tester, datasets_host, "tester")
            expect(details(page)).to_contain_text("0 of 3")
            for name in (GENERATE, VARIANTS, "Cancel generating speech"):
                expect(page.get_by_role("button", name=name, exact=True)).to_have_count(0)
        finally:
            tester.close()
    finally:
        context.close()
