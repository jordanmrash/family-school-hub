"""Secrets, protected by the computer itself: macOS Keychain, or Windows encryption for this user.

On a Mac this uses Apple's own tool, so Python updates never trigger Keychain dialogs. Values are
base64-encoded because `security` prints values containing newlines as hex. Nothing here prints a secret.
"""

import base64
import re
import subprocess

from appdir import HOME, WINDOWS
from appdir import SECRETS as SERVICE

SECURITY = "/usr/bin/security"
TIMEOUT = 10
NO_SUCH_ITEM = 44  # security's exit code when there is no item left to delete
FOLDER = HOME / "secrets"


class SecretUnavailable(RuntimeError):
    pass


def _path(name: str):
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError("bad secret name")
    return FOLDER / f"{name}.bin"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    source, out = (
        Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))),
        Blob(),
    )
    call = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(out)):
        raise SecretUnavailable("Windows could not protect or open a saved password")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        free = ctypes.windll.kernel32.LocalFree
        free.argtypes = [ctypes.c_void_p]
        free(ctypes.cast(out.data, ctypes.c_void_p))


def store(name: str, value: str) -> None:
    path = _path(name)
    if WINDOWS:
        FOLDER.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_dpapi(value.encode(), True))
        return
    encoded = base64.b64encode(value.encode()).decode()
    # Sent over stdin so the secret never appears in the process list.
    command = f"add-generic-password -U -s {SERVICE} -a {name} -w {encoded}\n"
    result = subprocess.run([SECURITY, "-i"], input=command.encode(), capture_output=True, timeout=TIMEOUT)
    if result.returncode != 0:
        raise SecretUnavailable(f"could not store {name!r} in Keychain (exit {result.returncode})")


def load(name: str) -> str:
    path = _path(name)
    if WINDOWS:
        if not path.exists():
            raise SecretUnavailable(f"{name!r} is not saved on this computer")
        return _dpapi(path.read_bytes(), False).decode()
    try:
        result = subprocess.run(
            [SECURITY, "find-generic-password", "-s", SERVICE, "-a", name, "-w"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise SecretUnavailable(f"Keychain did not answer for {name!r}") from None
    if result.returncode != 0:
        raise SecretUnavailable(f"{name!r} is not in Keychain")
    return base64.b64decode(result.stdout.strip()).decode()


def has(name: str) -> bool:
    try:
        return bool(load(name))
    except SecretUnavailable:
        return False


def delete(name: str) -> None:
    path = _path(name)
    if WINDOWS:
        path.unlink(missing_ok=True)
    else:
        subprocess.run(
            [SECURITY, "delete-generic-password", "-s", SERVICE, "-a", name], capture_output=True, timeout=TIMEOUT
        )


def delete_all() -> None:
    """Delete every secret of this app, whatever its name."""
    if WINDOWS:
        if FOLDER.exists():
            for path in FOLDER.glob("*.bin"):
                path.unlink(missing_ok=True)
        return
    # Mac: run security delete-generic-password repeatedly until exit code 44 (no such item)
    for _ in range(1001):  # one extra call to see if we got them all
        try:
            result = subprocess.run(
                [SECURITY, "delete-generic-password", "-s", SERVICE], capture_output=True, timeout=TIMEOUT
            )
        except subprocess.TimeoutExpired:
            raise SecretUnavailable("Keychain did not answer") from None
        if result.returncode == NO_SUCH_ITEM:
            return  # all done
        if result.returncode != 0:
            raise SecretUnavailable(f"Keychain could not delete a secret (exit {result.returncode})")
    raise SecretUnavailable("Too many secrets to delete")
