"""What the pages say about the idle timeout (feature 584)."""

from collections.abc import Callable

import pytest
import reflex as rx

from management_app.pages.channels import channels_content
from management_app.pages.settings import settings_content


@pytest.mark.parametrize(
    ("content", "allowed"),
    [
        (channels_content, "30 to 120 seconds. "),
        (settings_content, "Integer, 30 to 120. "),
    ],
)
def test_both_pages_say_that_a_silent_caller_is_asked_first(
    content: Callable[[], rx.Component], allowed: str
) -> None:
    page = str(content())
    assert (
        allowed + "A text conversation ends after this long without the caller writing. In a voice "
        "call, Allegro asks whether the caller is still there, and ends the call after the same "
        "time again." in page
    )
    assert "A conversation ends after this long" not in page
