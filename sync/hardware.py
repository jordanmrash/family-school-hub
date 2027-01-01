"""Looks at this computer and suggests one AI setup for email summaries, or says it isn't a good fit.

Nothing found here is saved or sent anywhere, and nothing is installed. The suggestions are estimates from
memory size, not speed tests. Model sizes are from ollama.com/library/gemma4 (December 2026).
"""

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from llm.runner import in_the_cloud

# name, usual address, folder on Windows, and for a port other programs also use, a page and a word on it that prove which one this is
PROGRAMS = (
    ("Ollama", "http://localhost:11434", "Ollama", None),
    ("LM Studio", "http://localhost:1234", "LM Studio", None),
    ("oMLX", "http://localhost:8000", "", ("/health", "engine_pool")),
    ("Jan", "http://localhost:1337", "Jan", None),
    ("Lemonade", "http://localhost:13305", "", None),
    ("llama.cpp", "http://localhost:8080", "", ("/v1/models", "llamacpp")),
    ("llama.cpp", "http://localhost:9931", "", ("/v1/models", "llamacpp")),
    ("Unsloth", "http://localhost:8888", "", ("/api/health", "Unsloth")),
)
GB = 1024**3
SPARE = 10  # GB of disk to leave for Ollama itself and everything else
# model, its size in GB, memory a Mac needs, graphics memory a Windows PC needs. Best first.
MODELS = (("gemma4:26b-a4b-it-qat", 16, 48, 24), ("gemma4:12b-it-qat", 7.2, 24, 12), ("gemma4:e4b-it-qat", 6.1, 16, 8))
OLDEST = {"mac": (14, "macOS 14"), "windows": (19045, "Windows 10 version 22H2")}
MIN_PC_MEMORY = 16
_GRAPHICS_KEY = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


@dataclass
class Computer:
    system: str = "windows" if sys.platform == "win32" else "mac"
    chip: str = ""
    memory: int = 0  # GB
    apple: bool = False  # an Apple chip, whose graphics can use the main memory
    graphics: str = ""
    video: int = 0  # GB of the graphics card's own memory
    disk: int = 0  # GB free
    version: int = 0


def _sysctl(name: str) -> str:
    return subprocess.run(["/usr/sbin/sysctl", "-n", name], capture_output=True, text=True, timeout=5).stdout.strip()


def _memory() -> int:
    if sys.platform != "win32":
        return round(int(_sysctl("hw.memsize")) / GB)
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong)
            for n in ("total", "free", "page", "page_free", "virtual", "virtual_free", "extended")
        ]

    status = Status(length=ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("memory could not be read")
    return round(status.total / GB)


def _graphics() -> tuple[str, int]:
    """The NVIDIA or AMD card with the most memory of its own. Macs share their main memory instead."""
    if sys.platform != "win32":
        return "", 0
    import winreg

    best = ("", 0)
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _GRAPHICS_KEY) as cards:
        for i in range(winreg.QueryInfoKey(cards)[0]):
            try:
                with winreg.OpenKey(cards, winreg.EnumKey(cards, i)) as card:
                    name = str(winreg.QueryValueEx(card, "DriverDesc")[0])
                    size = winreg.QueryValueEx(card, "HardwareInformation.qwMemorySize")[0]
            except OSError:
                continue  # not a card, or one with no memory of its own
            size = int.from_bytes(size, "little") if isinstance(size, bytes) else int(size)
            if re.search("nvidia|amd|radeon", name, re.I) and round(size / GB) > best[1]:
                best = (name[:80], round(size / GB))
    return best


def inspect() -> Computer:
    found = Computer()
    windows = found.system == "windows"

    def graphics():
        found.graphics, found.video = _graphics()

    for read in (
        lambda: setattr(found, "memory", _memory()),
        graphics,
        lambda: setattr(found, "chip", platform.processor() if windows else _sysctl("machdep.cpu.brand_string")),
        lambda: setattr(found, "apple", not windows and _sysctl("hw.optional.arm64") == "1"),
        lambda: setattr(found, "disk", shutil.disk_usage(Path.home()).free // GB),
        lambda: setattr(
            found, "version", sys.getwindowsversion().build if windows else int(platform.mac_ver()[0].split(".")[0])
        ),
    ):
        try:
            read()
        except Exception:  # anything that can't be read stays at zero, which never earns a suggestion
            pass
    return found


def _get(url: str) -> dict:
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as reply:
        return json.load(reply)


def _installed(name: str, folder: str) -> bool:
    if sys.platform == "win32":
        return bool(folder) and (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / folder).is_dir()
    return any((place / f"{name}.app").is_dir() for place in (Path("/Applications"), Path.home() / "Applications"))


def _look(program: tuple) -> dict | None:
    name, url, folder, sign = program
    found = {"name": name, "address": url, "running": True, "locked": False, "models": []}
    try:
        if sign and sign[1] not in json.dumps(_get(url + sign[0])):
            raise ValueError("a different program uses this port")
        found["models"] = [
            str(m["id"])
            for m in _get(f"{url}/v1/models").get("data") or []
            if not in_the_cloud(m) and "embed" not in str(m["id"]).lower()
        ][:30]
        return found
    except urllib.error.HTTPError as error:
        if error.code in (401, 403) and not (sign and sign[0] in error.url):
            return found | {"locked": True}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return found | {"running": False} if _installed(name, folder) else None


def programs() -> list[dict]:
    """AI programs already on this computer. Only asks what they have: no key or email is sent."""
    with ThreadPoolExecutor() as pool:  # a program that isn't there can take a moment to say so
        return [p for p in pool.map(_look, PROGRAMS) if p]


def _describe(c: Computer) -> str:
    parts = [
        c.chip if c.system == "mac" else c.graphics or "no NVIDIA or AMD graphics card found",
        f"{c.memory} GB of memory" if c.memory else "",
        f"{c.video} GB of graphics memory" if c.video else "",
        f"{c.disk} GB of free disk space",
    ]
    return ", ".join(p for p in parts if p)


def suggest(c: Computer, have: list[str] | None = None) -> dict:
    """One model that should suit this computer, or a plain reason why none does."""

    def answer(reason, model=None, size=None):
        return {
            "computer": _describe(c),
            "fits": model is not None,
            "model": model,
            "size": size,
            "reason": reason,
            "running": have is not None,
            "ready": model is not None and model in (have or []),
        }

    oldest, name = OLDEST[c.system]
    if not c.memory or not c.version:
        return answer("The app couldn’t read enough about this computer to suggest a setup.")
    if c.version < oldest:
        return answer(f"Ollama, the AI program this app suggests, needs {name} or newer.")
    if c.system == "mac" and not c.apple:
        return answer("This Mac has an Intel chip, so AI would run very slowly on it.")
    if c.system == "windows" and c.memory < MIN_PC_MEMORY:
        return answer(f"AI works best here with at least {MIN_PC_MEMORY} GB of memory.")
    room = [
        (m, size)
        for m, size, shared, video in MODELS
        if (c.memory >= shared if c.system == "mac" else c.video >= video)
    ]
    if not room:
        return answer(
            "AI works best on a Mac with at least 16 GB of memory."
            if c.system == "mac"
            else "AI works best on a PC with an NVIDIA or AMD graphics card that has at least 8 GB of its own memory. Without one, it would run very slowly."
        )
    for model, size in room:
        if model in (have or []) or c.disk >= size + SPARE:
            return answer(
                "This is an estimate from the computer’s memory. It hasn’t been tested for speed.", model, size
            )
    return answer(
        f"There isn’t enough free disk space. Free up about {round(room[-1][1] + SPARE - c.disk + 0.5)} GB, then check again."
    )


def check() -> dict:
    found = programs()
    have = next((p["models"] for p in found if p["name"] == "Ollama" and p["running"]), None)
    return suggest(inspect(), have) | {"programs": found}
