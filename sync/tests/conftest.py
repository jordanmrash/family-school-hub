"""Tests never touch a real installation: they get their own empty folder and storage name."""

import os
import tempfile

os.environ["FAMILY_HUB_HOME"] = tempfile.mkdtemp(prefix="hub-test-")

import pytest  # noqa: E402

from llm import builtin  # noqa: E402


@pytest.fixture
def fake_vendor(tmp_path, monkeypatch):
    """A pretend vendor folder with a tiny model file, and MODEL_SIZE set to that tiny size.

    The real model is 2.7 GB; no test may write a file over 1 MB.
    """
    v = tmp_path / "vendor"
    v.mkdir()
    (v / f"llama-{builtin.ENGINE_VERSION}").mkdir()
    engine = (
        v
        / f"llama-{builtin.ENGINE_VERSION}"
        / ("llama-server.exe" if builtin.sys.platform == "win32" else "llama-server")
    )
    engine.write_text("#!/bin/sh\nexit 0")
    engine.chmod(0o755)
    model = v / builtin.MODEL_FILE
    model.write_bytes(b"x" * 1024)
    monkeypatch.setattr(builtin, "folder", lambda: v)
    monkeypatch.setattr(builtin, "MODEL_SIZE", 1024)
    return v
