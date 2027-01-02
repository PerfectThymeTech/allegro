"""Moving a version as a file, by keyboard, against the disposable host."""

import json

import pytest
from playwright.sync_api import Browser, expect

from tests.browser.test_draft_review import check_page, press, publish
from tests.browser.test_drafts import review_host as review_host
from tests.browser.test_drafts import save
from tests.browser.test_frame import signed_in
from tests.browser.test_releases import rows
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


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_keyboard_journey_through_an_import(browser: Browser, review_host, theme):
    context, page = signed_in(browser, review_host, target="/channels")
    try:
        if theme == "dark":
            page.get_by_test_id("theme-toggle").click()
        expect_theme(page, theme)
        # A draft that the import replaces.
        save(page, 61 if theme == "light" else 62)
        page.goto(review_host["ui"] + "/releases", wait_until="networkidle")
        with page.expect_download() as download:
            press(page, page.get_by_role("button", name="Export", exact=True))
        exported = download.value.path().read_bytes()
        file = json.loads(exported)
        number = file["revisionNumber"]

        start = page.get_by_role("button", name="Import version", exact=True)
        card = page.get_by_role("region", name="Import version", exact=True)
        field = card.get_by_label("File of an exported version")
        result = page.locator("#import-version-result")
        use = card.get_by_role("button", name="Use as my draft", exact=True)

        def choose(content: bytes) -> None:
            with page.expect_file_chooser() as chooser:
                press(page, field)
            chooser.value.set_files(
                {"name": "version.json", "mimeType": "application/json", "buffer": content}
            )

        press(page, start)
        expect(field).to_be_focused()
        choose(exported)
        expect(result).to_contain_text("Nothing would change.")
        expect(result).to_be_focused()
        expect(use).to_have_count(0)
        press(page, card.get_by_role("button", name="Cancel", exact=True))
        expect(start).to_be_focused()
        expect(card).to_have_count(0)
        expect(rows(page).first).to_have_attribute("aria-pressed", "true")

        page.keyboard.press("Enter")
        choose(b"{}")
        expect(result).to_contain_text("This file is damaged or isn't an exported version.")
        expect(result).to_be_focused()
        check_page(page)

        # Changed by hand, with markup in a name.
        name = f"<b>{theme}</b> desk"
        file["configuration"]["agents"][0]["name"] = name
        file["releaseNote"] = [f"Synthetic {theme} note"]
        choose(json.dumps(file).encode())
        expect(result).to_contain_text(f"From INT, R{number}. 1 change compared with live.")
        expect(card).to_contain_text("This file was changed after the export.")
        expect(card).to_contain_text(name)
        expect(card).to_contain_text(f"Synthetic {theme} note")
        check_page(page)

        question = page.get_by_role("alertdialog", name="Replace your draft?")
        press(page, use)
        press(page, question.get_by_role("button", name="Cancel", exact=True))
        expect(question).to_have_count(0)
        expect(use).to_be_focused()
        page.keyboard.press("Enter")
        press(page, question.get_by_role("button", name="Replace draft", exact=True))
        status = page.locator("#draft-review-status")
        expect(status).to_have_text(f"INT, R{number} loaded into your draft. Live is unchanged.")
        expect(status).to_be_focused()
        expect(card).to_have_count(0)
        note = page.get_by_role("textbox", name="Release note")
        expect(note).to_have_value(f"Synthetic {theme} note")

        published = publish(page)
        details = page.get_by_role("region", name="Revision details", exact=True)
        expect(details).to_contain_text(f"From INT, R{number}")
        expect(rows(page).first).to_contain_text(f"R{published}")

        press(page, start)
        choose(json.dumps(file).encode())
        expect(result).to_contain_text("Nothing would change.")
        page.set_viewport_size({"width": 320, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth") <= 320
    finally:
        context.close()
