"""Uses the real Keychain with a throwaway entry."""
import subprocess
import pytest
import keychain

NAME = "pytest-throwaway"


@pytest.fixture(autouse=True)
def cleanup():
    yield
    subprocess.run([keychain.SECURITY, "delete-generic-password", "-s", keychain.SERVICE, "-a", NAME],
                   capture_output=True)


@pytest.mark.parametrize("value", ["p\"a's $s\\ w\nörd", "x" * 2600])
def test_round_trip(value):
    keychain.store(NAME, value)
    assert keychain.load(NAME) == value


def test_secret_is_never_on_a_command_line(monkeypatch):
    seen, real = [], subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: seen.append(args) or real(args, **kw))
    keychain.store(NAME, "hunter2")
    encoded = keychain.base64.b64encode(b"hunter2").decode()
    assert seen and not any(encoded in part for args in seen for part in args)
