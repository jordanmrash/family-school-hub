"""Whether the page shows the parents' side or one student. The PIN keeps kids out of the parents' side; it isn't strong security."""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from time import monotonic

import appdir
import household

TRIES, WAIT = 5, 60  # wrong PINs in a row, then seconds to wait
tries: list[float] = []  # when each wrong PIN was typed
_lock = threading.Lock()


def _read() -> dict:
    """A missing or damaged file means the parents' side and no PIN."""
    try:
        saved = json.loads((appdir.HOME / "view.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = None
    saved = saved if isinstance(saved, dict) else {}
    kid, pin = saved.get("student"), saved.get("pin")
    good = isinstance(pin, dict) and all(isinstance(pin.get(part), str) for part in ("salt", "hash"))
    return {"student": kid if isinstance(kid, str) else None, "pin": pin if good else None}


def _write(**changes) -> None:
    new = appdir.HOME / "view.new"
    new.write_text(json.dumps(_read() | changes), encoding="utf-8")
    os.replace(new, appdir.HOME / "view.json")


def _hash(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 200_000).hex()


def student() -> str | None:
    """The student being shown, or None for the parents' side."""
    kid = _read()["student"]
    try:
        return kid if kid in household.load()[0] else None
    except household.SetupError:
        return None


def has_pin() -> bool:
    return _read()["pin"] is not None


def set_pin(pin) -> None:
    """Saves a new PIN, or removes it when there is none."""
    if pin is not None and not (isinstance(pin, str) and re.fullmatch(r"[0-9]{4,8}", pin)):
        raise household.SetupError("Choose a PIN of 4 to 8 numbers")
    salt = secrets.token_hex(16)
    with _lock:
        _write(pin=pin and {"salt": salt, "hash": _hash(pin, salt)})
        tries.clear()


def show(kid: str) -> None:
    with _lock:
        _write(student=kid)


def leave(pin=None) -> None:
    """Back to the parents' side, if the PIN is right or there is none."""
    with _lock:  # one guess at a time, so several at once don't get extra tries
        saved = _read()["pin"]
        if saved:
            if len(tries) >= TRIES:
                if monotonic() - tries[-1] < WAIT:
                    raise household.SetupError("Too many tries. Wait a minute, then try again")
                tries.clear()
            if not isinstance(pin, str) or not hmac.compare_digest(_hash(pin, saved["salt"]), saved["hash"]):
                tries.append(monotonic())
                raise household.SetupError("That PIN isn’t right")
        tries.clear()
        _write(student=None)
