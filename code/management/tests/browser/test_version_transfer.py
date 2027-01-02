"""Moving a version as a file, by keyboard, against the disposable host."""

import json

import pytest
from playwright.sync_api import Browser, expect

from tests.browser.test_draft_review import check_page, press
from tests.browser.test_drafts import review_host as review_host
from tests.browser.test_frame import signed_in
from tests.browser.test_theme import expect_theme

pytestmark = pytest.mark.browser


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_export_by_keyboard(browser: Browser, review_host, theme):
    context, page = signed_in(browser, review_host, target="/releases")
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        details = page.get_by_role("region", name="Revision details", exact=True)
        expect(details).to_contain_text("without callers, datasets, judges, recordings")
        export = details.get_by_role("button", name="Export", exact=True)
        with page.expect_download() as download:
            press(page, export)
        assert download.value.suggested_filename == "allegro-int-r1.json"
        file = json.loads(download.value.path().read_text(encoding="utf-8"))
        assert (file["environment"], file["revisionNumber"]) == ("INT", 1)
        expect(export).to_be_focused()
        check_page(page)
        page.set_viewport_size({"width": 320, "height": 800})
        expect(export).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
    finally:
        context.close()
