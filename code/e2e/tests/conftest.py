"""Environment for the in-process journeys: applications importable, no frontend work."""

import sys
from pathlib import Path

import pytest


def borrow(project: Path) -> None:
    for candidate in (
        project / "src",
        project / ".venv" / "Lib" / "site-packages",
        *(project / ".venv" / "lib").glob("python*/site-packages"),
    ):
        if candidate.is_dir():
            sys.path.append(str(candidate))


code = Path(__file__).parents[2]
try:
    import caller_runtime  # noqa: F401
except ImportError:
    borrow(code / "backend")

borrow(code / "evaluation")
sys.path.append(str(code / "evaluation" / "tests"))


@pytest.fixture(autouse=True)
def reflex_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("__REFLEX_SKIP_COMPILE", "true")
    monkeypatch.setattr(
        "reflex.utils.js_runtimes.install_frontend_packages",
        lambda *arguments, **keywords: pytest.fail("no_frontend_install_in_the_journey"),
    )
