import sys

import pytest

from physics_manim.core.style import GLOBAL_STYLE_ENV

# manimlib parses the command line when it is imported and rejects pytest's own flags (-x, -k)
sys.argv[1:] = []


@pytest.fixture(autouse=True)
def no_user_global_style(tmp_path, monkeypatch):
    """Keep the developer's own global style file out of every test: no explicit file and an
    empty config directory."""
    monkeypatch.delenv(GLOBAL_STYLE_ENV, raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))


@pytest.fixture(autouse=True)
def isolated_gl_uniform_cache():
    # ManimGL keys this cache by id(program), reused after a test's GL context dies.
    shaders = sys.modules.get("manimlib.utils.shaders")
    if shaders is not None:
        shaders.PROGRAM_UNIFORM_MIRRORS.clear()
