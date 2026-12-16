"""Full-corpus Markdown checks and stable Mermaid source locations."""

from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def verify_docs(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs

    return verify_docs


def test_discovery_keeps_duplicate_diagrams_at_each_original_fence(verify_docs, tmp_path):
    fence = "```mermaid\nflowchart LR\n A --> B\n```\n"
    for name in ("specs/b/spec.md", "docs/a.md", "code/contracts/c.md", "README.md", "other.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Title\n", encoding="utf-8")
    (tmp_path / "docs/a.md").write_text(
        "# A\n\n" + fence + "\n## Again\n\n" + fence, encoding="utf-8"
    )
    (tmp_path / "specs/b/spec.md").write_text("# B\n\nText\n\n" + fence, encoding="utf-8")

    paths = verify_docs.discover_documents(tmp_path)
    assert paths == sorted(
        tmp_path / name
        for name in ("README.md", "docs/a.md", "specs/b/spec.md", "code/contracts/c.md")
    )
    diagrams = verify_docs.validate_documents(paths, tmp_path).diagrams
    assert [item.source for item in diagrams] == ["flowchart LR\n A --> B\n"] * 3
    assert [(d.location.path, d.location.line, d.location.index) for d in diagrams] == [
        (Path("docs/a.md"), 3, 0),
        (Path("docs/a.md"), 10, 1),
        (Path("specs/b/spec.md"), 5, 2),
    ]


def test_references_include_decoded_links_images_and_duplicate_fragments(verify_docs, tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    first = docs / "first.md"
    first.write_text(
        "# First\n\n[one](second%20file.md#again) [two](second%20file.md#again-1)\n"
        "![image](../image.png) [self](#first) [external](https://example.org)\n",
        encoding="utf-8",
    )
    (tmp_path / "image.png").touch()
    (docs / "second file.md").write_text("# Second\n\n## Again\n\n## Again\n", encoding="utf-8")

    corpus = verify_docs.validate_documents(verify_docs.discover_documents(tmp_path), tmp_path)
    assert not corpus.diagrams
    assert corpus.documents[Path("docs/first.md")].references == {
        Path("docs/second file.md"): {"again", "again-1"},
        Path("image.png"): set(),
        Path("docs/first.md"): {"first"},
    }
    target = corpus.documents[Path("docs/second file.md")]
    assert target.title == "Second"
    assert target.fragments == {"second", "again", "again-1"}

    (docs / "second file.md").write_text("# Second\n\n## Again\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"invalid_local_document_fragment: .*first\.md"):
        verify_docs.validate_documents(verify_docs.discover_documents(tmp_path), tmp_path)


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("## No title", "document_requires_one_title"),
        ("# First\n\n# Second", "document_requires_one_title"),
        ("# Title\n\n[link](missing.md)", "invalid_local_document_link"),
        ("# Title\n\n![image](missing.png)", "invalid_local_document_link"),
        ("# Title\n\n[missing](#title-1)", "invalid_local_document_fragment"),
        ("# Title\n\n```mermaid\n  \n```", "empty_mermaid_diagram"),
    ],
)
def test_invalid_document_fails_even_after_a_valid_diagram(verify_docs, tmp_path, text, category):
    first = tmp_path / "first.md"
    first.write_text("# First\n\n```mermaid\nflowchart LR\n A --> B\n```\n", encoding="utf-8")
    broken = tmp_path / "broken.md"
    broken.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=category) as error:
        verify_docs.validate_documents([first, broken], tmp_path)
    assert "broken.md" in str(error.value)
    if category == "empty_mermaid_diagram":
        assert str(error.value).endswith("broken.md:3")


def test_missing_corpus_fails_before_renderer_preparation(verify_docs, tmp_path, monkeypatch):
    monkeypatch.setattr(verify_docs, "ROOT", tmp_path)
    monkeypatch.setattr(verify_docs, "renderer_launcher", lambda: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError, match="root_documentation_required"):
        verify_docs.main()
    (tmp_path / "docs").mkdir()
    with pytest.raises(RuntimeError, match="no_architecture_diagrams_found"):
        verify_docs.main()
