"""Uses the computer's real protected storage with a throwaway entry."""

import subprocess

import pytest

import keychain

NAME = "pytest-throwaway"


@pytest.fixture(autouse=True)
def cleanup():
    yield
    keychain.delete(NAME)
    assert not keychain.has(NAME)


@pytest.mark.parametrize("value", ["p\"a's $s\\ w\nörd", "x" * 2600])
def test_round_trip(value):
    keychain.store(NAME, value)
    assert keychain.load(NAME) == value


@pytest.mark.skipif(keychain.WINDOWS, reason="Mac only")
def test_secret_is_never_on_a_command_line(monkeypatch):
    seen, real = [], subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: seen.append(args) or real(args, **kw))
    keychain.store(NAME, "hunter2")
    encoded = keychain.base64.b64encode(b"hunter2").decode()
    assert seen and not any(encoded in part for args in seen for part in args)


@pytest.mark.skipif(not keychain.WINDOWS, reason="Windows only")
def test_the_saved_file_is_encrypted():
    keychain.store(NAME, "hunter2")
    assert b"hunter2" not in keychain._path(NAME).read_bytes()
