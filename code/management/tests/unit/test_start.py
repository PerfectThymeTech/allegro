"""The start script points the exported frontend at the address the deployment is reached on."""

import gzip
import json
from pathlib import Path

import pytest

from management_app import start
from management_app.page_registry import LEGACY, V2, Registry
from management_app.start import apply, rewrite, socket_origin

BAKED = "http://caller-api-origin.invalid"


def export(root: Path) -> Path:
    (root / "assets").mkdir(parents=True)
    script = root / "assets" / "env.js"
    text = f"var e={{PING:`{BAKED}/ping`,EVENT:`ws://caller-api-origin.invalid/_event`}};"
    script.write_text(text, encoding="utf-8")
    script.with_name("env.js.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    (root / "assets" / "other.js").write_text("var untouched=1;", encoding="utf-8")
    (root / "assets" / "logo.png").write_bytes(b"\x89PNG caller-api-origin.invalid")
    return script


def test_the_baked_http_and_socket_addresses_follow_the_start_value(tmp_path: Path) -> None:
    script = export(tmp_path)
    assert rewrite(tmp_path, BAKED, "https://app.example.net") == 1
    text = script.read_text(encoding="utf-8")
    assert "https://app.example.net/ping" in text and "wss://app.example.net/_event" in text
    assert "caller-api-origin.invalid" not in text
    assert gzip.decompress(script.with_name("env.js.gz").read_bytes()).decode() == text
    assert (tmp_path / "assets" / "other.js").read_text() == "var untouched=1;"
    assert b"caller-api-origin.invalid" in (tmp_path / "assets" / "logo.png").read_bytes()


def test_a_port_and_a_plain_http_address_are_kept(tmp_path: Path) -> None:
    script = export(tmp_path)
    rewrite(tmp_path, BAKED, "http://127.0.0.1:3999")
    assert "ws://127.0.0.1:3999/_event" in script.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "target",
    [
        "https://x.example.net/<script>",
        "javascript:alert(1)",
        "https://x.example.net/",
        "https://x.example.net/path",
        "ftp://x.example.net",
        "https://user@x.example.net",
        "https://x.example.net`;alert(1);`",
        "",
    ],
)
def test_only_a_plain_origin_is_accepted(tmp_path: Path, target: str) -> None:
    script = export(tmp_path)
    before = script.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="invalid_frontend_origin"):
        rewrite(tmp_path, BAKED, target)
    assert script.read_text(encoding="utf-8") == before


def test_apply_changes_nothing_without_a_start_value_or_when_it_equals_the_baked_one(
    tmp_path: Path,
) -> None:
    script = export(tmp_path)
    baked = tmp_path / "baked-api-url"
    baked.write_text(BAKED, encoding="utf-8")
    before = script.read_text(encoding="utf-8")
    assert apply(tmp_path, baked, target="") == 0
    assert apply(tmp_path, baked, target=BAKED) == 0
    assert script.read_text(encoding="utf-8") == before
    assert apply(tmp_path, baked, target="https://app.example.net") == 1


def test_the_environment_supplies_the_start_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = export(tmp_path)
    baked = tmp_path / "baked-api-url"
    baked.write_text(BAKED, encoding="utf-8")
    monkeypatch.delenv("API_URL", raising=False)
    monkeypatch.setenv("CALLER_PUBLIC_ORIGIN", "https://public.example.net")
    assert apply(tmp_path, baked) == 1
    assert "wss://public.example.net/_event" in script.read_text(encoding="utf-8")


def test_an_api_url_equal_to_the_baked_placeholder_falls_back_to_the_public_origin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = export(tmp_path)
    baked = tmp_path / "baked-api-url"
    baked.write_text(BAKED, encoding="utf-8")
    # The image sets API_URL to the placeholder it was built with.
    monkeypatch.setenv("API_URL", BAKED)
    monkeypatch.setenv("CALLER_PUBLIC_ORIGIN", "https://public.example.net")
    assert apply(tmp_path, baked) == 1
    text = script.read_text(encoding="utf-8")
    assert "wss://public.example.net/_event" in text and "caller-api-origin.invalid" not in text


def test_socket_origin_maps_the_scheme() -> None:
    assert socket_origin("https://a.example.net") == "wss://a.example.net"
    assert socket_origin("http://a.example.net") == "ws://a.example.net"


def test_container_mount_is_bound_to_the_prepared_tree(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CALLER_FRONTEND_EXPORT", "v2")
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", "/app/frontends/v2")
    monkeypatch.setenv(start.PREPARED, "ignored")
    monkeypatch.setattr(start, "WEB", tmp_path)
    compiled(tmp_path, LEGACY)
    selected = []
    monkeypatch.setattr(start, "prepare_frontend", lambda registry, **_: selected.append(registry))
    monkeypatch.setattr(start, "apply", lambda: 0)
    monkeypatch.setattr(start.os, "execv", lambda *_: None)
    start.main()
    assert selected == [LEGACY]
    assert "CALLER_FRONTEND_EXPORT" not in start.os.environ
    assert start.os.environ["REFLEX_WEB_WORKDIR"] == str(start.WEB)
    start.require_frontend(LEGACY)


def compiled(root: Path, registry: Registry) -> Path:
    client = root / "build/client"
    script = export(client)
    (client / "index.html").write_text("v2" if registry.v2 else "legacy")
    routes = [
        "index",
        "login",
        "404",
        "communities",
        "test",
        "status",
        "settings",
        "configuration",
        "configuration/test",
        "configuration/communities/[community_id]",
    ]
    if registry.v2:
        routes.extend(
            (
                "studio",
                "channels",
                "quality",
                "callers",
                "datasets",
                "judges",
                "conversations",
                "releases",
            )
        )
    (root / "routes.json").write_text(json.dumps(routes))
    (root / "reflex.json").write_text("{}")
    return script


@pytest.mark.parametrize("registry", [LEGACY, V2])
def test_package_checks_generated_routes(tmp_path: Path, registry: Registry) -> None:
    compiled(tmp_path, V2 if registry == LEGACY else LEGACY)
    with pytest.raises(ValueError, match="frontend_routes_invalid"):
        start.package_frontend(registry, tmp_path, tmp_path / "exports")


def test_switch_replaces_entire_web_tree_before_origin_rewrite(tmp_path: Path) -> None:
    exports = tmp_path / "exports"
    active = tmp_path / "active"
    for registry, name in ((V2, "v2"), (LEGACY, "legacy")):
        source = tmp_path / name
        script = compiled(source, registry)
        script.with_name(f"{name}.js").write_text(name)
        start.package_frontend(registry, source, exports)
        start.prepare_frontend(registry, exports, active)
        client = active / "build/client"
        assert (client / "index.html").read_text() == name
        assert (active / "routes.json").read_bytes() == (source / "routes.json").read_bytes()
        assert (active / "reflex.json").is_file()
        assert rewrite(client, BAKED, "https://app.example.net") == 1
        assert b"wss://app.example.net/_event" in gzip.decompress(
            (client / "assets/env.js.gz").read_bytes()
        )
        assert BAKED in (exports / name / "build/client/assets/env.js").read_text()
    assert not (client / "assets/v2.js").exists()
    assert (client / "assets/legacy.js").is_file()


@pytest.mark.parametrize(("registry", "name"), [(V2, "v2-drafts"), (LEGACY, "legacy")])
def test_only_v2_has_its_own_pages_with_drafts(
    tmp_path: Path, registry: Registry, name: str
) -> None:
    exports = tmp_path / "exports"
    compiled(tmp_path / "source", registry)
    start.package_frontend(registry, tmp_path / "source", exports, drafts=True)
    assert [path.name for path in exports.glob("*.json")] == [f"{name}.json"]
    start.prepare_frontend(registry, exports, tmp_path / "active", drafts=True)


@pytest.mark.parametrize("damage", ["missing", "extra", "mixed", "gzip", "manifest", "link"])
def test_invalid_export_is_rejected_before_replacing_web(tmp_path: Path, damage: str) -> None:
    exports = tmp_path / "exports"
    active = tmp_path / "active"
    for registry, name in ((LEGACY, "legacy"), (V2, "v2")):
        source = tmp_path / name
        compiled(source, registry)
        start.package_frontend(registry, source, exports)
    start.prepare_frontend(LEGACY, exports, active)
    candidate = exports / "v2"
    client = candidate / "build/client"
    if damage == "missing":
        (candidate / "reflex.json").unlink()
    elif damage == "extra":
        (client / "old.js").write_text("old")
    elif damage == "mixed":
        (client / "index.html").write_text("legacy")
    elif damage == "gzip":
        (client / "assets/env.js.gz").write_bytes(b"broken")
    elif damage == "manifest":
        (exports / "v2.json").write_bytes((exports / "legacy.json").read_bytes())
    else:
        (client / "index.html").unlink()
        (client / "index.html").symlink_to(tmp_path / "v2/build/client/index.html")
    with pytest.raises(ValueError, match="frontend_export_invalid"):
        start.prepare_frontend(V2, exports, active)
    assert (active / "build/client/index.html").read_text() == "legacy"
