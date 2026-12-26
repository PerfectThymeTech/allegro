"""The Datasets page in a real browser: a linked dataset, sign-in and reading by keyboard."""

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
        yield host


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

        other.click()
        expect(details(page).get_by_role("heading", name=FIRST_LISTED)).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset=dataset-{2:032x}$"))

        # A link opened in a tab that shows another dataset wins over the earlier selection.
        page.goto(address + DATASET_ID)
        expect(details(page).get_by_role("heading", name=DATASET["name"])).to_be_visible()
        expect(page).to_have_url(re.compile(rf"/datasets/?\?dataset={DATASET_ID}$"))
    finally:
        context.close()
