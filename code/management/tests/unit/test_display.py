"""The component gallery belongs only to the browser-test host."""


def test_gallery_is_fixture_only(editor_test_app):
    from management_app.management_app import export_app

    assert export_app().router("/gallery") is None
    assert editor_test_app.app.router("/gallery") == "gallery"
    assert not editor_test_app.app.get_load_events("/gallery")
