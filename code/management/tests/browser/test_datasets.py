"""The Datasets page in a real browser: a linked dataset, sign-in, reading and changing cases."""

import re
import ssl
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Browser, Page, expect

from tests.browser.test_frame import answer_identity_provider
from tests.browser.test_releases import DISPLAY, check_axe, tab_to
from tests.evaluation_double import DATASET, DATASET_ID

pytestmark = pytest.mark.browser

USER = "datasets-one"
FIRST_LISTED = "Made-up small talk"


@pytest.fixture(scope="module")
def datasets_host(editor_host_factory):
    from tests.conftest import configuration_graph_document

    with editor_host_factory(
        graph=configuration_graph_document(), identities=(USER,), mode="local", shell_v2=DISPLAY
    ) as host:
        trusted = ssl.create_default_context(cafile=host["certificate"])
        with httpx.Client(verify=trusted, trust_env=False) as api:
            api.get(host["management"] + "/_test/datasets").raise_for_status()
            yield host | {
                "colleague_saves": lambda: api.get(
                    host["management"] + "/_test/datasets/colleague"
                ).raise_for_status()
            }


def details(page: Page):
    return page.get_by_role("region", name="Dataset details", exact=True)


def test_a_tester_opens_a_linked_dataset_after_sign_in(browser: Browser, datasets_host):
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
        for action in ("New dataset", "Add case", "Remove case"):
            expect(page.get_by_role("button", name=action, exact=True)).to_have_count(0)

        other.click()
        expect(details(page).get_by_role("heading", name=FIRST_LISTED)).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset=dataset-{2:032x}$"))

        # A link opened in a tab that shows another dataset wins over the earlier selection.
        page.goto(address + DATASET_ID)
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset={DATASET_ID}$"))
    finally:
        context.close()


def test_an_editor_changes_the_cases_by_keyboard(browser: Browser, datasets_host):
    context = browser.new_context(ignore_https_errors=True, locale="en-US")
    try:
        answer_identity_provider(context, datasets_host, USER + ":editor")
        page = context.new_page()
        page.goto(datasets_host["ui"] + "/datasets?dataset=" + DATASET_ID)
        page.get_by_role("link", name="Sign in", exact=True).click()
        add = page.get_by_role("button", name="Add case", exact=True)
        expect(add).to_be_visible()
        tab_to(page, add)
        page.keyboard.press("Enter")
        dialog = page.get_by_role("dialog", name="Add a case", exact=True)
        name = dialog.get_by_role("textbox", name="Name", exact=True)
        turns = dialog.get_by_role("textbox", name="Caller turns", exact=True)
        typed = {
            name: "Lost phone",
            dialog.get_by_role("textbox", name="Scenario", exact=True): "cards",
            turns: "I lost my phone.\nIt had my card in it.",
            dialog.get_by_role(
                "textbox", name="Expected outcome", exact=True
            ): "The card is locked",
        }
        for control, text in typed.items():
            tab_to(page, control)
            page.keyboard.type(text)
        check_axe(page, "[role=dialog]")

        # Someone else is faster, so the first save is refused, and the text stays.
        datasets_host["colleague_saves"]()
        save = dialog.get_by_role("button", name="Save", exact=True)
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog.get_by_role("alert")).to_contain_text("someone else")
        for control, text in typed.items():
            expect(control).to_have_value(text)
        tab_to(page, save)
        page.keyboard.press("Enter")
        expect(dialog).to_have_count(0)
        expect(page.get_by_text("Version 3 is saved.")).to_be_visible()
        expect(add).to_be_focused()
        names = details(page).locator("summary strong")
        expect(names).to_have_text(["Lost card", "Colleague's case", "Lost phone"])

        tab_to(page, details(page).locator("summary").last)
        page.keyboard.press("Enter")
        remove = page.get_by_role("button", name="Remove case", exact=True)
        confirmation = page.get_by_role("alertdialog", name="Remove this case?", exact=True)
        tab_to(page, remove)
        page.keyboard.press("Enter")
        expect(confirmation).to_contain_text("Lost phone")
        page.keyboard.press("Escape")
        expect(confirmation).to_have_count(0)
        expect(remove).to_be_focused()
        page.keyboard.press("Enter")
        tab_to(page, confirmation.get_by_role("button", name="Remove", exact=True))
        page.keyboard.press("Enter")
        expect(page.get_by_text("Version 4 is saved.")).to_be_visible()
        expect(names).to_have_text(["Lost card", "Colleague's case"])
        expect(details(page).get_by_role("heading", name="Cases", exact=True)).to_be_focused()
    finally:
        context.close()
