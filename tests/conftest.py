import pytest

from physics_manim.core.style import GLOBAL_STYLE_ENV


@pytest.fixture(autouse=True)
def no_user_global_style(tmp_path, monkeypatch):
    """Keep the developer's own global style file out of every test."""
    monkeypatch.setenv(GLOBAL_STYLE_ENV, str(tmp_path / "no-global-style.yaml"))
