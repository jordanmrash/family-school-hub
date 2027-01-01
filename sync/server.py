"""The dashboard and setup page, served only to this computer."""

import json
import logging
import re
import shutil
import socketserver
import subprocess
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import alerts
import appdir
import autostart
import guides
import hardware
import homework
import household
import keychain
import pipeline
import view
from llm import builtin, runner
from notify import explain, forget
from runstate import CHICAGO, RunState, SkywardGuard
from schools import SCHOOLS
from sources import canvas, family, gmail, skyward
from store.local import Local

PORT = appdir.PORT
NAME = "family-school-hub"
ROOT = appdir.ROOT
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript",
    ".css": "text/css",
    ".woff2": "font/woff2",
    ".svg": "image/svg+xml",
}
MAX_BODY = 100_000
SNAPSHOTS = 31
NOT_CONNECTED = household.SKYWARD_NOT_CONNECTED
log = logging.getLogger("app")


class Updater:
    """Runs one update at a time, as its own program so a problem can't take the dashboard down."""

    def __init__(self):
        self.process, self.lock = None, threading.Lock()

    def running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self, *args: str) -> None:
        with self.lock:
            if self.running():
                return
            command = [*appdir.program("--update"), *args]
            if appdir.WINDOWS:
                self.process = subprocess.Popen(command, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                self.process = subprocess.Popen(["/usr/bin/caffeinate", "-i", *command])

    def stop(self) -> None:
        """Ends a running update. Files are saved whole and the built-in AI stops with it, so nothing is left half done."""
        with self.lock:
            if self.running():
                self.process.terminate()
                try:
                    self.process.wait(10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()


updater = Updater()


def settings() -> dict | None:
    try:
        household.load()
        return json.loads(appdir.read(household.PATH))
    except household.SetupError:
        return None


def has_builtin() -> bool:
    """Whether this copy of the app came with its own AI. The zip version doesn't."""
    try:
        builtin.check()
        return True
    except runner.ModelUnavailable:
        return False


def setup_state() -> dict:
    """What the setup page needs. Says which secrets are saved, never what they are."""
    shown = view.student()
    if shown:
        return {"settings": {}, "saved": [], "updating": updater.running(), "builtin": False, "schools": []}

    names = ["gmail", "calendar", "gemini", "own-ai", "skyward"]
    raw = settings()
    kids = household.load()[0] if raw else {}
    names += [f"skyward-{k}" for k, p in kids.items() if p["portal"] == "skyward"]
    names += [f"canvas-{k}" for k, p in kids.items() if p["upcoming"] == "canvas"]
    return {
        "settings": raw,
        "saved": [n for n in names if keychain.has(n)],
        "updating": updater.running(),
        "builtin": has_builtin(),
        "schools": [
            {"id": k, "name": s["name"], "system": s["system"], "tested": s["tested"]} for k, s in SCHOOLS.items()
        ],
    }


def dashboard() -> dict:
    store, (kids, config) = Local(), household.load()
    shown = view.student()
    students = {}
    for s, profile in kids.items():
        if shown and s != shown:
            continue
        state = store.get(s, "meta", "current_state")
        if state:
            days = store.collection(s, "daily_snapshots")
            students[s] = {
                "state": state,
                "status": store.get(s, "meta", "sync_status") or {"sources": {}},
                "classroom": store.get(s, "meta", "canvas" if profile["canvas"] else "classroom"),
                "calendar": store.get(s, "meta", "calendar"),
                "snapshots": [days[d] for d in sorted(days, reverse=True)[:SNAPSHOTS]],
                "assignments": [{"id": k, **v} for k, v in store.collection(s, "assignments").items()],
                "homework": homework.read(store, s),
            }

    if shown:  # never fall through to the parents' side, even with no grades yet
        return {
            "students": students,
            "mail": {"summaries": False, "status": {"sources": {}}, "messages": []},
            "updating": updater.running(),
            "progress": None,
            "updates": settings().get("updates", "twice"),
            "problems": [],
            "waiting": [],
            "alerts": alerts.current(store, kids, config, shown, alerts.clock()),
            "checklist": {"guides": [], "done": [], "hidden": True},
            "view": {"student": shown, "pin": view.has_pin()},
        }

    mail = {
        "summaries": config["summaries"],
        "status": store.get("parents", "meta", "sync_status") or {"sources": {}},
        "messages": [{"id": k, **v} for k, v in store.collection("parents", "messages").items()]
        if config["summaries"]
        else [],
    }
    plans = store.get("parents", "meta", "family_calendar")
    if config["family_calendar"] and plans:
        mail["family"] = plans["events"]
    progress = (
        store.get("parents", "meta", "summary_progress")
        if config["summarizer"] == "builtin" and updater.running()
        else None
    )
    return {
        "students": students,
        "mail": mail,
        "updating": updater.running(),
        "progress": progress,
        "updates": settings().get("updates", "twice"),
        "problems": problems(store, kids, config),
        "waiting": waiting(store, kids),
        "alerts": alerts.current(store, kids, config, None, alerts.clock()),
        "checklist": {"guides": checklist_guides(kids, config), "done": [], "hidden": False}
        | settings().get("checklist", {}),
        "view": {"student": shown, "pin": view.has_pin()},
    }


def problems(store, kids: dict, config: dict) -> list[dict]:
    """What needs the family's attention, each said once. Leaves out anything they have turned off."""
    found, used = {}, household.sources(kids, config)
    runs, now = RunState(appdir.HOME / "runs.json", config["run_at"]), datetime.now(CHICAGO)
    for owner, sources in pipeline.uses(kids).items():
        for source, entry in ((store.get(owner, "meta", "sync_status") or {}).get("sources") or {}).items():
            if source in used and source in sources and entry.get("error") and NOT_CONNECTED not in entry["error"]:
                found.setdefault(
                    source,
                    explain(source, entry["error"])
                    + (" The app will try again by itself." if runs.due(source, now) else ""),
                )
    # Whether a sign-in is saved can change after an update, so ask the storage instead of the last update.
    missing = (
        []
        if keychain.has("skyward")
        else [p["name"] for k, p in kids.items() if p["portal"] == "skyward" and not keychain.has(f"skyward-{k}")]
    )
    return [{"source": s, "text": t} for s, t in found.items()] + [
        {"source": "skyward", "text": f"{name}’s {NOT_CONNECTED}"} for name in missing
    ]


def waiting(store, kids: dict) -> list[dict]:
    """The kids with no grades yet, and what has to happen first."""
    first = {"skyward": "the first Skyward update", "powerschool": "the first PowerSchool emails arrive"}
    return [
        {"id": k, "name": p["name"], "text": f"{p['name']}’s grades will appear after {first[p['portal']]}."}
        for k, p in kids.items()
        if not store.get(k, "meta", "current_state")
    ]


def checklist_guides(kids: dict, config: dict) -> list[dict]:
    return guides.for_family({p["portal"] for p in kids.values()}, config["gmail"])


def _word(body: dict, field: str, limit: int = 300) -> str:
    value = body.get(field)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise household.SetupError("Fill in every box first")
    return value.strip()


def connect(body: dict) -> dict:
    """Try one connection, and save it only if it works."""
    kind = body.get("kind")
    if kind == "gmail":
        address, password = household._email(_word(body, "address").lower()), "".join(_word(body, "password").split())
        if not re.fullmatch(r"[A-Za-z]{16}", password):  # most likely their normal password: don't send it anywhere
            raise household.SetupError(
                "That isn’t an app password. An app password is 16 letters that Google makes for you, not the password you sign in with"
            )
        try:
            gmail.Mailbox(address, password).close()
        except gmail.GmailRejected:
            raise household.SetupError(
                "Google didn’t accept that. Check the Gmail address, and that you made the app password in that same Google Account. If you changed your Google password since then, make a new app password"
            ) from None
        keychain.store("gmail", password)
    elif kind == "calendar":
        address = family.check(_word(body, "address", 1000))
        family.events(family.fetch(address), datetime.now(CHICAGO).date())
        keychain.store("calendar", address)
    elif kind == "canvas":
        kids, _ = household.build(body.get("settings") or {})
        student, address = body.get("student"), canvas.check(_word(body, "address", 1000))
        if student not in kids or kids[student]["upcoming"] != "canvas":
            raise household.SetupError("Choose which kid this link is for")
        for other, profile in kids.items():
            if other != student and keychain.has(f"canvas-{other}") and keychain.load(f"canvas-{other}") == address:
                raise household.SetupError(
                    f"This link is already used for {profile['name']}. Each kid needs the link from their own Canvas account"
                )
        canvas.work(canvas.fetch(address), datetime.now(CHICAGO).date())
        keychain.store(f"canvas-{student}", address)
    elif kind == "gemini":
        if body.get("agreed") is not True:
            raise household.SetupError("Tick the box to agree first")
        key = _word(body, "key")
        runner.check_key(key)
        keychain.store("gemini", key)
    elif kind == "own-ai":
        model, key = (str(body.get(f) or "").strip()[:300] for f in ("model", "key"))
        keychain.store("own-ai", json.dumps(runner.check_own(_word(body, "address"), model, key)))
    elif kind == "skyward":
        kids, _ = household.build(body.get("settings") or {})
        student = body.get("student")
        if student not in kids or kids[student]["portal"] != "skyward":
            raise household.SetupError("Choose which kid this sign-in is for")
        name, saved = f"skyward-{student}", {"username": _word(body, "username"), "password": _word(body, "password")}
        guard = SkywardGuard(appdir.HOME / f"{name}.json")
        try:
            skyward.check(saved, kids[student]["portalName"])
        except skyward.AuthFailed:
            raise household.SetupError(
                "Skyward did not accept that username and password. Check them on Skyward’s own site before trying again: too many wrong tries can lock the account"
            ) from None
        keychain.store(name, json.dumps(saved))
        guard.reset()
    else:
        raise household.SetupError("Unknown connection")
    if _in_use(kind, body.get("student")):
        updater.stop()  # it's using the old sign-in
        updater.start()
    return {"ok": True}


def _in_use(kind: str, student) -> bool:
    """Whether the saved family uses this connection, so a corrected one is read right away. Gmail's address is saved next, which starts an update."""
    if kind == "gmail" or not settings():
        return False
    kids, config = household.load()
    kid = kids.get(student) or {}
    return {
        "skyward": kid.get("portal") == "skyward",
        "canvas": bool(kid.get("canvas")),
        "calendar": config["family_calendar"],
    }.get(kind, config["summaries"] and config["summarizer"] == kind.removesuffix("-ai"))


def finish(body: dict) -> dict:
    raw = body.get("settings") or {}
    raw = {
        k: v for k, v in (settings() or {}).items() if k in ("updates", "checklist", "alerts")
    } | raw  # kept if the page doesn't send them
    kids, config = household.build(raw)
    if config["summaries"] and config["summarizer"] == "builtin":
        builtin.check()
    gemini, own = (config["summaries"] and config["summarizer"] == choice for choice in ("gemini", "own"))
    missing = [
        w
        for w, need, name in (
            ("Gmail", True, "gmail"),
            ("Google Calendar", config["family_calendar"], "calendar"),
            ("Gemini", gemini, "gemini"),
            ("Your own AI", own, "own-ai"),
        )
        if need and not keychain.has(name)
    ]
    missing += [f"{p['name']}’s Canvas" for k, p in kids.items() if p["canvas"] and not keychain.has(f"canvas-{k}")]
    if missing:
        raise household.SetupError(f"Still to connect: {', '.join(missing)}")
    before = household.load()[0] if settings() else {}
    household.save(raw)
    for kid in before.keys() - kids.keys():
        keychain.delete(f"skyward-{kid}")
    for kid in before.keys() | kids.keys():
        if not kids.get(kid, {}).get("canvas"):
            keychain.delete(f"canvas-{kid}")
    for name, wanted in (("calendar", config["family_calendar"]), ("gemini", gemini), ("own-ai", own)):
        if not wanted:
            keychain.delete(name)  # turned off: don't keep its key
    updater.stop()  # it's using the old settings
    updater.start()
    return {"ok": True}


def remove(body: dict) -> dict:
    """Delete this family's passwords, settings and school data from the computer."""
    if body.get("confirm") != "remove":
        raise household.SetupError("Not confirmed")
    updater.stop()  # with the built-in AI it could take hours
    try:
        keychain.delete_all()
    except keychain.SecretUnavailable:
        raise household.SetupError(
            "Some saved passwords could not be deleted, so the rest was left in place. Restart the computer, then try again"
        ) from None
    autostart.forget()
    forget()
    shutil.rmtree(appdir.HOME / "data", ignore_errors=True)
    for pattern in ("*.json", "*.log*", "lock"):
        for path in appdir.HOME.glob(pattern):
            path.unlink(missing_ok=True)
    threading.Timer(1, autostart.stop).start()
    return {"ok": True}


def guide(body: dict) -> dict:
    kids, config = household.build(body.get("settings") or {})
    return {
        "guides": checklist_guides(kids, config),
        "skyward": [{"id": k, "name": p["name"]} for k, p in kids.items() if p["portal"] == "skyward"],
        "canvas": [
            {"id": k, "name": p["name"], "index": i}
            for i, (k, p) in enumerate(kids.items())
            if p["upcoming"] == "canvas"
        ],
    }


def update(body: dict) -> dict:
    household.load()
    updater.start()
    return {"ok": True}


def choose_updates(body: dict) -> dict:
    """How often to update. Takes effect at the next check, within 10 minutes."""
    household.load()
    household.save(settings() | {"updates": body.get("updates")})
    return {"ok": True}


def checklist(body: dict) -> dict:
    """Which school emails the family has turned on, and whether they've put the list away."""
    done, hidden = body.get("done"), body.get("hidden")
    if (
        not isinstance(done, list)
        or not all(isinstance(d, str) and d in guides.GUIDES for d in done)
        or not isinstance(hidden, bool)
    ):
        raise household.SetupError("Something went wrong. Please try again")
    household.load()
    household.save(settings() | {"checklist": {"done": done, "hidden": hidden}})
    return {"ok": True}


def leave(body: dict) -> dict:
    """A newer copy is being installed."""
    threading.Timer(0.3, autostart.stop).start()
    return {"ok": True}


def _homework_student(body: dict, kids: dict) -> str:
    """Check that the request is for a known student, and the shown student if one is set."""
    student = body.get("student")
    shown = view.student()
    if shown:
        if student != shown:
            raise household.SetupError("Something went wrong. Please try again")
        return student
    if not isinstance(student, str) or student not in kids:
        raise household.SetupError("Something went wrong. Please try again")
    return student


def _homework_by(body: dict, kids: dict) -> str:
    """Who made this change: the shown student's name, or 'a parent'."""
    shown = view.student()
    if shown and shown in kids:
        return kids[shown]["name"]
    return "a parent"


def _with_alerts(store, result: dict) -> dict:
    """The homework as it is now, and the alerts that go with it."""
    return {"homework": result, "alerts": alerts.current(store, *household.load(), view.student(), alerts.clock())}


def answer_alert(body: dict) -> dict:
    """Dismiss an alert or put it off, for the view that's open."""
    return alerts.answer(Local(), *household.load(), view.student(), body.get("id"), body.get("action"), alerts.clock())


def hw_mark(body: dict) -> dict:
    """Mark a homework item."""
    store = Local()
    kids, _ = household.load()
    student = _homework_student(body, kids)
    by = _homework_by(body, kids)
    result = homework.mark(store, student, body.get("key"), body.get("status"), by)
    return _with_alerts(store, result)


def hw_add(body: dict) -> dict:
    """Add homework the family typed in."""
    store = Local()
    kids, _ = household.load()
    student = _homework_student(body, kids)
    by = _homework_by(body, kids)
    result = homework.add(store, student, body.get("title"), body.get("course"), body.get("due"), by)
    return _with_alerts(store, result)


def hw_remove(body: dict) -> dict:
    """Remove a homework item the family typed in."""
    store = Local()
    kids, _ = household.load()
    student = _homework_student(body, kids)
    result = homework.remove(store, student, body.get("id"))
    return _with_alerts(store, result)


def show_view(body: dict) -> dict:
    """Open a student's view or the parent view."""
    student = body.get("student")
    if student is None:
        view.leave(body.get("pin"))
    else:
        if not isinstance(student, str):
            raise household.SetupError("That page can’t be shown yet")
        try:
            kids, _ = household.load()
        except household.SetupError:
            raise household.SetupError("That page can’t be shown yet") from None
        if student not in kids:
            raise household.SetupError("That page can’t be shown yet")
        if view.student():
            raise household.SetupError("That page can’t be shown yet")
        store = Local()
        if not store.get(student, "meta", "current_state"):
            raise household.SetupError("That page can’t be shown yet")
        view.show(student)
    return {"ok": True}


def save_pin(body: dict) -> dict:
    """Save or remove the PIN."""
    view.set_pin(body.get("pin"))
    return {"ok": True}


GETS = {
    "/api/ping": lambda: {"app": NAME, "version": appdir.VERSION},
    "/api/setup": setup_state,
    "/api/data": dashboard,
    "/api/hardware": lambda: hardware.check(),
}
POSTS = {
    "/api/connect": connect,
    "/api/finish": finish,
    "/api/remove": remove,
    "/api/guide": guide,
    "/api/update": update,
    "/api/updates": choose_updates,
    "/api/checklist": checklist,
    "/api/quit": leave,
    "/api/homework": hw_mark,
    "/api/homework/add": hw_add,
    "/api/homework/remove": hw_remove,
    "/api/view": show_view,
    "/api/pin": save_pin,
    "/api/alerts": answer_alert,
}
STUDENT_GETS = {"/api/ping", "/api/setup", "/api/data"}
STUDENT_POSTS = {
    "/api/homework",
    "/api/homework/add",
    "/api/homework/remove",
    "/api/alerts",
    "/api/view",
    "/api/update",
    "/api/quit",
}
OURS = (
    household.SetupError,
    gmail.GmailError,
    family.CalendarError,
    canvas.CanvasError,
    runner.ModelUnavailable,
    skyward.SkywardError,
    keychain.SecretUnavailable,
    skyward.parse.FormatChanged,
)


class Handler(BaseHTTPRequestHandler):
    web = ROOT / "web"
    timeout = 120

    def _allowed(self) -> bool:
        """Only this computer's own page may talk to the app, whatever other sites the browser has open."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return (
            self.headers.get("Host") in hosts
            and (origin is None or origin in {f"http://{h}" for h in hosts})
            and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")
        )

    def _send(self, code: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(code)
        for name, value in (
            ("Content-Type", kind),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "no-referrer"),
            (
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; frame-ancestors 'none'",
            ),
        ):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _answer(self, work) -> None:
        try:
            code, reply = 200, work()
        except OURS as problem:  # our own wording: safe and useful to show
            code, reply = 400, {"error": str(problem)}
        except Exception as problem:
            log.error("%s: %s", self.path, type(problem).__name__)
            code, reply = 500, {"error": "Something went wrong. Please try again."}
        self._send(code, json.dumps(reply).encode())

    def do_GET(self):
        # A link from another site may open the page itself, but never the data.
        path = self.path.split("?")[0]
        if path in GETS:
            if not self._allowed():
                return self._send(403, b"{}")
            if view.student() and path not in STUDENT_GETS:
                return self._send(403, json.dumps({"error": "Open the parent view first."}).encode())
            return self._answer(GETS[path])
        file = (self.web / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
        if not file.is_relative_to(self.web.resolve()) or not file.is_file():
            return self._send(404, b"Not found", "text/plain")
        self._send(200, file.read_bytes(), TYPES.get(file.suffix, "application/octet-stream"))

    def do_POST(self):
        if (
            not self._allowed()
            or self.headers.get("Origin") is None
            or self.headers.get("Content-Type") != "application/json"
            or self.path not in POSTS
        ):
            return self._send(403, b"{}")
        if view.student() and self.path not in STUDENT_POSTS:
            return self._send(403, json.dumps({"error": "Open the parent view first."}).encode())
        try:
            size = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(size)) if 0 < size <= MAX_BODY else {}
            assert isinstance(body, dict)
        except (ValueError, AssertionError):
            return self._send(400, b"{}")
        self._answer(lambda: POSTS[self.path](body))

    def log_message(self, *args):
        pass


def make(port: int = PORT) -> ThreadingHTTPServer:
    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64  # the usual 5 drops connections when a page sends several at once
        allow_reuse_address = not appdir.WINDOWS  # on Windows this would let two copies share the port

        def server_bind(self):
            """Like HTTPServer's, without looking up this computer's network name, which can take the Mac app 35 seconds."""
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

    return Server(("127.0.0.1", port), Handler)
