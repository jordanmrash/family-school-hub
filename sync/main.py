"""One update: read the family's school information and save it on this computer.

main.py               read everything now
main.py --if-stale    read only what is due (used by the schedule)
main.py --only gmail|skyward|canvas|summaries|calendar|family
"""

import argparse
import ctypes
import json
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler

import appdir
import household
import keychain
import pipeline
import summaries
from llm import builtin, runner
from notify import explain, notify
from runstate import CHICAGO, STATE_DIR, RunState, SkywardGuard
from sources import calendars, canvas, family, gmail, skyward

TIME_LIMIT = 15 * 60
SUMMARY_LIMIT = 3 * 60 * 60  # the built-in AI can be slow on an old computer, and nothing else is waiting for it
NAP = 5  # seconds of sleep that count as "the computer went to sleep"
log = logging.getLogger("sync")


class Paused(RuntimeError):
    pass


class NotConnected(Paused):
    """A kid has no saved sign-in at all. Not a failure — just not set up yet."""

    pass


def describe(error: Exception) -> str:
    """Our own messages are safe to store; others could quote private data, so only name them."""
    ours = (
        Paused,
        skyward.SkywardError,
        keychain.SecretUnavailable,
        runner.ModelUnavailable,
        calendars.FeedError,
        family.CalendarError,
        canvas.CanvasError,
        gmail.GmailError,
        pipeline.FormatChanged,
        household.SetupError,
    )
    return str(error) if isinstance(error, ours) else type(error).__name__


def time_asleep() -> float:
    """Seconds this computer has slept since it started."""
    if appdir.WINDOWS:
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetTickCount64.restype = ctypes.c_uint64
        tick = kernel32.GetTickCount64() / 1000.0
        unbiased = ctypes.c_ulonglong(0)
        kernel32.QueryUnbiasedInterruptTime(ctypes.byref(unbiased))
        return tick - unbiased.value / 10_000_000.0
    return time.clock_gettime(time.CLOCK_MONOTONIC) - time.clock_gettime(time.CLOCK_UPTIME_RAW)


def pmset(topic: str) -> str:
    """The output of /usr/bin/pmset -g <topic>, or "" on any error."""
    try:
        result = subprocess.run(["/usr/bin/pmset", "-g", topic], capture_output=True, text=True, timeout=5)
        return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def awake() -> bool:
    """True when the computer is fully awake and not on battery (Mac) or always (Windows)."""
    if appdir.WINDOWS:
        return True
    battery = pmset("batt")
    if "Battery Power" in battery:
        state = pmset("systemstate")
        return "Graphics" in (state or "Graphics")
    return True


def online() -> bool:
    try:
        socket.create_connection((gmail.HOST, 993), timeout=5).close()
        return True
    except OSError:
        return False


def names_to_run(state, names, now) -> list:
    """What is due and rested. Without internet, wait. Skip Skyward if the Mac is half-awake."""
    due = [n for n in names if state.due(n, now) and state.rested(n, now)]
    if not due:
        return []
    if not online():
        return []
    if "skyward" in due and not awake():
        due = [n for n in due if n != "skyward"]
    return due


def look_back(store, owners, source, config, now) -> int:
    """Days of email to read: since the last good run of whichever page is furthest behind."""
    seen = [
        (store.get(o, "meta", "sync_status") or {}).get("sources", {}).get(source, {}).get("lastSuccess")
        for o in owners
    ]
    if not all(seen):
        return config["first_run_days"]
    last = min(seen, key=datetime.fromisoformat)
    return max(config["email_days"], (now - datetime.fromisoformat(last)) // timedelta(days=1) + 2)


def run_gmail(store, students, config, now):
    days, box = look_back(store, list(students), "gmail", config, now), gmail.service(config)
    try:
        found = pipeline.read_mail(
            [box.get(i) for i in box.search(gmail.query(days, gmail.report_senders(students)))], students
        )
        pipeline.save_mail(store, found, now)
        forwarders = config["classroom_forwarders"]
        # Use first_run_days if any kid with upcoming=classroom has no saved classroom meta yet
        classroom_days = config["first_run_days"]
        for student, profile in students.items():
            if profile.get("upcoming") == "classroom" and not store.get(student, "meta", "classroom"):
                break
        else:
            classroom_days = days
        digests = pipeline.read_classroom(
            [box.get(i) for i in box.search(gmail.classroom_search(classroom_days, forwarders))], students, forwarders
        )
    finally:
        box.close()
    pipeline.save_classroom(store, digests, now)
    found.errors += digests.errors
    if found.errors:
        raise pipeline.FormatChanged(f"{len(found.errors)} school email(s) could not be read; first: {found.errors[0]}")


def read_skyward(student, profile) -> dict:
    """One sign-in. A kid's own saved Skyward sign-in is used if there is one, else the parent's."""
    try:
        name = f"skyward-{student}"
        saved = keychain.load(name)
    except keychain.SecretUnavailable:
        name = "skyward"
        try:
            saved = keychain.load(name)
        except keychain.SecretUnavailable:
            raise NotConnected(f"{profile['name']}’s {household.SKYWARD_NOT_CONNECTED}") from None
    guard = SkywardGuard(STATE_DIR / f"{name}.json")
    if not guard.allowed():
        raise Paused("The saved password was rejected twice. Enter it again in Settings")
    try:
        book = skyward.fetch(json.loads(saved), profile["portalName"])
    except skyward.AuthFailed:
        guard.auth_failed()
        raise
    guard.succeeded()
    return book


def run_skyward(store, students, config, now):
    problems = []
    read_any = False
    for student, profile in students.items():
        if profile["portal"] == "skyward":
            try:
                pipeline.save_skyward(store, student, read_skyward(student, profile), now)
                read_any = True
            except Exception as problem:  # the other kids still get their grades
                problems.append(problem)
    if problems:
        others = [p for p in problems if not isinstance(p, NotConnected)]
        if others:
            raise min(
                others, key=lambda p: not isinstance(p, (Paused, skyward.AuthFailed))
            )  # a password problem matters most
        if not read_any:
            raise problems[0]


def run_canvas(store, students, config, now):
    problems = []
    for student, profile in students.items():
        if profile["canvas"]:
            try:
                pipeline.save_canvas(store, student, canvas.read(student, now.date()), now)
            except Exception as problem:  # the other kids still get their work
                problems.append(problem)
    if problems:
        raise problems[0]


def run_summaries(store, students, config, now):
    ours = config["summarizer"] == "builtin"
    ai = (
        None if ours else runner.ai(config, students)
    )  # before Gmail opens: a missing key shows early, and its time starts now
    days, box = look_back(store, ["parents"], "summaries", config, now), gmail.service(config)
    try:
        ids = box.search(gmail.personal_search(days, students, config["classroom_forwarders"]))
        emails = [box.get(i) for i in summaries.pending(store.collection("internal", "ingest_log"), ids)]
    finally:
        box.close()  # Gmail drops idle connections, and the summaries take a while
    if ours:
        store.write("parents", "meta", {"summary_progress": {"done": 0, "total": len(emails)}})
    try:
        if not ours:
            summaries.save(store, emails, lambda mail, text: runner.summarize(mail, text, ai), now, config["gmail"])
        elif emails:  # the engine takes memory, so start it only when there is work
            with builtin.Engine() as engine:
                summaries.save(
                    store, emails, counted(store, len(emails), patient(config, students, engine)), now, config["gmail"]
                )
    finally:
        if ours:
            store.write("parents", "meta", {"summary_progress": None})
    box = gmail.service(config)
    try:
        summaries.mark_replies(store, box.replied, now)
    finally:
        box.close()


def counted(store, total, ask):
    """Runs ask and keeps count of the emails handled so far, so the dashboard can show the round's progress."""
    done = 0

    def step(mail, text):
        nonlocal done
        try:
            return ask(mail, text)
        finally:
            done += 1
            store.write("parents", "meta", {"summary_progress": {"done": done, "total": total}})

    return step


def patient(config, students, engine):
    """Asks the built-in AI. If the engine stopped and could be started again, asks once more."""
    ai = runner.ai(config, students, engine)

    def ask(mail, text):
        nonlocal ai
        try:
            return runner.summarize(mail, text, ai)
        except runner.ModelUnavailable:
            if not engine.recover():
                raise
            ai = runner.ai(config, students, engine)  # it has a new address and key, for this email and all later ones
            return runner.summarize(mail, text, ai)

    return ask


def run_calendar(store, students, config, now):
    problems = []
    for student, profile in students.items():
        if profile.get("calendars"):
            try:
                events = calendars.read(profile["calendars"], now.date())
                store.write(student, "meta", {"calendar": {"asOf": now.isoformat(), "events": events}})
            except Exception as problem:  # the other kids still get their calendars
                problems.append(problem)
    if problems:
        raise problems[0]


def run_family(store, students, config, now):
    store.write("parents", "meta", {"family_calendar": {"asOf": now.isoformat(), "events": family.read(now.date())}})


SOURCES = {
    "gmail": run_gmail,
    "skyward": run_skyward,
    "canvas": run_canvas,
    "summaries": run_summaries,
    "calendar": run_calendar,
    "family": run_family,
}


SLEEP_TEXT = "The computer went to sleep during the update"


def sync(store, names, students, config, now, state=None) -> dict:
    results, finals, slept, not_connected = {}, set(), set(), set()
    for name in names:
        results[name] = None
        before = time_asleep()
        try:
            SOURCES[name](store, students, config, now)
        except Exception as problem:
            after = time_asleep()
            real = describe(problem)
            is_final = isinstance(problem, (Paused, skyward.AuthFailed))
            if isinstance(problem, NotConnected):
                not_connected.add(name)
            if after - before > NAP and not is_final:
                results[name] = SLEEP_TEXT
                slept.add(name)
            else:
                results[name] = real
            if is_final:
                finals.add(name)
            log.error("%s failed: %s", name, real)
    save_before = time_asleep()
    saved = False
    try:
        pipeline.save_status(store, results, now, students)
        store.write(
            "parents", "meta", {"household": {"students": list(students), "summaries": config.get("summaries", False)}}
        )
        for student, profile in students.items():
            pipeline.derive(store, student, profile, now)
        saved = True
    finally:
        save_after = time_asleep()
        save_slept = save_after - save_before > NAP
        for name, error in results.items() if state else ():
            ok = saved and error is None
            state.record(
                name,
                now,
                ok=ok,
                final=name in finals,
                **({"slept": True} if name in slept or (save_slept and error is None) else {}),
            )
            # Say so once it won't be tried again until the next scheduled time. With no schedule, the family is looking at the page.
            if not ok and state.run_at and name not in not_connected and not state.due(name, now):
                notify(explain(name, error or "It could not be saved on this computer"))
    return results


def lock_file(handle) -> bool:
    """One update at a time. The system releases the lock if the program ends for any reason."""
    try:
        if appdir.WINDOWS:
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def give_up(state, names, now, students, store, asleep) -> None:
    """A stuck update counts as a try, so it can't repeat forever, unless sleep is what stopped it. The page says so."""
    try:
        slept = time_asleep() - asleep > NAP
        error = SLEEP_TEXT if slept else "It took too long and was stopped"
        log.error("sync stopped: %s", error)
        for name in names:
            if state.due(name, now):
                state.record(name, now, ok=False, slept=slept)
                if not state.due(name, now):
                    notify(explain(name, error))
        pipeline.save_status(store, dict.fromkeys(names, error), now, students)
    except Exception as problem:
        log.error("sync stopped, and that could not be saved: %s", describe(problem))
    finally:
        os._exit(1)


def rounds(names, config) -> list:
    """The built-in AI goes last, by itself, so grades are saved first and it can take its time."""
    if config["summarizer"] == "builtin" and "summaries" in names:
        return [
            (part, limit)
            for part, limit in (([n for n in names if n != "summaries"], TIME_LIMIT), (["summaries"], SUMMARY_LIMIT))
            if part
        ]
    return [(names, TIME_LIMIT)]


def main() -> int:
    args = argparse.ArgumentParser()
    args.add_argument("--if-stale", action="store_true")
    args.add_argument("--only", choices=SOURCES)
    args = args.parse_args()

    appdir.prepare()
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[RotatingFileHandler(STATE_DIR / "sync.log", maxBytes=500_000, backupCount=3, encoding="utf-8")],
    )
    log.setLevel(logging.INFO)
    with open(STATE_DIR / "lock", "w") as lock:
        if not lock_file(lock):
            return 0  # another update is running
        try:
            students, config = household.load()
        except household.SetupError as error:
            log.error("not run: %s", error)
            return 1
        state, now = RunState(run_at=config["run_at"]), datetime.now(CHICAGO)
        names = [args.only] if args.only else household.sources(students, config)
        if args.if_stale:
            names = names_to_run(state, names, now)
            if not names:
                return 0
        from store.local import Local

        if config["summarizer"] == "builtin":
            Local().write(
                "parents", "meta", {"summary_progress": None}
            )  # a cut-off update must not leave progress behind
        results = {}
        for part, limit in rounds(names, config):
            watchdog = threading.Timer(limit, give_up, (state, part, now, students, Local(), time_asleep()))
            watchdog.daemon = True
            watchdog.start()
            try:
                results |= sync(Local(), part, students, config, now, state)
            except Exception as error:
                log.error("sync stopped: %s", describe(error))
                return 1
            finally:
                watchdog.cancel()
    log.info("finished: %s", {k: v or "ok" for k, v in results.items()})
    return int(any(results.values()))


if __name__ == "__main__":
    sys.exit(main())
